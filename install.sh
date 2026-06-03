#!/bin/bash
# install.sh — GPi Terminal dependencies installer for RetroPie / Raspberry Pi Zero W
set -e

echo "=== GPi Terminal Installer ==="
echo "Target: Raspberry Pi Zero W / RetroPie"
echo ""

# Update package list
echo "[1/5] Updating package list..."
sudo apt-get update -qq

# Install system packages
echo "[2/5] Installing system packages..."
sudo apt-get install -y \
    python3 \
    python3-pip \
    python3-pygame \
    python3-evdev \
    evtest \
    joystick \
    libsdl2-dev \
    libsdl2-image-dev \
    libsdl2-ttf-dev \
    fonts-dejavu-core \
    tmux \
    openssh-client

# Install Python packages (prefer system packages, pip as fallback)
echo "[3/5] Installing Python packages..."
sudo pip3 install --break-system-packages evdev 2>/dev/null || \
    sudo pip3 install evdev 2>/dev/null || true

# Make scripts executable
echo "[4/5] Setting permissions..."
chmod +x "$(dirname "$0")/launch.sh"
chmod +x "$(dirname "$0")/gpi_terminal.py"
chmod +x "$(dirname "$0")/map_buttons.py"

# RetroPie Ports integration
echo "[5/5] Installing RetroPie Ports entry..."
PORTS_DIR="$HOME/RetroPie/roms/ports"
if [ -d "$PORTS_DIR" ]; then
    SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
    cp "$SCRIPT_DIR/retropie/GPiTerminal.sh" "$PORTS_DIR/GPiTerminal.sh"
    chmod +x "$PORTS_DIR/GPiTerminal.sh"
    echo "  ✓ Installed to $PORTS_DIR/GPiTerminal.sh"
else
    echo "  ⚠ RetroPie roms/ports not found — skipping. Copy retropie/GPiTerminal.sh manually."
fi

echo ""
echo "=== Installation complete! ==="
echo ""
echo "Next steps:"
echo "  1. Discover button indices:  python3 map_buttons.py"
echo "  2. Start terminal:           bash launch.sh"
echo "  3. Or use RetroPie menu:     Ports → GPi Terminal"
echo ""
echo "SSH mode: edit config.json, set use_ssh=true, fill ssh_host and ssh_user."
echo ""
