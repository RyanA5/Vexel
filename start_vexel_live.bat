@echo off
cd /d C:\Users\RyanW\Desktop\Vexel_VXL
start "Vexel Web Server" cmd /k py run_server.py
timeout /t 2 /nobreak >nul
py auto_sync_tunnel.py
pause
