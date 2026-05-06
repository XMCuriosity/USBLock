@echo off
chcp 65001 >nul
title USBLock - USB 设备占用检测工具
echo ========================================
echo USBLock - USB 设备占用检测工具
echo ========================================
echo.
python "%~dp0usb_lock.py"
pause
