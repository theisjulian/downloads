# Probe-Installation auf dem Bau-Rechner: Paket mit einem Test-Zertifikat signieren,
# installieren und prüfen, dass Windows es annimmt. Das Store-Paket selbst bleibt unsigniert.
$ErrorActionPreference = 'Stop'
$signtool = (Get-ChildItem 'C:\Program Files (x86)\Windows Kits\10\bin\10.*\x64\signtool.exe' | Sort-Object FullName | Select-Object -Last 1).FullName
$res = Get-Content store-out\ergebnis.json -Raw | ConvertFrom-Json
foreach ($r in $res) {
  $pub = $r.identity.publisher
  $cert = New-SelfSignedCertificate -Type Custom -Subject $pub -KeyUsage DigitalSignature -FriendlyName 'Probe' `
          -CertStoreLocation 'Cert:\CurrentUser\My' -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}')
  $pfx = "probe-$($r.app).pfx"; $pw = ConvertTo-SecureString 'probe' -AsPlainText -Force
  Export-PfxCertificate -Cert $cert -FilePath $pfx -Password $pw | Out-Null
  Export-Certificate -Cert $cert -FilePath "probe-$($r.app).cer" | Out-Null
  Import-Certificate -FilePath "probe-$($r.app).cer" -CertStoreLocation 'Cert:\LocalMachine\TrustedPeople' | Out-Null
  $test = "probe-$($r.app).msix"; Copy-Item "store-out\$($r.file)" $test
  & $signtool sign /fd SHA256 /f $pfx /p probe $test
  if ($LASTEXITCODE -ne 0) { throw "Signieren fehlgeschlagen" }
  Add-AppxPackage -Path $test
  $p = Get-AppxPackage -Name $r.identity.name
  if (-not $p) { throw "$($r.app): Installation nicht gefunden" }
  Write-Host "OK $($r.app): installiert als $($p.PackageFullName) in $($p.InstallLocation)"
  Remove-AppxPackage -Package $p.PackageFullName
}
