#!/usr/bin/env python3
"""
gpi_terminal.py — Virtual keyboard SSH/local terminal for GPi Case on Raspberry Pi Zero W.

Controls:
  D-pad          : navigate keyboard
  A              : press selected key
  B              : Backspace
  Start          : Enter
  Select (tap)   : cycle keyboard mode (abc → ABC → 123)
  Select + Start : quit
  L / R          : scroll terminal output up / down
"""

import pygame
import pty
import os
import select
import subprocess
import json
import sys
import threading
import time
import fcntl
import termios
import struct

# ─── Screen constants (GPi Case 320×240) ─────────────────────────────────────
SCREEN_W  = 320
SCREEN_H  = 240
TERM_H    = 135   # top section: terminal output
KB_H      = 105   # bottom section: keyboard
FPS       = 30

# ─── Palette ─────────────────────────────────────────────────────────────────
BLACK  = (  0,   0,   0)
WHITE  = (255, 255, 255)
GREEN  = (  0, 210,  80)
BLUE   = ( 20,  80, 200)
GRAY   = ( 90,  90,  90)
DGRAY  = ( 22,  22,  22)
LGRAY  = (170, 170, 170)
YELLOW = (220, 200,   0)
RED    = (200,  40,  40)
CYAN   = (  0, 200, 200)

# ─── Keyboard layouts ─────────────────────────────────────────────────────────
KB_LOWER = [
    ['q','w','e','r','t','y','u','i','o','p'],
    ['a','s','d','f','g','h','j','k','l',';'],
    ['z','x','c','v','b','n','m',',','.', '/'],
    ['SPC','ESC','TAB','CTL','@','-','_',':','~','|'],
]

KB_UPPER = [
    ['Q','W','E','R','T','Y','U','I','O','P'],
    ['A','S','D','F','G','H','J','K','L',':'],
    ['Z','X','C','V','B','N','M','!','?', '/'],
    ['SPC','ESC','TAB','CTL','@','-','_',':','~','|'],
]

KB_NUMS = [
    ['1','2','3','4','5','6','7','8','9','0'],
    ['!','@','#','$','%','^','&','*','(', ')'],
    ['-','_','=','+','[',']','{','}','<', '>'],
    ['SPC','ESC','TAB','CTL','/','\\','|','~','`','"'],
]

LAYOUTS    = [KB_LOWER, KB_UPPER, KB_NUMS]
MODE_NAMES = ['abc', 'ABC', '123']

# ─── Special key → byte mapping ───────────────────────────────────────────────
SPECIAL = {
    'SPC': ' ',
    'ESC': '\x1b',
    'TAB': '\t',
    'CTL': None,   # toggle ctrl mode; handled in main loop
    '\n':  '\n',
}

# ─── Default config (overridden by config.json) ───────────────────────────────
DEFAULT_CONFIG = {
    # Joystick button indices — discover with map_buttons.py
    "button_a":      0,
    "button_b":      1,
    "button_x":      2,
    "button_y":      3,
    "button_select": 4,
    "button_start":  6,
    "button_l":      9,
    "button_r":      10,
    # Hat / axis fallback
    "hat_index":     0,
    "axis_x":        0,
    "axis_y":        1,
    "axis_dead":     0.5,
    # SSH — set use_ssh=true and fill host/user to open SSH session instead of bash
    "use_ssh":       False,
    "ssh_host":      "192.168.1.1",
    "ssh_user":      "pi",
    "ssh_extra":     [],        # extra args e.g. ["-p","2222"]
    # Misc
    "move_delay_ms": 180,       # ms between key-nav repeats
    "fullscreen":    True
}


def load_config(path: str) -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(path):
        with open(path) as f:
            cfg.update(json.load(f))
    return cfg


# ─── PTY Terminal ─────────────────────────────────────────────────────────────
class Terminal:
    """Manages a pty-backed subprocess (bash or ssh)."""

    MAX_LINES = 200
    COLS      = 53   # approximate chars that fit in 320px at font size ~6px

    def __init__(self, cfg: dict):
        self.cfg          = cfg
        self.lines: list  = []      # completed output lines
        self.cur_line: str = ""     # line currently being built
        self.scroll       = 0       # lines scrolled up from bottom
        self._lock        = threading.Lock()
        self._ctrl_seqs   = b""     # leftover partial escape sequence
        self._start_proc()

    def _start_proc(self):
        if self.cfg.get("use_ssh") and self.cfg.get("ssh_host"):
            cmd = (
                ["ssh"]
                + self.cfg.get("ssh_extra", [])
                + [f"{self.cfg['ssh_user']}@{self.cfg['ssh_host']}"]
            )
        else:
            cmd = ["/bin/bash", "--norc", "--noprofile"]

        self.master_fd, slave_fd = pty.openpty()

        # Tell the slave its window size
        win = struct.pack("HHHH", 12, self.COLS, SCREEN_W, TERM_H)
        fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, win)

        self.proc = subprocess.Popen(
            cmd,
            stdin=slave_fd, stdout=slave_fd, stderr=slave_fd,
            close_fds=True, env={**os.environ, "TERM": "xterm-256color"},
        )
        os.close(slave_fd)

        # Non-blocking reads on master
        fl = fcntl.fcntl(self.master_fd, fcntl.F_GETFL)
        fcntl.fcntl(self.master_fd, fcntl.F_SETFL, fl | os.O_NONBLOCK)

        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _reader(self):
        buf = b""
        while True:
            try:
                r, _, _ = select.select([self.master_fd], [], [], 0.05)
                if r:
                    chunk = os.read(self.master_fd, 2048)
                    if not chunk:
                        break
                    buf += chunk
                    decoded = buf.decode("utf-8", errors="replace")
                    buf = b""
                    self._ingest(decoded)
            except OSError:
                break
            except Exception:
                time.sleep(0.05)

    def _ingest(self, text: str):
        """Parse raw terminal bytes → plain display lines (strip ANSI)."""
        with self._lock:
            i = 0
            while i < len(text):
                ch = text[i]
                if ch == '\x1b':
                    # Skip ANSI escape sequence
                    if i + 1 < len(text) and text[i+1] == '[':
                        end = text.find('m', i+2)
                        if end == -1:
                            end = text.find('J', i+2)
                        if end == -1:
                            end = text.find('H', i+2)
                        if end == -1:
                            end = i + 6
                        i = end + 1
                        continue
                    else:
                        i += 1
                        continue
                elif ch == '\r':
                    self.cur_line = ""
                elif ch == '\n':
                    self.lines.append(self.cur_line)
                    self.cur_line = ""
                    if len(self.lines) > self.MAX_LINES:
                        self.lines.pop(0)
                elif ch == '\x08':  # backspace
                    self.cur_line = self.cur_line[:-1]
                elif ch == '\x07':  # bell — ignore
                    pass
                else:
                    self.cur_line += ch
                i += 1

    def get_view(self, n_rows: int) -> list:
        """Return last n_rows lines (with current prompt line), adjusted for scroll."""
        with self._lock:
            all_lines = self.lines + [self.cur_line]
            end   = len(all_lines) - self.scroll
            start = max(0, end - n_rows)
            return all_lines[start:end]

    def send(self, data: str):
        try:
            os.write(self.master_fd, data.encode())
        except OSError:
            pass

    def scroll_up(self):
        with self._lock:
            self.scroll = min(self.scroll + 3, max(0, len(self.lines) - 1))

    def scroll_down(self):
        with self._lock:
            self.scroll = max(0, self.scroll - 3)

    def alive(self) -> bool:
        return self.proc.poll() is None

    def close(self):
        try:
            self.proc.terminate()
        except Exception:
            pass
        try:
            os.close(self.master_fd)
        except Exception:
            pass


# ─── Virtual Keyboard ─────────────────────────────────────────────────────────
class VirtualKeyboard:
    def __init__(self):
        self.mode = 0
        self.row  = 0
        self.col  = 0

    @property
    def layout(self):
        return LAYOUTS[self.mode]

    @property
    def selected_key(self) -> str:
        r = min(self.row, len(self.layout) - 1)
        c = min(self.col, len(self.layout[r]) - 1)
        return self.layout[r][c]

    def move(self, dr: int, dc: int):
        layout = self.layout
        if dr:
            self.row = (self.row + dr) % len(layout)
        row_len = len(layout[self.row])
        self.col = min(self.col, row_len - 1)  # clamp after row change
        if dc:
            self.col = (self.col + dc) % row_len

    def next_mode(self):
        self.mode = (self.mode + 1) % len(LAYOUTS)
        # clamp position to new layout bounds
        layout = self.layout
        self.row = min(self.row, len(layout) - 1)
        self.col = min(self.col, len(layout[self.row]) - 1)


# ─── Rendering ────────────────────────────────────────────────────────────────
def draw_terminal(surf: pygame.Surface, term: Terminal, font, rect):
    rx, ry, rw, rh = rect
    surf.fill(DGRAY, rect)
    pygame.draw.rect(surf, GREEN, rect, 1)

    ch = font.get_height() + 1
    n_rows = (rh - 4) // ch
    lines  = term.get_view(n_rows)

    for i, line in enumerate(lines):
        # Clip to width
        max_chars = (rw - 6) // max(font.size("A")[0], 1)
        text_surf = font.render(line[-max_chars:], False, GREEN)
        surf.blit(text_surf, (rx + 3, ry + 2 + i * ch))

    # Scroll indicator
    if term.scroll > 0:
        ind = font.render(f"↑{term.scroll}", False, YELLOW)
        surf.blit(ind, (rx + rw - 30, ry + 2))


def draw_keyboard(surf: pygame.Surface, kb: VirtualKeyboard, font, rect, ctrl_on: bool):
    rx, ry, rw, rh = rect
    surf.fill(BLACK, rect)
    pygame.draw.rect(surf, GRAY, rect, 1)

    layout = kb.layout
    n_rows = len(layout)
    row_h  = (rh - 12) // n_rows

    # Mode badge
    badge_col = CYAN if ctrl_on else YELLOW
    badge_txt = f"[CTL+{MODE_NAMES[kb.mode]}]" if ctrl_on else f"[{MODE_NAMES[kb.mode]}]"
    badge = font.render(badge_txt, False, badge_col)
    surf.blit(badge, (rx + rw - badge.get_width() - 2, ry + 1))

    for ri, row in enumerate(layout):
        n_cols = len(row)
        col_w  = rw // n_cols

        for ci, key in enumerate(row):
            selected = (ri == kb.row and ci == kb.col)

            kx = rx + ci * col_w + 1
            ky = ry + 12 + ri * row_h + 1
            kw = col_w - 2
            kh = row_h - 2

            if selected:
                pygame.draw.rect(surf, BLUE, (kx, ky, kw, kh))
                pygame.draw.rect(surf, WHITE, (kx, ky, kw, kh), 1)
                fg = WHITE
            elif key == 'CTL' and ctrl_on:
                pygame.draw.rect(surf, RED, (kx, ky, kw, kh))
                fg = WHITE
            else:
                pygame.draw.rect(surf, DGRAY, (kx, ky, kw, kh))
                fg = LGRAY

            label_surf = font.render(key, False, fg)
            lw, lh = label_surf.get_size()
            surf.blit(label_surf, (kx + kw // 2 - lw // 2, ky + kh // 2 - lh // 2))


def draw_hint(surf: pygame.Surface, font, y: int):
    """Bottom hint bar."""
    hints = "A=key  B=bksp  Start=↵  Sel=mode  L/R=scroll  Sel+Start=quit"
    s = font.render(hints, False, GRAY)
    surf.blit(s, (2, y))


# ─── Key press logic ──────────────────────────────────────────────────────────
def press_key(term: Terminal, key: str, ctrl_on: bool) -> bool:
    """
    Send key to terminal.
    Returns True if ctrl_on should be cleared after this keypress.
    """
    if key in SPECIAL:
        ch = SPECIAL[key]
        if ch is not None:
            if ctrl_on:
                # Ctrl+letter
                if len(ch) == 1 and ch.isalpha():
                    term.send(chr(ord(ch.lower()) - ord('a') + 1))
                    return True
            term.send(ch)
        return False

    if len(key) == 1:
        if ctrl_on:
            if key.isalpha():
                term.send(chr(ord(key.lower()) - ord('a') + 1))
                return True
            else:
                term.send(key)
                return True
        term.send(key)
    return False


# ─── Main ─────────────────────────────────────────────────────────────────────
def main():
    cfg_path = os.path.join(os.path.dirname(__file__), "config.json")
    cfg      = load_config(cfg_path)

    # SDL framebuffer for RetroPie (no X11 needed)
    if cfg.get("fullscreen") and "DISPLAY" not in os.environ:
        os.environ.setdefault("SDL_VIDEODRIVER", "fbcon")
        os.environ.setdefault("SDL_FBDEV",       "/dev/fb0")
        os.environ.setdefault("SDL_MOUSEDRV",    "TSLIB")

    pygame.init()
    pygame.joystick.init()
    pygame.mouse.set_visible(False)

    joy = None
    if pygame.joystick.get_count() > 0:
        joy = pygame.joystick.Joystick(0)
        joy.init()

    flags  = pygame.FULLSCREEN if cfg.get("fullscreen") else 0
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), flags)
    pygame.display.set_caption("GPi Terminal")
    clock  = pygame.time.Clock()

    # Fonts — monospace, small enough for 320px
    def load_font(size):
        for name in ("DejaVuSansMono", "UbuntuMono", "FreeMono", "monospace", "courier"):
            try:
                f = pygame.font.SysFont(name, size)
                if f:
                    return f
            except Exception:
                pass
        return pygame.font.Font(None, size + 4)

    font_term = load_font(9)   # terminal area
    font_kb   = load_font(7)   # keyboard keys

    term = Terminal(cfg)
    kb   = VirtualKeyboard()

    ctrl_on     = False
    select_held = False
    move_delay  = cfg.get("move_delay_ms", 180) / 1000.0
    last_move   = 0.0

    TERM_RECT = (0, 0,       SCREEN_W, TERM_H)
    KB_RECT   = (0, TERM_H,  SCREEN_W, KB_H - 10)
    HINT_Y    = SCREEN_H - font_term.get_height() - 2

    running = True
    while running:
        now = time.time()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            # ── Physical keyboard (USB / test on desktop) ───────────────────
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.unicode:
                    term.send(event.unicode)
                elif event.key == pygame.K_RETURN:
                    term.send('\n')
                elif event.key == pygame.K_BACKSPACE:
                    term.send('\x7f')

            # ── Joystick button down ─────────────────────────────────────────
            elif event.type == pygame.JOYBUTTONDOWN:
                btn = event.button

                if btn == cfg["button_select"]:
                    select_held = True
                    kb.next_mode()

                elif btn == cfg["button_start"]:
                    if select_held:
                        running = False          # Select + Start = quit
                    else:
                        term.send('\n')

                elif btn == cfg["button_a"]:
                    key = kb.selected_key
                    if key == 'CTL':
                        ctrl_on = not ctrl_on
                    else:
                        cleared = press_key(term, key, ctrl_on)
                        if cleared:
                            ctrl_on = False

                elif btn == cfg["button_b"]:
                    term.send('\x7f')            # Backspace

                elif btn == cfg["button_l"]:
                    term.scroll_up()

                elif btn == cfg["button_r"]:
                    term.scroll_down()

                # X = Tab shortcut
                elif btn == cfg["button_x"]:
                    term.send('\t')

                # Y = Esc shortcut
                elif btn == cfg["button_y"]:
                    term.send('\x1b')

            # ── Joystick button up ───────────────────────────────────────────
            elif event.type == pygame.JOYBUTTONUP:
                if event.button == cfg["button_select"]:
                    select_held = False

            # ── Hat (D-pad) motion ───────────────────────────────────────────
            elif event.type == pygame.JOYHATMOTION:
                hx, hy = event.value
                if now - last_move > move_delay:
                    if hx != 0:
                        kb.move(0, hx)
                        last_move = now
                    elif hy != 0:
                        kb.move(-hy, 0)   # hat up (+1) = row up (−1)
                        last_move = now

        # ── Axis-based D-pad fallback (if no hat reported) ───────────────────
        if joy and joy.get_numhats() == 0 and now - last_move > move_delay:
            dead = cfg.get("axis_dead", 0.5)
            ax   = joy.get_axis(cfg["axis_x"])
            ay   = joy.get_axis(cfg["axis_y"])
            if ax > dead:
                kb.move(0, 1);  last_move = now
            elif ax < -dead:
                kb.move(0, -1); last_move = now
            elif ay > dead:
                kb.move(1, 0);  last_move = now
            elif ay < -dead:
                kb.move(-1, 0); last_move = now

        # ── Restart terminal if process died ─────────────────────────────────
        if not term.alive():
            term._ingest("\n[processo encerrado — reiniciando...]\n")
            time.sleep(1)
            term.close()
            term = Terminal(cfg)

        # ── Draw ──────────────────────────────────────────────────────────────
        screen.fill(BLACK)
        draw_terminal(screen, term, font_term, TERM_RECT)
        draw_keyboard(screen, kb, font_kb, KB_RECT, ctrl_on)
        draw_hint(screen, font_kb, HINT_Y)

        pygame.display.flip()
        clock.tick(FPS)

    term.close()
    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
