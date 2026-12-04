# Auto-teste das funções puras de deploy-pc.ps1 (sem Pester).
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/deploy-pc.tests.ps1
. "$PSScriptRoot\deploy-pc.ps1"
function Assert($cond, $msg) { if (-not $cond) { Write-Host "FALHOU: $msg"; exit 1 } }

$log = "2026-12-03T12:00:00Z INF |  https://brave-otter-12ab.trycloudflare.com  |`n2026-12-03T12:00:01Z INF Registered tunnel connection"
Assert ((Get-TunnelUrl $log) -eq 'https://brave-otter-12ab.trycloudflare.com') 'Get-TunnelUrl acha o endereço'
Assert ((Get-TunnelUrl 'https://api.trycloudflare.com/ é o serviço; https://x-y.trycloudflare.com/') -eq 'https://x-y.trycloudflare.com') 'Get-TunnelUrl devolve sem barra e ignora api.'
Assert ($null -eq (Get-TunnelUrl 'ERR failed to request quick Tunnel')) 'Get-TunnelUrl sem endereço'

$f = (New-TemporaryFile).FullName
Set-Content $f "A=1`nFRONTEND_URL=https://velho.trycloudflare.com`nB=2" -NoNewline
Set-EnvValue $f 'FRONTEND_URL' 'https://novo.trycloudflare.com'
Set-EnvValue $f 'FRONTEND_URL' 'https://novo.trycloudflare.com'
Set-EnvValue $f 'ALLOWED_ORIGINS' '["https://novo.trycloudflare.com","http://localhost:3000"]'
$linhas = Get-Content $f
Assert (@($linhas | Where-Object { $_ -like 'FRONTEND_URL=*' }).Count -eq 1) 'Set-EnvValue substitui sem duplicar'
Assert ($linhas -contains 'FRONTEND_URL=https://novo.trycloudflare.com') 'valor novo gravado'
Assert ($linhas -contains 'ALLOWED_ORIGINS=["https://novo.trycloudflare.com","http://localhost:3000"]') 'chave nova acrescentada'
Assert (($linhas -contains 'A=1') -and ($linhas -contains 'B=2')) 'demais linhas preservadas'
Assert ([IO.File]::ReadAllBytes($f)[0] -ne 0xEF) 'sem BOM'
Remove-Item $f

# PID reaproveitado pelo Windows depois de reiniciar: não pode matar outro programa.
$outro = Start-Process powershell -ArgumentList '-NoProfile', '-Command', 'Start-Sleep 30' -WindowStyle Hidden -PassThru
$pidFile = (New-TemporaryFile).FullName
Set-Content $pidFile $outro.Id
Stop-TunnelProcess $pidFile
Assert (-not $outro.HasExited) 'Stop-TunnelProcess não mata processo que não é cloudflared'
Assert (-not (Test-Path $pidFile)) 'Stop-TunnelProcess apaga o arquivo de PID'
Stop-Process -Id $outro.Id -Force
Stop-TunnelProcess $pidFile  # sem arquivo: não falha

# -Parar remove os containers (down): com restart: always, um stop volta a subir tudo quando o
# Docker reinicia. Cópia do script com .env.prod falso e docker que registra os argumentos.
$falso = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid())
New-Item -ItemType Directory "$falso\scripts", "$falso\backend", "$falso\bin" | Out-Null
Copy-Item "$PSScriptRoot\deploy-pc.ps1" "$falso\scripts\"
Set-Content "$falso\backend\.env.prod" "POSTGRES_PASSWORD=x`nS3_ACCESS_KEY=x`nS3_SECRET_KEY=x`nDEEPSEEK_API_KEY=x"
Set-Content "$falso\bin\docker.cmd" "@echo %* >> `"$falso\docker.log`""
Set-Content "$falso\bin\cloudflared.cmd" '@exit /b 0'
$pathAntes = $env:PATH
$env:PATH = "$falso\bin;$env:PATH"
powershell -NoProfile -ExecutionPolicy Bypass -File "$falso\scripts\deploy-pc.ps1" -Parar | Out-Null
$env:PATH = $pathAntes
$chamadas = Get-Content "$falso\docker.log"
Assert (@($chamadas | Where-Object { $_ -match 'compose .* down\s*$' }).Count -eq 1) '-Parar remove os containers (down)'
Assert (@($chamadas | Where-Object { $_ -match ' stop\s*$' }).Count -eq 0) '-Parar não usa stop'
Remove-Item -Recurse -Force $falso
Write-Host 'ok'
