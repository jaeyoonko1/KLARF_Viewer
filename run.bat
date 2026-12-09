@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
if not exist ".venv\Scripts\python.exe" (
  echo 처음 실행: 가상환경을 만듭니다...
  %PY% -m venv .venv || goto fail
)
fc /b requirements.txt .venv\installed-requirements.txt >nul 2>nul
if errorlevel 1 (
  echo 패키지를 설치합니다...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
  copy /y requirements.txt .venv\installed-requirements.txt >nul
)
".venv\Scripts\python.exe" -m app.main %*
if errorlevel 1 goto fail
goto :eof
:fail
echo.
echo 실행에 실패했습니다. 위 메시지의 의미를 GitHub 이슈에 옮겨 적어 주세요.
pause
exit /b 1
