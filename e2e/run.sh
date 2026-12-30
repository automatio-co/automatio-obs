#!/usr/bin/env bash
# Loads the script in the real OBS Studio on a virtual screen, asks with the hotkey and takes pictures.
set -euo pipefail
cd "$(dirname "$0")/.."
export DISPLAY=:97 AUTOMATIO_API_URL=http://127.0.0.1:8765 XDG_CONFIG_HOME=/tmp/obs-config LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb
obs=$XDG_CONFIG_HOME/obs-studio
mkdir -p pictures "$obs/basic/scenes" "$obs/basic/profiles/Test" "$obs/plugin_config/obs-websocket"
for file in global.ini user.ini; do printf '[General]\nFirstRun=true\nInfoIncrement=99\n' > "$obs/$file"; done
printf '[General]\nName=Test\n[Video]\nBaseCX=1280\nBaseCY=720\nOutputCX=1280\nOutputCY=720\n' > "$obs/basic/profiles/Test/basic.ini"
echo '{"server_enabled": true, "server_port": 4455, "auth_required": false, "alerts_enabled": false, "first_load": false}' > "$obs/plugin_config/obs-websocket/config.json"
cat > "$obs/basic/scenes/Test.json" <<J
{"name": "Test", "sources": [], "modules": {"scripts-tool": [{"path": "$PWD/automatio-obs.py", "settings":
  {"key": "test-key", "source": "Answer", "task": "Find the newest stable version of OBS Studio and its release date", "words": 12, "every": 0}}]}}
J
python3 -m venv /tmp/obs-venv && /tmp/obs-venv/bin/pip -q install obsws-python
Xvfb :97 -screen 0 1360x860x24 +extension GLX & sleep 2
openbox & sleep 1
python3 test/stand_in.py &
obs --collection Test --profile Test --disable-shutdown-check --multi > pictures/obs.log 2>&1 &
trap 'kill $(jobs -p) || true' EXIT
/tmp/obs-venv/bin/python e2e/drive.py
