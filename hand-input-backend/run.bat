@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First create .venv and install dependencies. See README.md.
  pause
  exit /b 1
)

rem Relay to Visionpad (ws://127.0.0.1:8765); it reconnects until the server below is up.
start "" /b ".venv\Scripts\python.exe" visionpad_bridge.py

rem Keep the camera open instead of pressing Start Camera: start it whenever it is not
rem running, and restart it after frames stall (the backend stops when frames stop).
start "" /b powershell -NoProfile -ExecutionPolicy Bypass -Command "$api='http://127.0.0.1:8766'; $stalled=0; while ($true) { Start-Sleep 2; try { $s = Invoke-RestMethod ($api + '/tracking') -TimeoutSec 2 } catch { continue }; if ($s.reason -eq 'frame_timeout') { $stalled++; if ($stalled -ge 2) { Write-Host 'Camera frames stopped; restarting the camera.'; try { Invoke-RestMethod -Method Post ($api + '/camera/stop') -TimeoutSec 5 | Out-Null } catch {}; $stalled=0 } } elseif (@('not_started','stopped','error') -contains $s.camera) { $stalled=0; try { Invoke-RestMethod -Method Post ($api + '/camera/start') -TimeoutSec 5 | Out-Null } catch {} } else { $stalled=0 } }"

rem Ctrl+C or closing this window also ends the bridge and the camera watcher.
echo Open http://127.0.0.1:8766 to see the camera.
".venv\Scripts\python.exe" -m hand_input --config config.toml
pause
