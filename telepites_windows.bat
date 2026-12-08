@echo off
REM Jelszoszef "telepitese" Inno Setup nelkul:
REM a dist\Jelszoszef mappat bemasolja a felhasznaloi Programs mappaba,
REM es parancsikont tesz a Start menube es az Asztalra.
REM A jelszavaid (szef.jszf) kulon helyen vannak, ujratelepiteskor nem vesznek el.
cd /d "%~dp0"
set "SRC=%~dp0dist\Jelszoszef"
set "DEST=%LOCALAPPDATA%\Programs\Jelszoszef"

if not exist "%SRC%\Jelszoszef.exe" goto :nobuild

echo Program masolasa ide: %DEST%
taskkill /im Jelszoszef.exe /f >nul 2>nul
robocopy "%SRC%" "%DEST%" /MIR /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :err

echo Parancsikonok letrehozasa...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$n='Jelsz'+[char]0xF3+'sz'+[char]0xE9+'f.lnk'; $t=Join-Path $env:LOCALAPPDATA 'Programs\Jelszoszef\Jelszoszef.exe'; $w=New-Object -ComObject WScript.Shell; foreach($d in @([Environment]::GetFolderPath('Programs'),[Environment]::GetFolderPath('Desktop'))){ $l=$w.CreateShortcut((Join-Path $d $n)); $l.TargetPath=$t; $l.WorkingDirectory=(Split-Path $t); $l.IconLocation=$t; $l.Save() }"
if errorlevel 1 goto :err

echo.
echo ==========================================================
echo  KESZ! Inditas: Start menu vagy Asztal - Jelszoszef ikon
echo ==========================================================
start "" "%DEST%\Jelszoszef.exe"
goto :end

:nobuild
echo HIBA: Nincs meg a dist\Jelszoszef\Jelszoszef.exe - elobb futtasd a build_windows.bat-ot.
goto :end
:err
echo *** HIBA tortent a telepites kozben. Masold ki a fenti szoveget, es kuldd el. ***
:end
echo.
pause
