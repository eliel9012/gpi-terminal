#!/bin/bash
# GPiTerminal.sh — RetroPie Ports entry for GPi Terminal
# Place this file in ~/RetroPie/roms/ports/

# Path to gpi-terminal installation
GPI_TERMINAL_DIR="$HOME/gpi-terminal"

if [ ! -f "$GPI_TERMINAL_DIR/gpi_terminal.py" ]; then
    echo "GPi Terminal not found at $GPI_TERMINAL_DIR"
    echo "Clone from: https://github.com/eliel9012/gpi-terminal"
    sleep 3
    exit 1
fi

bash "$GPI_TERMINAL_DIR/launch.sh"
