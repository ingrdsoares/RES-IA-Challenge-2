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

function Main {
}

if ($MyInvocation.InvocationName -ne '.') { Main }
