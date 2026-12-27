# Buka Sekat yang sudah terpasang di mesin bersih, ambil gambarnya, lalu copot.
$ErrorActionPreference = 'Stop'
$app = "$env:LOCALAPPDATA\Programs\Sekat"
$menu = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Sekat.lnk"
if (-not (Test-Path $menu)) { throw "GAGAL: tidak ada di menu Start" }
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
$p = Start-Process "$app\sekat.exe" -PassThru
foreach ($i in 1..30) { Start-Sleep 1; $p.Refresh(); if ($p.HasExited -or $p.MainWindowTitle) { break } }
Start-Sleep 3
& "$PSScriptRoot\layar.ps1" "$PWD\gambar\terpasang.png"
if ($p.HasExited) { throw "GAGAL: Sekat langsung tertutup, kode $($p.ExitCode)" }
if ($p.MainWindowTitle -ne 'Sekat') { throw "GAGAL: judul jendela '$($p.MainWindowTitle)'" }
"LOLOS terbuka di mesin bersih"
Stop-Process $p -Force; Start-Sleep 1
Start-Process "$app\unins000.exe" "/VERYSILENT","/SUPPRESSMSGBOXES" -Wait
foreach ($i in 1..20) { if (-not (Test-Path "$app\sekat.exe")) { break }; Start-Sleep 1 }
if ((Test-Path "$app\sekat.exe") -or (Test-Path $menu)) { throw "GAGAL: masih ada sisa setelah dicopot" }
"LOLOS tercopot"
