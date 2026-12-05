@echo off
rem ASCII-only launcher: Chinese text is printed by qoder-purge.ps1
setlocal
set "PSX=powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0qoder-purge.ps1""
where pwsh.exe >nul 2>nul && set "PSX=pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0qoder-purge.ps1""
if not "%~1"=="" (
  %PSX% -Action %*
  goto end
)
%PSX% -Action menu
echo.
pause
:end
endlocal