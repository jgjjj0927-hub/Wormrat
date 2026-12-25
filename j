10041 INFO: Analyzing C:\Users\User\worm\implant\implant.py

Syntax error in C:\Users\User\worm\implant\implant.py
  File "C:\Users\User\worm\implant\implant.py", line 2164
     for имя_браузера, шаблон в браузерные_базы.items():
                              ^
 SyntaxError: invalid syntax

Traceback (most recent call last):
  File "C:\Users\User\worm\build.py", line 42, in <module>
    собрать()
  File "C:\Users\User\worm\build.py", line 38, in собрать
    subprocess.run(аргументы, check=True)
  File "C:\Users\User\AppData\Local\Programs\Python\Python311\Lib\subprocess.py", line 571, in run
    raise CalledProcessError(retcode, process.args,
subprocess.CalledProcessError: Command '['C:\\Users\\User\\AppData\\Local\\Programs\\Python\\Python311\\python.exe', '-m', 'PyInstaller', '--onefile', '--noconsole', '--name', 'WormRAT-TG', '--distpath', 'dist', '--workpath', 'build_pyi', '--specpath', 'build_pyi', '--hidden-import', 'pynput.keyboard._win32', '--hidden-import', 'pynput.mouse._win32', '--hidden-import', 'sounddevice', '--hidden-import', 'pygame', '--hidden-import', 'screen_brightness_control', '--hidden-import', 'pycaw', '--hidden-import', 'comtypes', '--hidden-import', 'win32crypt', '--hidden-import', 'Crypto.Cipher.AES', '--hidden-import', 'cv2', '--hidden-import', 'numpy', '--hidden-import', 'PIL', '--hidden-import', 'psutil', '--hidden-import', 'keyboard', 'implant/implant.py']' returned non-zero exit status 1.

C:\Users\User\worm>
