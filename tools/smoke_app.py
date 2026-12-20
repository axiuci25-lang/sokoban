# 界面冒烟测试：不手动点击，直接用代码驱动 App 走一遍关键流程（临时存档，不动正式存档）
# 用法: python tools/smoke_app.py
import os
import sys
import tempfile
import time
import tkinter as tk
from tkinter import messagebox

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'app'))

import main as appmain          # noqa: E402
import dialogs                  # noqa: E402

EXE = os.path.join(ROOT, 'core', 'target', 'release', 'sokoban_core.exe')
LEVELS = os.path.join(ROOT, 'levels')
SAVE = os.path.join(tempfile.gettempdir(), 'sokoban_smoke_save.json')
if os.path.exists(SAVE):
    os.remove(SAVE)


def pump(root, seconds=0.2):
    t0 = time.time()
    while time.time() - t0 < seconds:
        root.update()
        time.sleep(0.01)


def main():
    # 屏蔽弹窗（记录调用）
    calls = []
    messagebox.askyesno = lambda *a, **k: (calls.append(('askyesno', a)), True)[1]
    messagebox.showinfo = lambda *a, **k: calls.append(('showinfo', a))
    messagebox.showerror = lambda *a, **k: calls.append(('showerror', a))

    root = tk.Tk()
    app = appmain.SokobanApp(root, paths=(EXE, LEVELS, SAVE))
    app.start()
    pump(root, 0.3)
    print('启动关卡:', app.cur_id, '标题:', root.title())
    assert app.cur_id == 1
    assert app.state['moves'] == 0

    # 模拟方向键：U（第 1 关 从 (4,4) 向上可走一步）
    ev = type('E', (), {})()
    ev.keysym = 'Up'
    app.on_key(ev)
    pump(root, 0.05)
    print('走一步后: moves', app.state['moves'], 'hero', app.state['hero'], 'timer_started', app.timer_started)
    assert app.state['moves'] == 1
    assert app.timer_started

    # 撤销 / 重做
    app.do_undo()
    pump(root, 0.05)
    assert app.state['moves'] == 0, app.state['moves']
    app.do_redo()
    pump(root, 0.05)
    assert app.state['moves'] == 1

    # 菜单暂停：打开菜单（postcommand）→ 计时暂停；下一次按键（哪怕不是方向键）→ 恢复
    app._on_menu_post()
    assert 'menu' in app.paused
    pump(root, 0.1)
    t1 = app.elapsed()
    pump(root, 0.25)
    t2 = app.elapsed()
    assert abs(t2 - t1) < 0.02, (t1, t2)       # 暂停期间计时不走
    ev2 = type('E', (), {})()
    ev2.keysym = 'Escape'
    app.on_key(ev2)
    assert 'menu' not in app.paused
    pump(root, 0.2)
    t3 = app.elapsed()
    assert t3 - t2 > 0.1, (t2, t3)             # 按键后计时恢复
    print('菜单暂停/恢复 OK: 暂停时 %.2f->%.2f, 恢复后 %.2f' % (t1, t2, t3))

    # 单步提示（异步求解）：等到 solution 出来
    app.do_hint()
    t0 = time.time()
    while app.solution is None and time.time() - t0 < 20:
        root.update()
        time.sleep(0.02)
    print('提示求解结果: solution len', None if app.solution is None else len(app.solution), 'hint_dir', app.hint_dir)
    assert app.solution is not None and app.hint_dir in 'UDLR'

    # 按提示走一步 → hint 清空
    app.do_move(app.hint_dir)
    pump(root, 0.05)
    print('按提示走后: moves', app.state['moves'], 'hint', app.hint_dir)

    # 自动演示：开始 → 等它（先等求解、再等演示）跑完自动回滚
    moves_before = app.state['moves']
    grid_before = list(app.state['grid'])
    app.start_demo()
    t0 = time.time()
    while app.demo is None and time.time() - t0 < 20:      # 先等后台求解出解、演示启动
        root.update()
        time.sleep(0.01)
    assert app.demo is not None, '演示没启动'
    while app.demo is not None and time.time() - t0 < 60:  # 再等演示跑完
        root.update()
        time.sleep(0.005)
    pump(root, 0.2)
    print('演示结束: demo=', app.demo, 'moves', app.state['moves'], '回滚一致', app.state['grid'] == grid_before)
    assert app.demo is None
    assert app.state['grid'] == grid_before
    assert app.state['moves'] == moves_before

    # 选关对话框（构造后立即销毁）
    dlg = dialogs.LevelSelectDialog(root, app.store, app.completed, app.cur_id, on_pick=lambda x: None)
    pump(root, 0.05)
    assert dlg.lb.size() == 300, dlg.lb.size()
    dlg.destroy()
    pump(root, 0.05)

    # 通关流程：直接加载第 1 关并用求解器走完
    app.load_level(2)       # 换一关
    pump(root, 0.05)
    assert app.cur_id == 2 and app.state['moves'] == 0
    app.pending_action = 'hint'
    app._start_solve()
    t0 = time.time()
    while app.solution is None and time.time() - t0 < 20:
        root.update(); time.sleep(0.02)
    sol = app.solution
    print('第 2 关解长度:', len(sol))
    for ch in sol:
        app.do_move(ch)
        root.update()
    print('通关后: won', app.state['won'], 'completed', sorted(app.completed), 'record', app.records.get(2))
    assert app.state['won'] and 2 in app.completed
    pump(root, 0.2)

    # 存档重开：新建 app 读同一存档 → 应恢复到断点（第 2 关已完成状态）
    app.on_close()
    pump(root, 0.05)
    root2 = tk.Tk()
    app2 = appmain.SokobanApp(root2, paths=(EXE, LEVELS, SAVE))
    app2.start()
    pump(root2, 0.3)
    print('重启后: 关卡', app2.cur_id, 'moves', app2.state['moves'], 'completed', sorted(app2.completed))
    assert app2.cur_id == 2 and 2 in app2.completed
    app2.on_close()
    print('SMOKE OK; 弹窗调用:', calls)


if __name__ == '__main__':
    main()