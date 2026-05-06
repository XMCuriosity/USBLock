# USBLock - USB 设备占用检测工具启动器
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "USBLock - USB 设备占用检测工具" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$scriptPath = Join-Path $PSScriptRoot "usb_lock.py"
python $scriptPath

Write-Host ""
Write-Host "按任意键退出..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
