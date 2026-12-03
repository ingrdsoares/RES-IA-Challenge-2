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
Write-Host 'ok'
