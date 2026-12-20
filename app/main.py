# 推箱子 —— Python tkinter 界面壳 + Rust 核心（子进程 JSON 通信）
# 运行： python app/main.py
import json
import os
import sys
import time
import tkinter as tk
from tkinter import messagebox

from board import BoardView, TEAL
from core_client import CoreClient, CoreError
from dialogs import LevelSelectDialog, WinDialog, fmt_time, HELP_TEXT, ABOUT_TEXT
from levels import LevelStore
from solver_runner import SolverTask

# 键盘：方向键 + WASD（一次按键走一格）
KEY_DIR = {
    'Up': 'U', 'Down': 'D', 'Left': 'L', 'Right': 'R',
    'w': 'U', 's': 'D', 'a': 'L', 'd': 'R',
    'W': 'U', 'S': 'D', 'A': 'L', 'D': 'R',
}
KEY_REPEAT_GAP = 0.06          # 秒：同一按键间隔小于这个值视为长按连发，忽略
SPEEDS = [1.5, 3.0, 6.0, 12.0]  # 自动演示速度（步/秒）
SPEED_NAMES = ['慢', '正常', '快', '极快']


def compute_paths():
    """返回 (核心 exe 路径, 关卡目录, 存档路径)"""
    frozen = getattr(sys, 'frozen', False)
    if frozen:
        res = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
        appdir = os.path.dirname(sys.executable)
    else:
        res = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        appdir = res
    core_exe = os.path.join(res, 'sokoban_core.exe')
    levels_dir = os.path.join(res, 'levels')
    save_path = os.path.join(appdir, 'sokoban_save.json')
    return core_exe, levels_dir, save_path


class SokobanApp:
    def __init__(self, root, paths=None):
        self.root = root
        self.core_exe, levels_dir, self.save_path = paths or compute_paths()
        self.store = LevelStore(levels_dir)
        self.core = CoreClient(self.core_exe)

        # ---- 运行状态 ----
        self.cur_id = None
        self.state = None
        self.hint_dir = None            # 单步提示的方向
        self.hero_dir = 'D'             # 主角朝向：D 正面 / U 背面 / L R 侧面
        self.solution = None            # 当前局面求出的走子串（U/D/L/R）
        self.solving = None             # SolverTask 或 None
        self.pending_action = None      # 'hint' / 'demo'
        self.demo = None                # 自动演示状态 dict 或 None
        self.records = {}               # {关卡id: {'moves': int, 'time_ms': int}}
        self.completed = set()
        self.saved_current = None

        # ---- 计时 ----
        self.elapsed_base = 0.0         # 秒
        self.t_start = None
        self.timer_started = False
        self.paused = set()             # 暂停原因集合：'focus' / 'menu' / 'demo'

        self.last_key = None
        self.last_key_t = 0.0
        self._tick_id = None
        self._demo_after = None

        self._build_ui()
        self._bind_events()

    # ================= 界面 =================
    def _build_ui(self):
        root = self.root
        root.title('推箱子')
        root.geometry('760x660')

        # 菜单栏
        menubar = tk.Menu(root)
        self.menu_game = tk.Menu(menubar, tearoff=0)
        self.menu_game.add_command(label='重开本关', command=self.on_restart_click)
        self.menu_game.add_command(label='选关', command=self.open_level_select)
        self.menu_game.add_separator()
        self.menu_game.add_command(label='单步提示', command=self.do_hint)
        self.menu_game.add_command(label='自动演示', command=self.start_demo)
        self.menu_game.add_separator()
        self.menu_game.add_command(label='退出', command=self.on_close)
        menubar.add_cascade(label='游戏(G)', menu=self.menu_game)
        self.menu_help = tk.Menu(menubar, tearoff=0)
        self.menu_help.add_command(label='操作说明', command=self.show_help)
        self.menu_help.add_command(label='关于', command=self.show_about)
        menubar.add_cascade(label='帮助(H)', menu=self.menu_help)
        for m in (self.menu_game, self.menu_help):
            m.configure(postcommand=self._on_menu_post)
        root.config(menu=menubar)

        # 工具栏
        tb = tk.Frame(root)
        tb.pack(side='top', fill='x', padx=6, pady=4)
        self.btn_restart = tk.Button(tb, text='重来', width=8, command=self.on_restart_click)
        self.btn_undo = tk.Button(tb, text='撤销', width=8, command=self.do_undo)
        self.btn_redo = tk.Button(tb, text='重做', width=8, command=self.do_redo)
        self.btn_hint = tk.Button(tb, text='提示', width=8, command=self.do_hint)
        self.btn_select = tk.Button(tb, text='选关', width=8, command=self.open_level_select)
        for b in (self.btn_restart, self.btn_undo, self.btn_redo, self.btn_hint, self.btn_select):
            b.pack(side='left', padx=3)
        self.toolbar = tb

        # 状态栏
        self.status = tk.Frame(root)
        self.status.pack(side='bottom', fill='x', padx=8, pady=(0, 4))
        self.var_level = tk.StringVar()
        self.var_moves = tk.StringVar()
        self.var_time = tk.StringVar()
        self.var_best = tk.StringVar()
        self.var_msg = tk.StringVar()
        for v, w in ((self.var_level, 14), (self.var_moves, 10), (self.var_time, 10), (self.var_best, 22)):
            tk.Label(self.status, textvariable=v, width=w, anchor='w').pack(side='left')
        tk.Label(self.status, textvariable=self.var_msg, anchor='e', fg='#a04000').pack(side='right')

        # 自动演示控制条（平时不显示）
        self.demo_bar = tk.Frame(root)
        tk.Label(self.demo_bar, text='自动演示中').pack(side='left', padx=(0, 8))
        self.btn_demo_pause = tk.Button(self.demo_bar, text='暂停', width=8, command=self.toggle_demo_pause)
        self.btn_demo_pause.pack(side='left', padx=3)
        self.btn_demo_speed = tk.Button(self.demo_bar, text='速度：' + SPEED_NAMES[1], width=12, command=self.cycle_demo_speed)
        self.btn_demo_speed.pack(side='left', padx=3)
        self.btn_demo_stop = tk.Button(self.demo_bar, text='停止', width=8, command=lambda: self._end_demo(rollback=True))
        self.btn_demo_stop.pack(side='left', padx=3)

        # 棋盘画布
        self.canvas = tk.Canvas(root, bg=TEAL, highlightthickness=0, width=700, height=520)
        self.canvas.pack(side='top', fill='both', expand=True, padx=4, pady=2)
        self.board = BoardView(self.canvas)

    def _bind_events(self):
        root = self.root
        root.bind('<KeyPress>', self.on_key)
        root.bind('<Button-1>', lambda e: self._clear_menu_pause())
        root.bind('<FocusOut>', self.on_focus_out)
        root.bind('<FocusIn>', self.on_focus_in)
        self.canvas.bind('<Configure>', lambda e: self.board.redraw())
        root.protocol('WM_DELETE_WINDOW', self.on_close)

    # ================= 计时 =================
    def elapsed(self):
        t = self.elapsed_base
        if self.t_start is not None:
            t += time.perf_counter() - self.t_start
        return t

    def _sync_timer(self):
        should = self.timer_started and not self.paused
        if should and self.t_start is None:
            self.t_start = time.perf_counter()
        elif not should and self.t_start is not None:
            self.elapsed_base += time.perf_counter() - self.t_start
            self.t_start = None

    # ================= 菜单暂停 =================
    # 注意：Tk 在 Windows 上弹出的菜单关闭时不会给 <Unmap>/<Map> 事件（实测），
    # 所以「菜单暂停」只能在 postcommand 里挂上，然后在用户的下一次交互（按键/点按钮/菜单命令/窗口回焦）时清掉。
    def _on_menu_post(self):
        self.paused.add('menu')
        self._sync_timer()

    def _clear_menu_pause(self):
        if 'menu' in self.paused:
            self.paused.discard('menu')
            self._sync_timer()

    def on_focus_out(self, event=None):
        if event is not None and event.widget is not self.root:
            return
        self.paused.add('focus')
        self._sync_timer()

    def on_focus_in(self, event=None):
        if event is not None and event.widget is not self.root:
            return
        self.paused.discard('menu')
        if 'focus' in self.paused:
            self.paused.discard('focus')
            self._sync_timer()

    # ================= 关卡加载 =================
    def load_level(self, lid, grid=None, moves=0, pushes=0, elapsed_ms=0, timer_started=False):
        lv = self.store.get(lid)
        if lv is None:
            return
        if self.demo is not None:
            self._end_demo(rollback=False)
        self.cancel_solve()
        g = grid if grid is not None else lv['grid']
        try:
            st = self.core.new(g, moves, pushes)
        except CoreError as e:
            messagebox.showerror('错误', '读取关卡失败：%s' % e, parent=self.root)
            return
        self.cur_id = lid
        self.state = st
        self.elapsed_base = elapsed_ms / 1000.0
        self.t_start = None
        self.timer_started = bool(timer_started)
        self.paused.discard('focus')
        self.paused.discard('menu')
        self.paused.discard('demo')
        self.hint_dir = None
        self.hero_dir = 'D'
        self.solution = None
        self._sync_timer()
        self._set_initial_geometry(st['grid'])
        self.board.set_state(st['grid'], tuple(st['hero']), None, 'D')
        self._refresh_all()
        self.save_now()

    def _set_initial_geometry(self, grid):
        """窗口初始大小随关卡缩放（之后可自由拉伸）"""
        cols = max(len(r) for r in grid)
        rows = len(grid)
        cell = max(24, min(48, 640 // cols, 520 // rows))
        cw, ch = cols * cell, rows * cell
        self.canvas.config(width=cw, height=ch)
        self.root.update_idletasks()
        chrome_h = self.root.winfo_height() - self.canvas.winfo_height()
        chrome_w = self.root.winfo_width() - self.canvas.winfo_width()
        if chrome_h < 60:
            chrome_h = 120
        if chrome_w < 10:
            chrome_w = 16
        self.root.geometry('%dx%d' % (cw + chrome_w + 16, ch + chrome_h + 12))

    # ================= 状态刷新 =================
    def _apply_state(self, st):
        self.state = st
        self.board.set_state(st['grid'], tuple(st['hero']), self.hint_dir, self.hero_dir)
        self._refresh_all()

    def _refresh_all(self):
        st = self.state
        if st is None or self.cur_id is None:
            return
        self.root.title('推箱子 - 第%d关' % self.cur_id)
        self.var_level.set('关卡：第 %d 关' % self.cur_id)
        self.var_moves.set('步数：%d' % st['moves'])
        self.var_time.set('用时：%s' % fmt_time(self.elapsed() * 1000))
        rec = self.records.get(self.cur_id)
        self.var_best.set('最佳：' + ('%d 步 / %s' % (rec['moves'], fmt_time(rec['time_ms'])) if rec else '无'))
        dis = ('disabled', 'normal')
        self.btn_undo.config(state=dis[1 if st.get('can_undo') else 0])
        self.btn_redo.config(state=dis[1 if st.get('can_redo') else 0])

    # ================= 走子 =================
    def on_key(self, event):
        self._clear_menu_pause()
        ks = event.keysym
        if self.demo is not None:
            # 演示中任意方向键 / WASD / Esc 打断（并回滚）
            if ks in KEY_DIR or ks == 'Escape':
                self._end_demo(rollback=True)
            return
        d = KEY_DIR.get(ks)
        if not d:
            return
        now = time.perf_counter()
        if ks == self.last_key and (now - self.last_key_t) < KEY_REPEAT_GAP:
            return            # 长按连发：忽略
        self.last_key, self.last_key_t = ks, now
        self.do_move(d)

    def do_move(self, d):
        if self.demo is not None or self.state is None:
            return
        try:
            st = self.core.move(d)
        except CoreError as e:
            messagebox.showerror('错误', str(e), parent=self.root)
            return
        if not st.get('moved'):
            return
        if not self.timer_started:
            self.timer_started = True
            self._sync_timer()
        self.hint_dir = None
        # 侧视图（举手）只在推箱子时出现；平时走动/向下都是正面
        pushed = st.get('pushes', 0) > self.state['pushes']
        self.hero_dir = d if pushed else 'D'
        self.solution = None
        self._apply_state(st)
        if st.get('won'):
            self._on_win()
        self.save_now()

    def do_undo(self):
        self._clear_menu_pause()
        if self.demo is not None or self.state is None:
            return
        st = self.core.undo()
        if st.get('moved'):
            self.hint_dir = None
            self.hero_dir = 'D'
            self.solution = None
            self._apply_state(st)
            self.save_now()

    def do_redo(self):
        self._clear_menu_pause()
        if self.demo is not None or self.state is None:
            return
        st = self.core.redo()
        if st.get('moved'):
            self.hint_dir = None
            self.hero_dir = 'D'
            self.solution = None
            self._apply_state(st)
            self.save_now()

    def on_restart_click(self):
        self._clear_menu_pause()
        if self.demo is not None:
            return
        if not messagebox.askyesno('重开本关', '确定要重新开始本关吗？', parent=self.root):
            return
        self.restart_level()

    def restart_level(self):
        if self.state is None:
            return
        self.cancel_solve()
        st = self.core.restart()
        self.elapsed_base = 0.0
        self.t_start = None
        self.timer_started = False
        self.paused.discard('demo')
        self.hint_dir = None
        self.hero_dir = 'D'
        self.solution = None
        self._sync_timer()
        self._apply_state(st)
        self.save_now()

    # ================= 通关 =================
    def _on_win(self):
        self.timer_started = False
        self._sync_timer()
        ms = int(self.elapsed() * 1000)
        moves = self.state['moves']
        rec = self.records.get(self.cur_id)
        is_record = (rec is None) or (moves < rec['moves']) or (moves == rec['moves'] and ms < rec['time_ms'])
        if is_record:
            self.records[self.cur_id] = {'moves': moves, 'time_ms': ms}
        self.completed.add(self.cur_id)
        self._refresh_all()
        self.save_now()
        nid = self.store.next_id(self.cur_id)
        WinDialog(self.root, self.cur_id, moves, ms, is_record, nid is not None,
                  on_next=(lambda: self.load_level(nid)) if nid is not None else None,
                  on_replay=lambda: self.load_level(self.cur_id),
                  on_select=self.open_level_select)

    # ================= 求解 / 提示 / 演示 =================
    def _start_solve(self):
        if self.state is None:
            return
        self.solution = None
        self.solving = SolverTask(self.core_exe, self.state['grid'])
        self.var_msg.set('求解中…（再按「提示」可取消）')

    def cancel_solve(self):
        if self.solving is not None:
            self.solving.cancel()
            self.solving = None
            self.pending_action = None
            self.var_msg.set('')
            return True
        return False

    def _poll_solver(self):
        t = self.solving
        if t is None or not t.done:
            return
        self.solving = None
        self.var_msg.set('')
        if t.cancelled:
            return
        res = t.result
        if not res or not res.get('ok'):
            self.pending_action = None
            messagebox.showerror('提示', '求解出错：%s' % (t.error or (res or {}).get('err', '未知')), parent=self.root)
            return
        if not res.get('solvable'):
            self.pending_action = None
            messagebox.showinfo('提示', '本局已无解', parent=self.root)
            return
        self.solution = res.get('moves', '')
        act = self.pending_action
        self.pending_action = None
        if act == 'hint':
            self._show_hint_single()
        elif act == 'demo':
            self._begin_demo()

    def do_hint(self):
        """工具栏/菜单的「提示」：求解中再按 = 取消；有解 → 高亮主角 + 箭头"""
        self._clear_menu_pause()
        if self.demo is not None:
            return
        if self.solving is not None:
            self.cancel_solve()
            self.var_msg.set('已取消求解')
            return
        if self.solution is not None:
            self._show_hint_single()
            return
        self.pending_action = 'hint'
        self._start_solve()

    def _show_hint_single(self):
        if not self.solution:
            return
        self.hint_dir = self.solution[0]
        self.board.set_state(self.state['grid'], tuple(self.state['hero']), self.hint_dir)

    def start_demo(self):
        self._clear_menu_pause()
        if self.demo is not None:
            return
        if self.solving is not None:
            self.cancel_solve()
        if self.solution is not None:
            self._begin_demo()
        else:
            self.pending_action = 'demo'
            self._start_solve()

    def _begin_demo(self):
        if not self.solution:
            return
        self.demo = {'moves': self.solution, 'idx': 0, 'paused': False, 'speed_idx': 1, 'executed': 0}
        self.paused.add('demo')
        self._sync_timer()
        self.hint_dir = None
        self.board.set_state(self.state['grid'], tuple(self.state['hero']), None)
        self.btn_demo_pause.config(text='暂停')
        self.btn_demo_speed.config(text='速度：' + SPEED_NAMES[1])
        self.demo_bar.pack(side='bottom', fill='x', padx=8, pady=2, before=self.status)
        self.var_msg.set('自动演示中…按方向键或 Esc 可打断')
        self._demo_tick()

    def _demo_tick(self):
        d = self.demo
        if d is None or d['paused']:
            return
        if d['idx'] >= len(d['moves']):
            self._end_demo(rollback=True)      # 演示结束 → 自动回滚
            return
        m = d['moves'][d['idx']]
        d['idx'] += 1
        prev_pushes = self.state['pushes']
        try:
            st = self.core.move(m)
        except CoreError:
            self._end_demo(rollback=True)
            return
        if st.get('moved'):
            d['executed'] += 1
        self.state = st
        self.hero_dir = m if st.get('pushes', 0) > prev_pushes else 'D'
        self.board.set_state(st['grid'], tuple(st['hero']), None, self.hero_dir)
        self._refresh_all()
        ival = max(30, int(1000 / SPEEDS[d['speed_idx']]))
        self._demo_after = self.root.after(ival, self._demo_tick)

    def toggle_demo_pause(self):
        d = self.demo
        if d is None:
            return
        d['paused'] = not d['paused']
        self.btn_demo_pause.config(text='继续' if d['paused'] else '暂停')
        if not d['paused']:
            self._demo_tick()

    def cycle_demo_speed(self):
        d = self.demo
        if d is None:
            return
        d['speed_idx'] = (d['speed_idx'] + 1) % len(SPEEDS)
        self.btn_demo_speed.config(text='速度：' + SPEED_NAMES[d['speed_idx']])

    def _end_demo(self, rollback=True):
        d = self.demo
        if d is None:
            return
        self.demo = None
        if self._demo_after is not None:
            try:
                self.root.after_cancel(self._demo_after)
            except Exception:
                pass
            self._demo_after = None
        self.demo_bar.pack_forget()
        n = d['executed']
        if rollback and n > 0:
            st = None
            try:
                for _ in range(n):
                    st = self.core.undo()
            except CoreError:
                st = None
            if st is not None:
                self.state = st
        self.hero_dir = 'D'
        self.board.set_state(self.state['grid'], tuple(self.state['hero']), None, 'D')
        self.paused.discard('demo')
        self._sync_timer()
        self.var_msg.set('')
        self._refresh_all()

    # ================= 选关 / 帮助 =================
    def open_level_select(self):
        self._clear_menu_pause()
        self.cancel_solve()
        LevelSelectDialog(self.root, self.store, self.completed, self.cur_id, on_pick=self._on_level_picked)

    def _on_level_picked(self, lid):
        self.load_level(lid)

    def show_help(self):
        self._clear_menu_pause()
        messagebox.showinfo('操作说明', HELP_TEXT, parent=self.root)

    def show_about(self):
        self._clear_menu_pause()
        messagebox.showinfo('关于', ABOUT_TEXT, parent=self.root)

    # ================= 存档 =================
    def load_save(self):
        self.records = {}
        self.completed = set()
        self.saved_current = None
        if not os.path.exists(self.save_path):
            return
        try:
            with open(self.save_path, encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            return
        for k, v in (data.get('records') or {}).items():
            try:
                self.records[int(k)] = {'moves': int(v['moves']), 'time_ms': int(v['time_ms'])}
            except Exception:
                pass
        try:
            self.completed = set(int(x) for x in data.get('completed', []))
        except Exception:
            self.completed = set()
        self.saved_current = data.get('current')

    def save_now(self):
        data = {
            'version': 1,
            'records': {str(k): v for k, v in self.records.items()},
            'completed': sorted(self.completed),
            'current': None,
        }
        if self.state is not None and self.cur_id is not None:
            data['current'] = {
                'id': self.cur_id,
                'grid': self.state['grid'],
                'moves': self.state['moves'],
                'pushes': self.state['pushes'],
                'elapsed_ms': int(self.elapsed() * 1000),
                'timer_started': bool(self.timer_started),
            }
        try:
            tmp = self.save_path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False)
            os.replace(tmp, self.save_path)
        except Exception:
            pass

    # ================= 主循环辅助 =================
    def _tick(self):
        try:
            if not self.root.winfo_exists():
                return
        except Exception:
            return
        if self.state is not None:
            self.var_time.set('用时：%s' % fmt_time(self.elapsed() * 1000))
        self.board.tick()            # 海面 / 洞微光 / 红箱微光 的逐帧动画
        self._poll_solver()
        self._tick_id = self.root.after(80, self._tick)

    def start(self):
        self.load_save()
        cur = self.saved_current
        if cur and self.store.get(cur.get('id')) and cur.get('grid'):
            self.load_level(cur['id'], grid=cur['grid'], moves=cur.get('moves', 0), pushes=cur.get('pushes', 0),
                            elapsed_ms=cur.get('elapsed_ms', 0), timer_started=cur.get('timer_started', False))
        else:
            self.load_level(self.store.first_id or 1)
        self._tick_id = self.root.after(80, self._tick)

    def on_close(self):
        self.cancel_solve()
        if self.demo is not None:
            self._end_demo(rollback=False)
        for aid in (self._tick_id, self._demo_after):
            if aid is not None:
                try:
                    self.root.after_cancel(aid)
                except Exception:
                    pass
        self._tick_id = None
        self._demo_after = None
        self.save_now()
        try:
            self.core.close()
        except Exception:
            pass
        self.root.destroy()


def main():
    root = tk.Tk()
    app = SokobanApp(root)
    app.start()
    root.mainloop()


if __name__ == '__main__':
    main()