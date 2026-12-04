#Requires -Version 5.1
<#
Deploy de teste no PC: sobe a stack de produção (imagens do GHCR) e a publica por um
Cloudflare Tunnel gratuito. Guia: docs/deploy-pc.md

  powershell -ExecutionPolicy Bypass -File scripts/deploy-pc.ps1          # sobe e imprime o link
  powershell -ExecutionPolicy Bypass -File scripts/deploy-pc.ps1 -Parar   # derruba túnel e stack
#>
param([switch] $Parar)

$ErrorActionPreference = 'Stop'

# Endereço gerado pelo cloudflared. Exige subdomínio com hífen: ignora api.trycloudflare.com,
# que aparece nas mensagens de erro.
function Get-TunnelUrl([string] $LogText) {
    $m = [regex]::Match($LogText, 'https://[a-z0-9]+(-[a-z0-9]+)+\.trycloudflare\.com')
    if ($m.Success) { return $m.Value }
    return $null
}

# Substitui a linha KEY=... (ou acrescenta no fim), preservando as demais; UTF-8 sem BOM.
function Set-EnvValue([string] $Path, [string] $Key, [string] $Value) {
    $linhas = @(Get-Content -LiteralPath $Path -Encoding UTF8)
    $achou = $false
    $linhas = @($linhas | ForEach-Object {
        if ($_ -match "^$([regex]::Escape($Key))=") { $achou = $true; "$Key=$Value" } else { $_ }
    })
    if (-not $achou) { $linhas += "$Key=$Value" }
    [IO.File]::WriteAllLines($Path, [string[]] $linhas, (New-Object Text.UTF8Encoding $false))
}

# Encerra o cloudflared da subida anterior. Confere o nome: depois de reiniciar o PC, o Windows
# pode ter dado o mesmo PID a outro programa.
function Stop-TunnelProcess([string] $PidFile) {
    if (-not (Test-Path $PidFile)) { return }
    Get-Process -Id (Get-Content $PidFile) -ErrorAction SilentlyContinue |
        Where-Object ProcessName -eq 'cloudflared' | Stop-Process -Force
    Remove-Item $PidFile
}

function Invoke-Native([string] $Exe, [string[]] $Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Falhou: $Exe $($Arguments -join ' ') (código $LASTEXITCODE)" }
}

function Main {
    $raiz = Split-Path -Parent $PSScriptRoot
    $envProd = Join-Path $raiz 'backend\.env.prod'
    $prod = @('compose', '-f', (Join-Path $raiz 'backend\compose.prod.yaml'), '--env-file', $envProd)
    $estado = Join-Path $env:TEMP 'socio-digital-tunel'
    $log = Join-Path $estado 'cloudflared.log'
    $pidFile = Join-Path $estado 'cloudflared.pid'

    foreach ($cmd in 'docker', 'cloudflared') {
        if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { throw "Instale o $cmd e deixe-o no PATH (veja docs/deploy-pc.md)." }
    }
    # No PowerShell 5.1, stderr redirecionado de um executável vira erro sob 'Stop'.
    $ErrorActionPreference = 'Continue'
    docker info --format '{{.ServerVersion}}' 2>&1 | Out-Null
    $dockerOk = $LASTEXITCODE -eq 0
    $ErrorActionPreference = 'Stop'
    if (-not $dockerOk) { throw 'O Docker não está rodando. Abra o Docker Desktop e tente de novo.' }
    if (-not (Test-Path -LiteralPath $envProd)) {
        throw 'Copie backend/.env.prod.example para backend/.env.prod e preencha os segredos (veja docs/deploy-pc.md).'
    }
    $texto = Get-Content -LiteralPath $envProd -Raw -Encoding UTF8
    $faltam = @('POSTGRES_PASSWORD', 'S3_ACCESS_KEY', 'S3_SECRET_KEY', 'DEEPSEEK_API_KEY' | Where-Object {
        $texto -notmatch "(?m)^$_=\S"
    })
    if ($faltam) { throw "Preencha em backend/.env.prod: $($faltam -join ', ')." }

    New-Item -ItemType Directory -Force $estado | Out-Null
    Stop-TunnelProcess $pidFile

    if ($Parar) {
        # down, não stop: com restart: always, o Docker sobe de novo containers só parados quando
        # reinicia (ex.: Docker Desktop reaberto). Os volumes, com os dados, ficam.
        Invoke-Native docker ($prod + 'down')
        Write-Host 'Túnel e stack de produção parados.'
        return
    }

    Write-Host 'Parando a stack de desenvolvimento (as portas são as mesmas)...'
    Invoke-Native docker @('compose', '-f', (Join-Path $raiz 'backend\compose.yaml'), 'stop')

    Write-Host 'Abrindo o túnel...'
    Remove-Item $log, "$log.out" -ErrorAction SilentlyContinue
    $proc = Start-Process cloudflared -ArgumentList 'tunnel', '--no-autoupdate', '--url', 'http://localhost:3000' `
        -RedirectStandardError $log -RedirectStandardOutput "$log.out" -WindowStyle Hidden -PassThru
    Set-Content $pidFile $proc.Id
    $url = $null
    for ($i = 0; $i -lt 60 -and -not $url; $i++) {
        Start-Sleep 1
        if (Test-Path $log) { $url = Get-TunnelUrl (Get-Content $log -Raw) }
        if (-not $url -and $proc.HasExited) { break }  # o cloudflared morreu: não adianta esperar
    }
    if (-not $url) {
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        Remove-Item $pidFile
        if (Test-Path $log) { Get-Content $log -Tail 20 | Write-Host }
        throw ('O cloudflared não informou o endereço em 60 s. Confira a internet e o log acima. ' +
            'Com "failed to parse quick Tunnel ID", a Cloudflare limitou os túneis gratuitos: espere alguns minutos e rode de novo.')
    }

    Set-EnvValue $envProd 'FRONTEND_URL' $url
    Set-EnvValue $envProd 'ALLOWED_ORIGINS' "[`"$url`",`"http://localhost:3000`"]"
    # Links do Leitor e dos anexos saem pelo túnel; o nginx do frontend encaminha ao storage.
    Set-EnvValue $envProd 'S3_PUBLIC_ENDPOINT' $url
    if ($texto -notmatch '(?m)^IMAGE_TAG=') { Set-EnvValue $envProd 'IMAGE_TAG' 'latest' }

    Write-Host 'Baixando as imagens e subindo a stack de produção...'
    Invoke-Native docker ($prod + 'pull')
    Invoke-Native docker ($prod + @('up', '-d', '--wait', '--wait-timeout', '900'))

    if (-not (Test-Ready 'http://localhost:3000/api/ready' 10)) {
        throw "A stack subiu, mas http://localhost:3000/api/ready não respondeu. Veja: docker $($prod -join ' ') logs api"
    }
    Write-Host ''
    Write-Host "Sócio Digital no ar: $url" -ForegroundColor Green
    Write-Host 'Mande o link só para o grupo. Ele muda a cada subida.'
    if (-not (Test-Ready "$url/api/ready" 20)) {
        Write-Host 'Aviso: o link ainda não respondeu daqui. O DNS desta rede pode levar alguns minutos para conhecer o endereço novo; em outra rede ele já deve abrir.' -ForegroundColor Yellow
    }
}

function Test-Ready([string] $Url, [int] $Tentativas) {
    for ($i = 1; $i -le $Tentativas; $i++) {
        try { Invoke-WebRequest $Url -UseBasicParsing -TimeoutSec 10 | Out-Null; return $true } catch { Start-Sleep 3 }
    }
    return $false
}

if ($MyInvocation.InvocationName -ne '.') { Main }
