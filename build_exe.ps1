<#
.SYNOPSIS
    Build WallMotion Desktop thành tệp thực thi Windows (.exe) độc lập bằng PyInstaller
    và tự động in mã kiểm tra SHA-256 để dán vào web/app.js.
#>

$ErrorActionPreference = "Stop"
$Python = "d:\pr1\.venv\Scripts\python.exe"

Write-Host "[1/3] Kiểm tra PyInstaller..." -ForegroundColor Cyan
& $Python -m pip show pyinstaller | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Đang cài đặt PyInstaller..." -ForegroundColor Yellow
    & $Python -m pip install pyinstaller
}

Write-Host "[2/3] Đóng gói WallMotion-Setup-v1.0.0.exe..." -ForegroundColor Cyan
& $Python -m PyInstaller `
    --noconfirm `
    --onefile `
    --windowed `
    --name "WallMotion-Setup-v1.0.0" `
    --collect-all customtkinter `
    --collect-all av `
    --hidden-import pystray._win32 `
    --hidden-import core.player_worker `
    main.py

$ExePath = "d:\pr1\dist\WallMotion-Setup-v1.0.0.exe"
if (Test-Path $ExePath) {
    $Hash = (Get-FileHash -Algorithm SHA256 $ExePath).Hash.ToLower()
    $SizeMB = [math]::Round((Get-Item $ExePath).Length / 1MB, 1)
    Write-Host "`n[3/3] Đóng gói thành công!" -ForegroundColor Green
    Write-Host "Tệp       : $ExePath"
    Write-Host "Dung lượng: $SizeMB MB"
    Write-Host "SHA-256   : $Hash"
    Write-Host "`nHãy dán mã SHA-256 và dung lượng trên vào web/app.js sau khi upload GitHub Releases." -ForegroundColor Yellow
}
