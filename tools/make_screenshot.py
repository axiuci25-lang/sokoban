# 生成 README 用的界面截图：docs/screenshot.png
# 用法: "C:\Program Files\Python313\python.exe" tools/make_screenshot.py [关卡id]
import ctypes
import os
import sys
import tempfile
import time
import tkinter as tk
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'app'))

from PIL import ImageGrab  # noqa: E402

import main as appmain  # noqa: E402

EXE = os.path.join(ROOT, 'core', 'target', 'release', 'sokoban_core.exe')
LEVELS = os.path.join(ROOT, 'levels')
SAVE = os.path.join(tempfile.gettempdir(), 'sokoban_shot_save.json')


def main():
    # 本机显示缩放 125%：先让进程 DPI 感知，Tk 坐标 / GetWindowRect / ImageGrab 才是同一套物理像素
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        ctypes.windll.user32.SetProcessDPIAware()

    lid = int(sys.argv[1]) if len(sys.argv) > 1 else 15
    if os.path.exists(SAVE):
        os.remove(SAVE)
    root = tk.Tk()
    app = appmain.SokobanApp(root, paths=(EXE, LEVELS, SAVE))
    app.start()
    app.load_level(lid)
    # 截一张大一点的窗口（不缩放、让人一眼看清棋盘与工具栏/状态栏）
    root.geometry('940x690+44+16')
    root.attributes('-topmost', True)
    for _ in range(20):
        root.update()
        time.sleep(0.05)
    hwnd = int(root.frame(), 16)             # Tk 顶层窗口的 Win32 句柄（含标题栏）
    rect = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    img = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom))
    out = os.path.join(ROOT, 'docs', 'screenshot.png')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out)
    print('saved', out, img.size)
    app.on_close()


if __name__ == '__main__':
    main()