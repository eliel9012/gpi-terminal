# GPi Terminal

Virtual keyboard SSH/local terminal for **GPi Case** running RetroPie on Raspberry Pi Zero W.

No physical keyboard needed — navigate with D-pad, type with face buttons.

![GPi Terminal preview](preview.png)

```
┌─────────────────────────────────────────┐
│ pi@remote:~$ ssh pi@192.168.1.10        │  ← terminal output
│ pi@remote:~$ ls -la                     │
│ total 48                                │
├─────────────────────────────────────────┤
│ [abc]  q w e r t y u i o p             │  ← virtual keyboard
│        a s d f g h j k l ;             │    selected key highlighted
│        z x c v b n m , . /             │
│   SPC ESC TAB CTL @ - _ : ~ |          │
└─────────────────────────────────────────┘
 A=key  B=bksp  Start=↵  Sel=mode  L/R=scroll
```

---

## Controls

| Button         | Action                              |
|----------------|-------------------------------------|
| D-pad          | Navigate keyboard                   |
| **A**          | Press selected key                  |
| **B**          | Backspace                           |
| **X**          | Tab (shortcut)                      |
| **Y**          | Esc (shortcut)                      |
| **Start**      | Enter / Return                      |
| **Select**     | Cycle keyboard mode: abc → ABC → 123|
| **L**          | Scroll terminal up                  |
| **R**          | Scroll terminal down                |
| Select + Start | **Quit**                            |

### Keyboard Modes
- **abc** — lowercase letters + symbols
- **ABC** — uppercase letters
- **123** — numbers + special characters

### Ctrl Key
Select `CTL` on keyboard → highlighted red → next key press sent as Ctrl+key.  
Example: CTL → C = `Ctrl+C` (interrupt process).

---

## Installation

### 1. Clone the repo
```bash
cd ~
git clone https://github.com/eliel9012/gpi-terminal.git
```

### 2. Install dependencies
```bash
cd gpi-terminal
bash install.sh
```

Dependencies installed:
- `python3-pygame` (rendering + joystick)
- `python3-evdev` (low-level input, optional)
- `evtest`, `joystick` (button discovery tools)
- `openssh-client` (SSH sessions)
- `tmux` (optional session multiplexer)
- `fonts-dejavu-core` (monospace font)

### 3. Discover button indices
```bash
python3 map_buttons.py
```
Follow prompts, press each button. Saves to `config.json` automatically.

**Alternative tools:**
```bash
# System-level event testing
sudo evtest /dev/input/event0

# Joystick testing
jstest /dev/input/js0

# List input devices
ls -la /dev/input/
cat /proc/bus/input/devices
```

### 4. (Optional) Configure SSH
Edit `config.json`:
```json
{
    "use_ssh":   true,
    "ssh_host":  "192.168.1.10",
    "ssh_user":  "pi"
}
```

For custom port:
```json
{
    "ssh_extra": ["-p", "2222"]
}
```

### 5. Launch
```bash
bash launch.sh
```

---

## RetroPie Integration

### Method A — Ports folder (recommended, zero config)
```bash
cp retropie/GPiTerminal.sh ~/RetroPie/roms/ports/
```
Restart EmulationStation → **Ports → GPi Terminal**.

### Method B — Custom system
See `retropie/es_systems_example.cfg` for a dedicated system entry.

---

## Config Reference (`config.json`)

| Key              | Default | Description                         |
|------------------|---------|-------------------------------------|
| `button_a`       | 0       | Select / insert key                 |
| `button_b`       | 1       | Backspace                           |
| `button_x`       | 2       | Tab shortcut                        |
| `button_y`       | 3       | Esc shortcut                        |
| `button_select`  | 4       | Cycle keyboard mode                 |
| `button_start`   | 6       | Enter                               |
| `button_l`       | 9       | Scroll terminal up                  |
| `button_r`       | 10      | Scroll terminal down                |
| `hat_index`      | 0       | D-pad hat index                     |
| `axis_x`         | 0       | Analog axis X (fallback D-pad)      |
| `axis_y`         | 1       | Analog axis Y (fallback D-pad)      |
| `axis_dead`      | 0.5     | Deadzone for analog axes            |
| `use_ssh`        | false   | Open SSH session instead of bash    |
| `ssh_host`       | —       | SSH target IP/hostname              |
| `ssh_user`       | pi      | SSH username                        |
| `ssh_extra`      | []      | Extra SSH args (e.g. `["-p","22"]`) |
| `move_delay_ms`  | 180     | ms between D-pad key repeat         |
| `fullscreen`     | true    | Fullscreen (false = windowed)       |

---

## Architecture

```
gpi_terminal.py
├── Terminal          — pty subprocess (bash or ssh), threaded reader
├── VirtualKeyboard   — layout state (3 modes), cursor position
├── draw_terminal()   — renders output lines (ANSI stripped)
├── draw_keyboard()   — renders QWERTY grid, highlights selection
└── main()            — pygame loop: events → Terminal → draw
```

**Why pygame?**
- Built-in joystick/gamepad support (`pygame.joystick`)
- SDL runs on raw Linux framebuffer (`SDL_VIDEODRIVER=fbcon`) — no X11 needed
- Full rendering control for the split layout
- Sufficient performance on Pi Zero W at 30 FPS

**Why not curses?**
- No native joystick support (would need evdev separately)
- No pixel control over layout
- Terminal emulation within curses is complex

**pty.openpty()** gives a real pseudo-terminal:
- SSH/bash see a proper TTY, not a pipe
- Line editing (readline), colors, prompts work correctly
- Window size set via `TIOCSWINSZ` ioctl

---

## Pi Zero W Limitations

| Limitation              | Impact                                     |
|-------------------------|--------------------------------------------|
| Single-core 1GHz ARM    | 30 FPS limit; avoid heavy pygame effects  |
| 512 MB RAM              | Fine for this app; avoid large SSH jumps  |
| No hardware float (ARMv6) | Python/pygame slower than Pi 2+         |
| USB OTG only            | One USB device at a time                  |
| MicroSD I/O             | Slow if card is slow; use class 10+       |
| WiFi heat               | SSH over WiFi: stable but may throttle    |

Expected performance: **~25–30 FPS** with smooth D-pad navigation.

---

## Typical SSH Commands (examples)

```bash
ssh pi@192.168.1.10
ssh -p 2222 user@server.local
cd /home/pi
ls -la
sudo systemctl status nginx
nano arquivo.txt
tmux new -s main
htop
```

---

## Future Improvements

- [ ] **Command history** — Up/Down arrows cycle previous commands (store in `~/.gpi_history`)
- [ ] **SSH host list** — Select screen with saved hosts (pick with D-pad, no typing IP)
- [ ] **Macros** — Pre-defined strings mapped to L+A, R+A, etc.
- [ ] **tmux integration** — Attach to existing session, split panes
- [ ] **Clipboard** — Copy last terminal line with X+A
- [ ] **Symbol quick-bar** — Most-used symbols (`/`, `-`, `@`, `~`) accessible via shoulder combos
- [ ] **SSH key auth** — Pre-configure `~/.ssh/authorized_keys` for passwordless login
- [ ] **Font size toggle** — Y+Select cycles font sizes
- [ ] **Screen brightness** — GPi Case hardware brightness control
- [ ] **Battery indicator** — Read from `/sys/class/power_supply/` if available

---

## License

MIT
