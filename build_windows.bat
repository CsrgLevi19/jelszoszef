@echo off
setlocal
cd /d "%~dp0"
echo === Jelszoszef Windows build ===
echo.

REM --- Python keresese (python vagy py launcher) ---
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (
  python --version >nul 2>nul && set PY=python
)
if not defined PY (
  echo HIBA: Nem talalom a Pythont. Telepitsd a python.org-rol, es pipald be az "Add python.exe to PATH" opciot.
  goto :err
)
echo Python: %PY%

if not exist .venv\Scripts\python.exe (
  echo Virtualis kornyezet letrehozasa...
  %PY% -m venv .venv || goto :err
)
set VPY=.venv\Scripts\python.exe

echo.
echo === Csomagok telepitese ===
%VPY% -m pip install --upgrade pip || goto :err
%VPY% -m pip install -r requirements.txt -r requirements-build.txt || goto :err

echo.
echo === Program forditasa (PyInstaller) ===
%VPY% -m PyInstaller --noconfirm Jelszoszef.spec || goto :err
if not exist dist\Jelszoszef\Jelszoszef.exe (
  echo HIBA: nem jott letre a dist\Jelszoszef\Jelszoszef.exe
  goto :err
)

echo.
echo === Telepito keszitese (Inno Setup) ===
set ISCC=
for %%P in (
  "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
  "%ProgramFiles%\Inno Setup 6\ISCC.exe"
  "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
  "%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe"
  "%ProgramFiles%\Inno Setup 7\ISCC.exe"
  "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe"
) do (
  if not defined ISCC if exist %%P set ISCC=%%P
)
if not defined ISCC (
  for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set ISCC="%%I"
)
if not defined ISCC goto :noinno
echo Inno Setup: %ISCC%
%ISCC% installer\jelszoszef.iss || goto :err

echo.
echo ==========================================================
echo  KESZ: installer\Output\Jelszoszef-Setup.exe
echo ==========================================================
start "" explorer "installer\Output"
goto :end

:noinno
echo Inno Setup nem talalhato - telepites a telepites_windows.bat-tal.
echo.
call telepites_windows.bat
goto :eof

:err
echo.
echo *** HIBA tortent. Masold ki a fenti szoveget, es kuldd el. ***
:end
echo.
pause
