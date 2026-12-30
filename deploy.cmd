@echo off
cd /d "%~dp0"
set BASE_URL=https://soap-supplies-au.pages.dev
py build.py || (pause & exit /b 1)
call npx wrangler pages project create soap-supplies-au --production-branch=main 2>nul
call npx wrangler pages deploy site --project-name=soap-supplies-au --branch=main
pause
