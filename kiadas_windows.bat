@echo off
setlocal
cd /d "%~dp0"
echo === Jelszoszef KIADAS (letoltheto zip) - Windows ===
echo.
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (
  python --version >nul 2>nul && set PY=python
)
if not defined PY goto :nopy
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
set VPY=.venv\Scripts\python.exe
%VPY% -m pip install --upgrade pip >nul || goto :err
%VPY% -m pip install -r requirements.txt -r requirements-build.txt || goto :err
%VPY% -m PyInstaller --noconfirm Jelszoszef.spec || goto :err
if not exist dist\Jelszoszef\Jelszoszef.exe goto :err

echo.
echo === Csomagolas ===
if exist kiadas\Jelszoszef rmdir /s /q kiadas\Jelszoszef
if not exist kiadas mkdir kiadas
robocopy dist\Jelszoszef kiadas\Jelszoszef /MIR /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :err
copy /y installer\Telepites.bat kiadas\Jelszoszef\ >nul
copy /y installer\OLVASSEL.txt kiadas\Jelszoszef\ >nul
if exist kiadas\Jelszoszef-Windows.zip del kiadas\Jelszoszef-Windows.zip
powershell -NoProfile -Command "Compress-Archive -Path 'kiadas\Jelszoszef' -DestinationPath 'kiadas\Jelszoszef-Windows.zip' -CompressionLevel Optimal" || goto :err

powershell -NoProfile -Command "$f=Get-Item 'kiadas\Jelszoszef-Windows.zip'; $h=(Get-FileHash $f -Algorithm SHA256).Hash.ToLower(); $mb=[math]::Round($f.Length/1MB,1).ToString().Replace('.',','); $v=(Select-String -Path 'jelszoszef\__init__.py' -Pattern '\"(.+)\"').Matches[0].Groups[1].Value; $t=\"Verzio: $v`r`nMeret: $mb MB`r`nSHA-256: $h`r`n\"; Set-Content -Path 'kiadas\adatok-windows.txt' -Value $t -Encoding UTF8; Write-Host ''; Write-Host '=========================================================='; Write-Host ' KESZ: kiadas\Jelszoszef-Windows.zip'; Write-Host $t; Write-Host ' Ezt a ket adatot ird be a jelszoszef.html oldalsavjaba.'; if($f.Length -gt 25MB){Write-Host ''; Write-Host ' FIGYELEM: 25 MB felett van! A Cloudflare Pages ezt nem fogadja el,'; Write-Host ' mashol kell tarolni (lasd: weboldal FELTOLTES.txt).'}; Write-Host '=========================================================='"
start "" explorer "kiadas"
goto :end

:nopy
echo HIBA: Nem talalom a Pythont.
goto :end
:err
echo *** HIBA tortent. Masold ki a fenti szoveget, es kuldd el. ***
:end
echo.
pause
