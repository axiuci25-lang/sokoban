# 对话框：选关、通关弹窗
import tkinter as tk


class LevelSelectDialog(tk.Toplevel):
    """选关对话框：列表显示全部关卡（全部允许），带通关标记 ✓"""

    def __init__(self, parent, store, completed, cur_id, on_pick):
        super().__init__(parent)
        self.title('选关')
        self.transient(parent)
        self.resizable(False, False)
        self.on_pick = on_pick
        self.store = store
        self.ids = store.ids()
        self.completed = set(completed)

        top = tk.Frame(self)
        top.pack(fill='x', padx=10, pady=(10, 4))
        tk.Label(top, text='共 %d 关（全部开放）' % len(self.ids)).pack(side='left')

        mid = tk.Frame(self)
        mid.pack(fill='both', expand=True, padx=10)
        sb = tk.Scrollbar(mid, orient='vertical')
        self.lb = tk.Listbox(mid, width=34, height=20, activestyle='dotbox', yscrollcommand=sb.set, exportselection=False)
        sb.config(command=self.lb.yview)
        self.lb.pack(side='left', fill='both', expand=True)
        sb.pack(side='left', fill='y')
        self.idx_to_id = {}
        cur_index = 0
        for i, lid in enumerate(self.ids):
            mark = '  ✓' if lid in self.completed else ''
            self.lb.insert('end', '第 %d 关%s' % (lid, mark))
            self.idx_to_id[i] = lid
            if lid == cur_id:
                cur_index = i
        if self.ids:
            self.lb.selection_set(cur_index)
            self.lb.see(cur_index)

        btns = tk.Frame(self)
        btns.pack(fill='x', padx=10, pady=10)
        tk.Button(btns, text='开始', width=10, command=self._pick).pack(side='right', padx=(6, 0))
        tk.Button(btns, text='取消', width=10, command=self.destroy).pack(side='right')

        self.lb.bind('<Double-Button-1>', lambda e: self._pick())
        self.bind('<Return>', lambda e: self._pick())
        self.bind('<Escape>', lambda e: self.destroy())
        self.protocol('WM_DELETE_WINDOW', self.destroy)
        self.update_idletasks()
        # 居中到父窗口
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        self.geometry('+%d+%d' % (px + max(0, (pw - w) // 2), py + max(0, (ph - h) // 2)))
        self.grab_set()
        self.lb.focus_set()

    def _pick(self):
        sel = self.lb.curselection()
        if not sel:
            return
        lid = self.idx_to_id.get(sel[0])
        self.destroy()
        if lid is not None and self.on_pick:
            self.on_pick(lid)


class WinDialog(tk.Toplevel):
    """通关弹窗：下一关 / 重玩本关 / 回选关"""

    def __init__(self, parent, level_id, moves, elapsed_ms, is_record, has_next, on_next, on_replay, on_select):
        super().__init__(parent)
        self.title('通关')
        self.transient(parent)
        self.resizable(False, False)
        self.on_next, self.on_replay, self.on_select = on_next, on_replay, on_select

        body = tk.Frame(self)
        body.pack(padx=24, pady=16)
        tk.Label(body, text='恭喜！第 %d 关完成' % level_id, font=('TkDefaultFont', 14, 'bold')).pack(pady=(0, 8))
        tk.Label(body, text='步数：%d    用时：%s' % (moves, fmt_time(elapsed_ms))).pack()
        if is_record:
            tk.Label(body, text='★ 新纪录 ★', fg='#d04000').pack(pady=(4, 0))

        btns = tk.Frame(self)
        btns.pack(padx=24, pady=(0, 16))
        b_next = tk.Button(btns, text='下一关', width=10, command=self._next, state=('normal' if has_next else 'disabled'))
        b_next.pack(side='left', padx=4)
        tk.Button(btns, text='重玩本关', width=10, command=self._replay).pack(side='left', padx=4)
        tk.Button(btns, text='回选关', width=10, command=self._select).pack(side='left', padx=4)

        self.protocol('WM_DELETE_WINDOW', self.destroy)
        self.bind('<Escape>', lambda e: self.destroy())
        self.update_idletasks()
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        self.geometry('+%d+%d' % (px + max(0, (pw - w) // 2), py + max(0, (ph - h) // 2)))
        self.grab_set()
        self.focus_set()

    def _next(self):
        if self.on_next:
            self.on_next()
        self.destroy()

    def _replay(self):
        if self.on_replay:
            self.on_replay()
        self.destroy()

    def _select(self):
        if self.on_select:
            self.on_select()
        self.destroy()


def fmt_time(ms):
    ms = max(0, int(ms))
    s = ms // 1000
    return '%02d:%02d' % (s // 60, s % 60)


HELP_TEXT = (
    '【操作】\n'
    '· 方向键 或 W / A / S / D：向上 / 下 / 左 / 右移动一格（推箱子）\n'
    '· 一次按键只走一格，按住不会连走\n\n'
    '【界面】\n'
    '· 工具栏：重来 / 撤销 / 重做 / 提示 / 选关\n'
    '· 游戏(G) 菜单：重开本关、选关、单步提示、自动演示、退出\n'
    '· 帮助(H) 菜单：操作说明、关于\n'
    '· 状态栏：关卡、步数、用时、最佳成绩\n\n'
    '【规则】\n'
    '· 把每个箱子都推到目标点上（白球）即过关；箱子只能推不能拉\n'
    '· 提示：单步高亮 + 箭头指出下一步该走的方向；\n'
    '  自动演示会按求解结果自动走，可暂停、调速、按任意方向键打断，结束后自动回滚\n'
    '· 计时从第一次移动开始；窗口失焦或打开菜单时暂停\n'
    '· 最佳成绩 = 步数优先，步数相同比用时\n'
    '· 会随时自动保存进度（关卡 + 棋盘），下次打开继续玩'
)

ABOUT_TEXT = ('推箱子\n\n'
              '复刻自塞班时代的「推箱子 Editor V1.5」\n'
              'Rust 核心 + Python tkinter 界面\n\n'
              '共 300 关：前 239 关来自视频逐帧还原，后 61 关选自 David W. Skinner 的 Microban 关卡集（按箱数分层均衡抽取）\n'
              'Microban 版权归原作者所有，仅为个人学习自用')