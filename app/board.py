# 棋盘绘制：原版像素贴图（墙 / 箱 / 主角 / 洞）+ RPG Maker XP 风格海面（4 帧像素水纹动画）+ 洞 / 红箱微光
# 贴图全部来自 assets_data.py（base64 PNG），用 PIL 缩放后交给 tk 的 PhotoImage；
# 动画由主循环定时调用 tick() 驱动：水纹每 0.22s 换一帧，洞 / 红箱微光各 12 帧循环。
import base64
import io
import math
import time

from PIL import Image, ImageTk

from assets_data import ASSETS

TEAL = '#0a6f7c'          # 界外青绿底色
HINT = '#ffd000'

# 方向：U 上 / D 下 / L 左 / R 右
DIRS = {'U': (0, -1), 'D': (0, 1), 'L': (-1, 0), 'R': (1, 0)}

WATER_N = 4
WATER_T = 0.22            # 海面每帧间隔（秒）
HOLE_T = 1.7              # 洞微光周期（秒）
HOLE_N = 12
BOX_T = 1.3               # 红箱微光周期（秒）
BOX_N = 12

SRC = 90                  # 原始贴图尺寸 90x90


# ---------- 微光叠加帧（RGBA，模拟预览页的 lighter 叠加） ----------
def _make_glow(S, layers):
    """layers: [(cx, cy, r0, r, [(pos, (r,g,b), alpha), ...]), ...] → PIL RGBA Image(S,S)"""
    n = S * S
    acc_r = [0.0] * n
    acc_g = [0.0] * n
    acc_b = [0.0] * n
    acc_a = [0.0] * n
    for (cx, cy, r0, r, stops) in layers:
        if r <= r0 or r <= 0:
            continue
        x0 = max(0, int(math.floor(cx - r)))
        x1 = min(S - 1, int(math.ceil(cx + r)))
        y0 = max(0, int(math.floor(cy - r)))
        y1 = min(S - 1, int(math.ceil(cy + r)))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
                if d >= r:
                    continue
                tt = 0.0 if d <= r0 else (d - r0) / (r - r0)
                rr = gg = bb = aa = 0.0
                for i in range(len(stops) - 1):
                    p0, c0, a0 = stops[i]
                    p1, c1, a1 = stops[i + 1]
                    if tt <= p1 or i == len(stops) - 2:
                        f = 0.0 if p1 == p0 else max(0.0, min(1.0, (tt - p0) / (p1 - p0)))
                        rr = c0[0] + (c1[0] - c0[0]) * f
                        gg = c0[1] + (c1[1] - c0[1]) * f
                        bb = c0[2] + (c1[2] - c0[2]) * f
                        aa = a0 + (a1 - a0) * f
                        break
                if aa <= 0.002:
                    continue
                idx = y * S + x
                acc_r[idx] += rr * aa
                acc_g[idx] += gg * aa
                acc_b[idx] += bb * aa
                acc_a[idx] = acc_a[idx] + aa * (1.0 - acc_a[idx])
    out = bytearray(n * 4)
    for i in range(n):
        a = acc_a[i]
        if a > 0.002:
            out[i * 4] = min(255, int(acc_r[i] / a + 0.5))
            out[i * 4 + 1] = min(255, int(acc_g[i] / a + 0.5))
            out[i * 4 + 2] = min(255, int(acc_b[i] / a + 0.5))
            out[i * 4 + 3] = min(255, int(a * 255 + 0.5))
    return Image.frombytes('RGBA', (S, S), bytes(out))


def _build_hole_overlays():
    S = SRC
    cx, cy = 0.47 * S, 0.50 * S
    frames = []
    for i in range(HOLE_N):
        t = i * HOLE_T / HOLE_N
        breath = 0.5 + 0.5 * math.sin(2 * math.pi * t / HOLE_T)
        flash = 0.5 + 0.5 * math.sin(2 * math.pi * t / (HOLE_T / 2.0))
        dx = math.sin(2 * math.pi * t / (HOLE_T / 2.0)) * S * 0.02
        rad = S * (0.58 + 0.34 * breath)
        a1 = 0.10 + 0.36 * breath
        layers = [
            (cx, cy, S * 0.14, rad,
             [(0.0, (255, 170, 255), a1 * 0.9), (0.55, (255, 90, 230), a1 * 0.45), (1.0, (255, 60, 220), 0.0)]),
            (cx - S * 0.03, cy - S * 0.02, 0.0, S * (0.20 + 0.06 * flash),
             [(0.0, (255, 255, 255), 0.28 * flash), (1.0, (255, 255, 255), 0.0)]),
            (cx + S * 0.13 + dx, cy + S * 0.05, 0.0, S * 0.20,
             [(0.0, (255, 110, 240), 0.10 + 0.22 * flash), (1.0, (255, 110, 240), 0.0)]),
        ]
        frames.append(_make_glow(S, layers))
    return frames


def _build_box_overlays():
    S = SRC
    frames = []
    for i in range(BOX_N):
        t = i * BOX_T / BOX_N
        p = 0.5 + 0.5 * math.sin(2 * math.pi * t / BOX_T)
        layers = [(S / 2.0, S / 2.0, S * 0.18, S * (0.52 + 0.12 * p),
                   [(0.0, (255, 120, 110), 0.10 + 0.20 * p), (1.0, (255, 120, 110), 0.0)])]
        frames.append(_make_glow(S, layers))
    return frames


class BoardView:
    def __init__(self, canvas):
        self.canvas = canvas
        self.grid = []
        self.hero_xy = None      # (col, row)
        self.hint_dir = None     # 'U'/'D'/'L'/'R' 或 None：单步提示高亮+箭头
        self.hero_dir = 'D'      # 主角朝向：D 正面 / U 背面 / L R 侧面
        self.cell = 0
        self.ox = 0
        self.oy = 0
        self.t0 = time.perf_counter()
        self._raw = self._load_raw()
        self._scaled = {}        # cell -> 该尺寸下的一整套 PhotoImage
        self._last_key = None    # 上次画出的 (水纹帧, 洞微光帧, 红箱微光帧)

    # ---------- 资源 ----------
    def _load_raw(self):
        raw = {}
        for k in ('wall', 'box', 'box_ok', 'hero', 'hero_side', 'hero_back', 'orb', 'floor'):
            raw[k] = Image.open(io.BytesIO(base64.b64decode(ASSETS[k]))).convert('RGBA')
        raw['hero_left'] = raw['hero_side'].transpose(Image.FLIP_LEFT_RIGHT)   # 朝左 = 朝右镜像
        raw['water'] = [Image.open(io.BytesIO(base64.b64decode(ASSETS['water%d' % i]))).convert('RGBA')
                        for i in range(WATER_N)]
        raw['hole_ovl'] = _build_hole_overlays()
        raw['box_ovl'] = _build_box_overlays()
        return raw

    def _ensure_scaled(self, cell):
        if cell in self._scaled:
            return
        def rs(im):
            return ImageTk.PhotoImage(im.resize((cell, cell), Image.NEAREST))
        raw = self._raw
        self._scaled[cell] = {
            'wall': rs(raw['wall']),
            'box': rs(raw['box']),
            'box_ok': rs(raw['box_ok']),
            'hero': rs(raw['hero']),
            'hero_side': rs(raw['hero_side']),
            'hero_left': rs(raw['hero_left']),
            'hero_back': rs(raw['hero_back']),
            'orb': rs(raw['orb']),
            'floor': rs(raw['floor']),
            'water': [rs(w) for w in raw['water']],
            'hole_ovl': [rs(f) for f in raw['hole_ovl']],
            'box_ovl': [rs(f) for f in raw['box_ovl']],
        }

    # ---------- 状态 ----------
    def set_state(self, grid, hero_xy=None, hint_dir=None, hero_dir=None):
        self.grid = list(grid)
        self.hero_xy = hero_xy
        self.hint_dir = hint_dir
        if hero_dir is not None:
            self.hero_dir = hero_dir
        self.redraw()

    def tick(self):
        """动画驱动：主循环定时调用；帧号变了才重画。"""
        if not self.grid:
            return
        if self._frame_key() != self._last_key:
            self.redraw()

    def _frame_key(self):
        t = time.perf_counter() - self.t0
        return (int(t / WATER_T) % WATER_N,
                int(t / HOLE_T * HOLE_N) % HOLE_N,
                int(t / BOX_T * BOX_N) % BOX_N)

    # ---------- 绘制 ----------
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
        self._ensure_scaled(cell)
        sc = self._scaled[cell]
        wk, hk, bk = self._frame_key()
        self._last_key = (wk, hk, bk)

        # 墙外（界外）= XP 风海面：整张画布铺满水纹（按格子步长平铺）
        water = sc['water'][wk]
        for ty in range(0, ch, cell):
            for tx in range(0, cw, cell):
                c.create_image(tx, ty, image=water, anchor='nw')
        # 主角朝向 → 贴图
        if self.hero_dir == 'U':
            hero_img = sc['hero_back']
        elif self.hero_dir == 'R':
            hero_img = sc['hero_side']
        elif self.hero_dir == 'L':
            hero_img = sc['hero_left']
        else:
            hero_img = sc['hero']
        floor_img = sc['floor']
        for r, row in enumerate(self.grid):
            for col in range(cols):
                ch_ = row[col] if col < len(row) else ' '
                if ch_ == ' ':
                    continue
                x = ox + col * cell
                y = oy + r * cell
                if ch_ == '#':
                    c.create_image(x, y, image=sc['wall'], anchor='nw')
                    continue
                # 地板（视频原版样式）
                c.create_image(x, y, image=floor_img, anchor='nw')
                is_hole = ch_ in '.*+'
                if is_hole:
                    c.create_image(x, y, image=sc['orb'], anchor='nw')
                if ch_ == '$':
                    c.create_image(x, y, image=sc['box'], anchor='nw')
                elif ch_ == '*':
                    c.create_image(x, y, image=sc['box_ok'], anchor='nw')
                    c.create_image(x, y, image=sc['box_ovl'][bk], anchor='nw')
                elif ch_ == '@' or ch_ == '+':
                    c.create_image(x, y, image=hero_img, anchor='nw')
                if is_hole:
                    c.create_image(x, y, image=sc['hole_ovl'][hk], anchor='nw')

        # 单步提示：高亮主角格 + 方向箭头
        if self.hint_dir in DIRS and self.hero_xy:
            hx, hy = self.hero_xy
            x = ox + hx * cell
            y = oy + hy * cell
            self._draw_hint(x, y, cell, self.hint_dir)

    def _draw_hint(self, x, y, s, d):
        c = self.canvas
        lw = max(3, int(s * 0.10))
        c.create_rectangle(x + 1, y + 1, x + s - 1, y + s - 1, outline=HINT, width=lw)
        dx, dy = DIRS[d]
        cx, cy = x + s / 2.0, y + s / 2.0
        ex, ey = cx + dx * s * 0.95, cy + dy * s * 0.95
        c.create_line(cx, cy, ex, ey, fill=HINT, width=lw, arrow='last',
                      arrowshape=(s * 0.28, s * 0.34, s * 0.14))