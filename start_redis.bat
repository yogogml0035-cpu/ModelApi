@echo off
chcp 65001 >nul
echo Starting Redis Server...
echo.

REM Check if Redis exists
if not exist "C:\redis\redis-server.exe" (
    echo Error: Redis not found
    echo Redis should be installed at C:\redis\
    echo.
    echo Please install Redis or modify the Redis path in this script
    pause
    exit /b 1
)

echo Starting Redis Server...
cd /d C:\redis
start "Redis Server" redis-server.exe redis.windows.conf
echo Redis started in new window
echo Port: 6379
echo.
timeout /t 2 >nul
echo Testing Redis connection...
redis-cli.exe ping
echo.
pause
