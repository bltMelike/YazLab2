# Kullanim (YazLab2 ana klasorunden):  .\deney_calistir.ps1 -Senaryo S2 -Mod adaptif -Tohum 1
param([string]$Senaryo = "S1", [string]$Mod = "adaptif", [string]$Tohum = "1")
docker compose restart spark karar-servisi
Write-Host "Spark'in hazirlanmasi bekleniyor (40 sn)..."
Start-Sleep -Seconds 40
$env:SENARYO = $Senaryo; $env:MOD = $Mod; $env:TOHUM = $Tohum; $env:GUI = "0"
Push-Location Sumo
python simulasyon.py
Pop-Location
