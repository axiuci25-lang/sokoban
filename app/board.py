# 棋盘绘制：用 Canvas 按视频配色重绘贴图（界外青绿 / 灰砖墙 / 深蓝菱形地板 / 目标白球+品红环 / 黄箱 / 红到位箱 / 主角）
import tkinter as tk

TEAL = '#007b8e'          # 界外青绿底色
FLOOR_DARK = '#00007a'
FLOOR_MID = '#0a3cb8'
FLOOR_LIGHT = '#1e5be0'
WALL_MORTAR = '#6b6b6b'
WALL_BRICK = '#e8e8e8'
WALL_EDGE = '#9a9a9a'
YELLOW = '#f2e600'
YELLOW_EDGE = '#1c1c00'
RED = '#e3221a'
RED_EDGE = '#3a0a00'
GREEN_DARK = '#0f4a12'
MAGENTA = '#ff3cff'
HINT = '#ffd000'

# 方向：U 上 / D 下 / L 左 / R 右
DIRS = {'U': (0, -1), 'D': (0, 1), 'L': (-1, 0), 'R': (1, 0)}


class BoardView:
    def __init__(self, canvas):
        self.canvas = canvas
        self.grid = []
        self.hero_xy = None      # (col, row)
        self.hint_dir = None     # 'U'/'D'/'L'/'R' 或 None：单步提示高亮+箭头

    def set_state(self, grid, hero_xy=None, hint_dir=None):
        self.grid = list(grid)
        self.hero_xy = hero_xy
        self.hint_dir = hint_dir
        self.redraw()

    def redraw(self):
        c = self.canvas
        c.delete('all')
        cw = c.winfo_width()
        ch = c.winfo_height()
        if cw < 2 or ch < 2 or not self.grid:
            return
        cols = max(len(r) for r in self.grid)
        rows = len(self.grid)
        cell = max(8, min(cw // cols, ch // rows))
        ox = (cw - cols * cell) // 2
        oy = (ch - rows * cell) // 2
        self.cell = cell
        self.ox = ox
        self.oy = oy
        # 界外底色
        c.create_rectangle(0, 0, cw, ch, fill=TEAL, outline='')
        for r, row in enumerate(self.grid):
            for col in range(cols):
                ch_ = row[col] if col < len(row) else ' '
                x = ox + col * cell
                y = oy + r * cell
                self._draw_cell(x, y, cell, ch_)
        # 单步提示：高亮主角格 + 方向箭头
        if self.hint_dir in DIRS and self.hero_xy:
            hx, hy = self.hero_xy
            x = ox + hx * cell
            y = oy + hy * cell
            self._draw_hint(x, y, cell, self.hint_dir)

    def _draw_cell(self, x, y, s, ch):
        c = self.canvas
        if ch == ' ':
            return
        if ch == '#':
            self._wall(x, y, s)
        elif ch == '_':
            self._floor(x, y, s)
        elif ch == '.':
            self._floor(x, y, s)
            self._goal(x, y, s)
        elif ch == '$':
            self._floor(x, y, s)
            self._box(x, y, s, red=False)
        elif ch == '*':
            self._floor(x, y, s)
            self._box(x, y, s, red=True)
        elif ch == '@':
            self._floor(x, y, s)
            self._hero(x, y, s)
        elif ch == '+':
            self._floor(x, y, s)
            self._goal(x, y, s)
            self._hero(x, y, s)
        else:
            self._floor(x, y, s)

    # ---------- 各类贴图 ----------
    def _wall(self, x, y, s):
        c = self.canvas
        c.create_rectangle(x, y, x + s, y + s, fill=WALL_MORTAR, outline='')
        bh = s / 2.0
        bw = s / 2.0
        for r in range(2):
            yy = y + r * bh
            off = 0 if r == 0 else -bw / 2.0
            px = x + off
            while px < x + s:
                x0 = max(px, x) + 1
                x1 = min(px + bw, x + s) - 1
                if x1 - x0 > 1:
                    c.create_rectangle(x0, yy + 1, x1, yy + bh - 2, fill=WALL_BRICK, outline='')
                    c.create_line(x0, yy + bh - 1, x1, yy + bh - 1, fill=WALL_EDGE)
                px += bw

    def _floor(self, x, y, s):
        c = self.canvas
        c.create_rectangle(x, y, x + s, y + s, fill=FLOOR_DARK, outline='')
        cx, cy = x + s / 2.0, y + s / 2.0
        r = s * 0.46
        c.create_polygon(cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy, fill=FLOOR_MID, outline='')
        r2 = r * 0.50
        c.create_polygon(cx, cy - r2, cx + r2, cy, cx, cy + r2, cx - r2, cy, fill=FLOOR_LIGHT, outline='')

    def _goal(self, x, y, s):
        c = self.canvas
        cx, cy = x + s / 2.0, y + s / 2.0
        r = s * 0.27
        c.create_oval(cx - r, cy - r, cx + r, cy + r, fill='#ffffff', outline='#d8d8f0')
        c.create_arc(cx - r, cy - r, cx + r, cy + r, start=-70, extent=160, style='arc',
                     outline=MAGENTA, width=max(2, int(s * 0.10)))

    def _box(self, x, y, s, red=False):
        c = self.canvas
        base = RED if red else YELLOW
        edge = RED_EDGE if red else YELLOW_EDGE
        w = max(1, int(s * 0.05))
        c.create_rectangle(x + 1, y + 1, x + s - 1, y + s - 1, fill=base, outline=edge, width=w)
        m = s * 0.25
        c.create_rectangle(x + m, y + m, x + s - m, y + s - m, fill=GREEN_DARK, outline=edge, width=w)
        lw = max(2, int(s * 0.11))
        c.create_line(x + m, y + m, x + s - m, y + s - m, fill=base, width=lw)
        c.create_line(x + m, y + s - m, x + s - m, y + m, fill=base, width=lw)

    def _hero(self, x, y, s):
        c = self.canvas
        cx = x + s / 2.0
        # 身体（粉衣）
        bw = s * 0.46
        bh = s * 0.30
        by = y + s * 0.52
        c.create_rectangle(cx - bw / 2, by, cx + bw / 2, by + bh, fill='#ff58c8', outline='#5a2050')
        # 裤脚/鞋
        c.create_rectangle(cx - bw / 2, by + bh, cx + bw / 2, by + bh + s * 0.10, fill='#e23028', outline='')
        c.create_rectangle(cx - bw / 2, by + bh + s * 0.10, cx + bw / 2, by + bh + s * 0.16, fill='#ffffff', outline='')
        # 头
        hr = s * 0.21
        hy = y + s * 0.35
        c.create_oval(cx - hr, hy - hr, cx + hr, hy + hr, fill='#ffffff', outline='#202020')
        # 头发（上半圆）
        c.create_arc(cx - hr, hy - hr, cx + hr, hy + hr, start=10, extent=160, style='chord',
                     fill='#101010', outline='#101010')
        # 眼镜
        c.create_oval(cx - hr * 0.62, hy - hr * 0.05, cx - hr * 0.08, hy + hr * 0.55, outline='#202020')
        c.create_oval(cx + hr * 0.08, hy - hr * 0.05, cx + hr * 0.62, hy + hr * 0.55, outline='#202020')

    def _draw_hint(self, x, y, s, d):
        c = self.canvas
        lw = max(3, int(s * 0.10))
        c.create_rectangle(x + 1, y + 1, x + s - 1, y + s - 1, outline=HINT, width=lw)
        dx, dy = DIRS[d]
        cx, cy = x + s / 2.0, y + s / 2.0
        ex, ey = cx + dx * s * 0.95, cy + dy * s * 0.95
        c.create_line(cx, cy, ex, ey, fill=HINT, width=lw, arrow=tk.LAST,
                      arrowshape=(s * 0.28, s * 0.34, s * 0.14))