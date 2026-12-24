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
        "implant/implant.py",
    ]
    print("[*] " + " ".join(аргументы))
    subprocess.run(аргументы, check=True)


if __name__ == "__main__":
    собрать()
