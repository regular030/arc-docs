@echo off
setlocal EnableExtensions DisableDelayedExpansion
title ARC motherboard SIwave
set "ARC_SIWAVE_SCRIPT=%~dp0run_arc_siwave.ps1"
if not exist "%ARC_SIWAVE_SCRIPT%" (
    echo Put this file in the checkout's tools\siwave folder, next to run_arc_siwave.ps1.
    pause
    exit /b 1
)

set "ARC_SIWAVE_MODE=-InspectOnly"
if not exist "%~dp0..\..\hardware\motherboard\simulation\motherboard.local.json" (
    echo No motherboard.local.json found. Starting inspection.
    goto run
)

"%SystemRoot%\System32\choice.exe" /C ISQ /N /M "[I] Inspect  [S] Solve with reviewed inputs  [Q] Quit: "
if errorlevel 4 goto menu_error
if errorlevel 3 exit /b 0
if errorlevel 2 goto solve
if errorlevel 1 goto run
exit /b 0

:solve
set "ARC_SIWAVE_MODE="

:run
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -Command "$ErrorActionPreference = 'Stop'; $global:LASTEXITCODE = 0; & $env:ARC_SIWAVE_SCRIPT %ARC_SIWAVE_MODE%; exit $LASTEXITCODE"
set "ARC_SIWAVE_CODE=%ERRORLEVEL%"
echo.
echo SIwave launcher exit code %ARC_SIWAVE_CODE%. View the summary path above if a run started.
pause
endlocal & exit /b %ARC_SIWAVE_CODE%

:menu_error
echo Could not read the launcher menu.
pause
exit /b 1
