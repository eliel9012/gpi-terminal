#!/usr/bin/env python3
"""
map_buttons.py — Interactive GPi Case button mapping tool.
Run on RetroPie: python3 map_buttons.py
Press each button when prompted. Updates config.json automatically.
"""

import pygame
import json
import os
import sys
import time

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

BUTTONS_TO_MAP = [
    ("button_a",      "A  (select / insert key)"),
    ("button_b",      "B  (backspace)"),
    ("button_x",      "X  (Tab shortcut)"),
    ("button_y",      "Y  (Esc shortcut)"),
    ("button_select", "Select  (change keyboard mode)"),
    ("button_start",  "Start  (Enter / quit combo)"),
    ("button_l",      "L shoulder  (scroll up)"),
    ("button_r",      "R shoulder  (scroll down)"),
]


def load_cfg():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH) as f:
            return json.load(f)
    return {}


def save_cfg(cfg):
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=4)
    print(f"\n✓ Saved to {CONFIG_PATH}")


def main():
    pygame.init()
    pygame.joystick.init()

    if pygame.joystick.get_count() == 0:
        print("ERROR: No joystick/gamepad detected.")
        print("Make sure GPi Case controls are recognized: ls /dev/input/js*")
        sys.exit(1)

    joy = pygame.joystick.Joystick(0)
    joy.init()
    print(f"\nJoystick: {joy.get_name()}")
    print(f"  Axes:    {joy.get_numaxes()}")
    print(f"  Buttons: {joy.get_numbuttons()}")
    print(f"  Hats:    {joy.get_numhats()}")
    print("\n─────────────────────────────────────────")

    # Test hat (D-pad)
    print("\nTest D-pad: press UP on the D-pad now...")
    hat_ok = False
    deadline = time.time() + 5
    while time.time() < deadline:
        pygame.event.pump()
        for i in range(joy.get_numhats()):
            hx, hy = joy.get_hat(i)
            if hy > 0:
                print(f"  Hat {i} detected (index {i}). Using hat for D-pad.")
                hat_ok = True
                break
        if hat_ok:
            break
        time.sleep(0.05)

    if not hat_ok:
        print("  No hat detected — will use analog axes for D-pad.")
        print("  Move left stick UP and DOWN to confirm axes...")
        # Could add axis detection here; keeping simple
        time.sleep(1)

    print("\n─────────────────────────────────────────")
    print("Button mapping — press each button when asked.\n")

    cfg = load_cfg()
    # Clear stale button values
    pygame.event.clear()

    for key, label in BUTTONS_TO_MAP:
        print(f"Press [ {label} ] ... ", end="", flush=True)
        detected = None
        deadline = time.time() + 10
        while time.time() < deadline:
            pygame.event.pump()
            for event in pygame.event.get():
                if event.type == pygame.JOYBUTTONDOWN:
                    detected = event.button
                    break
            if detected is not None:
                break
            time.sleep(0.02)

        if detected is not None:
            print(f"button index {detected}")
            cfg[key] = detected
        else:
            print("(timeout — keeping existing value)")

        # Drain events before next prompt
        pygame.event.clear()
        time.sleep(0.3)

    save_cfg(cfg)

    print("\n─────────────────────────────────────────")
    print("All done! Button mapping saved.")
    print("Run gpi_terminal.py to start the terminal.\n")

    pygame.quit()


if __name__ == "__main__":
    main()
