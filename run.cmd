@echo off
cd /d "%~dp0"
py build.py || (pause & exit /b 1)
start "" http://localhost:8080
py -m http.server 8080 --bind 127.0.0.1 --directory site
pause
