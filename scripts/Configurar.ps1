$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (Test-Path ".env") { throw "Ya existe .env. No se sobrescriben secretos." }
function Nuevo-Secreto {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [Convert]::ToBase64String($bytes).Replace('+','-').Replace('/','_')
}
$owner = Nuevo-Secreto
$app = Nuevo-Secreto
$mfa = Nuevo-Secreto
$content = "DB_OWNER_PASSWORD=$owner`nDB_APP_PASSWORD=$app`nMFA_KEY=$mfa`n"
[IO.File]::WriteAllText((Join-Path (Get-Location) '.env'), $content, (New-Object Text.UTF8Encoding($false)))
Write-Host "Configurado. Protege el archivo .env y no lo compartas."
