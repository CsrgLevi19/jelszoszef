@echo off
REM Jelszoszef telepitese: a program mappajat bemasolja a felhasznaloi Programs
REM mappaba, es parancsikont tesz a Start menube es az Asztalra.
REM A jelszavaid (szef.jszf) kulon helyen vannak, ujratelepiteskor nem vesznek el.
cd /d "%~dp0"
set "SRC=%~dp0"
set "DEST=%LOCALAPPDATA%\Programs\Jelszoszef"

if not exist "%SRC%Jelszoszef.exe" goto :nofile

echo Jelszoszef telepitese ide: %DEST%
taskkill /im Jelszoszef.exe /f >nul 2>nul
robocopy "%SRC%." "%DEST%" /MIR /XF Telepites.bat OLVASSEL.txt /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :err

powershell -NoProfile -ExecutionPolicy Bypass -Command "$n='Jelsz'+[char]0xF3+'sz'+[char]0xE9+'f.lnk'; $t=Join-Path $env:LOCALAPPDATA 'Programs\Jelszoszef\Jelszoszef.exe'; $w=New-Object -ComObject WScript.Shell; foreach($d in @([Environment]::GetFolderPath('Programs'),[Environment]::GetFolderPath('Desktop'))){ $l=$w.CreateShortcut((Join-Path $d $n)); $l.TargetPath=$t; $l.WorkingDirectory=(Split-Path $t); $l.IconLocation=$t; $l.Save() }"
if errorlevel 1 goto :err

echo.
echo ==========================================================
echo  KESZ! Inditas: Start menu vagy Asztal - Jelszoszef ikon
echo  (A kicsomagolt mappa most mar torolheto.)
echo ==========================================================
start "" "%DEST%\Jelszoszef.exe"
goto :end

:nofile
echo HIBA: a Telepites.bat-ot a kicsomagolt Jelszoszef mappabol inditsd
echo (ugyanott, ahol a Jelszoszef.exe van), ne a zip-en belulrol.
goto :end
:err
echo *** HIBA tortent a telepites kozben. ***
:end
echo.
pause
