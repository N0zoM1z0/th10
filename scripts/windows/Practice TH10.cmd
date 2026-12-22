@echo off
setlocal
set "__COMPAT_LAYER=DISABLEDXMAXIMIZEDWINDOWEDMODE"
"%~dp0th10-practice.exe"
if errorlevel 1 pause
