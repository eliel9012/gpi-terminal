#!/bin/bash
# launch.sh — Launch GPi Terminal
# Works both inside RetroPie (framebuffer) and on desktop (windowed).

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Framebuffer mode: SDL renders directly to screen without X11
# Required for RetroPie / EmulationStation environment
if [ -z "$DISPLAY" ]; then
    export SDL_VIDEODRIVER=fbcon
    export SDL_FBDEV=/dev/fb0
    export SDL_MOUSEDRV=TSLIB
fi

# Disable SDL audio to avoid ALSA errors on Pi Zero
export SDL_AUDIODRIVER=dummy

# Navigate to project dir so config.json is found via relative path
cd "$SCRIPT_DIR"

exec python3 gpi_terminal.py "$@"
