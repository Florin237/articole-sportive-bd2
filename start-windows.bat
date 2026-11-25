@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Pornesc Tribuna...
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 app.py %*
  goto end
)
python --version >nul 2>nul
if %errorlevel%==0 (
  python app.py %*
  goto end
)
echo.
echo Python nu este instalat pe acest calculator.
echo Descarca Python 3 de la https://www.python.org/downloads/ si bifeaza "Add python.exe to PATH" la instalare.
:end
echo.
pause
