@echo off
chcp 65001 >nul
echo Starting ModelApi Complete Service...
echo.

echo 1. Starting Redis Server...
start "Redis Server" cmd /c start_redis.bat

echo.
echo 2. Waiting for Redis to start...
timeout /t 3 /nobreak >nul

echo.
echo 3. Starting ModelApi Service...
start "ModelApi Server" cmd /c start_modelapi.bat

echo.
echo All services started in new windows:
echo - Redis Server window
echo - ModelApi Server window
echo.
echo Press any key to close this window...
pause >nul
