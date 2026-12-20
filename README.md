# 推箱子（Rust 核心 + Python tkinter 壳）

复刻塞班时代「推箱子 Editor V1.5」的原生 Windows 桌面游戏：**不做 Electron**，棋盘状态机与求解器用 Rust 写（子进程 + JSON 通信），界面用 Python tkinter。

共 **300 关**：
- 第 1–239 关：B 站视频《推箱子 Editor V1.5》12 个分 P（239 关）逐帧抽帧识别还原
- 第 240–300 关：David W. Skinner 的 Microban 关卡集（155 关里按箱数分层：**每个箱数层保底 1 关**、剩余名额按各层关数比例分配，层内按面积等距抽样，共 61 关；含 16 箱的 #144 / #155、12 箱、11 箱、10 箱等大关）

## 目录结构

```
sokoban/
├─ app/                    Python tkinter 界面壳
│  ├─ main.py              主窗口：菜单 / 工具栏 / 状态栏 / 键盘 / 计时 / 存档 / 提示与演示
│  ├─ board.py             棋盘绘制（按视频配色重绘贴图：砖墙、菱形地板、目标、箱子、主角）
│  ├─ core_client.py       Rust 核心 serve 模式客户端（逐行 JSON）
│  ├─ solver_runner.py     后台求解子进程（可取消）
│  ├─ levels.py            关卡数据加载
│  └─ dialogs.py           选关对话框、通关弹窗、帮助/关于文本
├─ core/                   Rust 核心（cargo 工程）
│  ├─ Cargo.toml
│  └─ src/
│     ├─ main.rs           serve（对局状态机）/ solve（求解）两种模式
│     └─ solver.rs         推箱空间 A*：反向拉箱死格表 + 匈牙利指派下界 + 2×2 死块 + 冻结死锁(不动点) + 加权
├─ levels/                 关卡数据（每 P 一个 JSON，另加 Microban）
│  ├─ levels_p01.json … levels_p12.json   视频 239 关（P12 为 19 关）
│  └─ levels_microban.json                 Microban 61 关（id 240–300）
├─ tools/
│  ├─ verify_levels.py     用 Rust 求解器批量验证全部关卡（可解 + 走子合法）
│  └─ smoke_app.py         tkinter 界面冒烟测试（开局 / 走子 / 撤销重做 / 提示 / 演示 / 通关 / 续玩）
├─ build.ps1               一键构建（cargo build --release + PyInstaller 单文件 exe）
└─ dist/推箱子.exe          打包产物（单文件）
```

## 运行

- 直接玩：双击 `dist/推箱子.exe`（单文件，内嵌核心 exe 与关卡 JSON；存档 `sokoban_save.json` 写在 exe 同目录）
- 开发时直接跑界面（需要带 Tcl/Tk 的 Python 3.13）：

```
python app/main.py
```

> 注意：`python` 若指向不带 Tcl/Tk 数据的嵌入式 Python，tkinter 会报 `Can't find a usable init.tcl`；
> 本机用 `C:\Program Files\Python313\python.exe`。

## 构建

```
core:  cargo build --release          → core/target/release/sokoban_core.exe
打包:  powershell -File build.ps1     → dist/推箱子.exe（PyInstaller --onefile --windowed）
```

`build.ps1` 需要：Rust 工具链（cargo）、带 tkinter 的 Python 3、`pyinstaller`（`pip install --user pyinstaller`）。

## 玩法与功能

- 键盘：方向键 或 W/A/S/D，一次按键走一格（长按连发会被忽略）；无快捷键、无音效
- 工具栏：重来 / 撤销 / 重做 / 提示 / 选关
- 菜单：`游戏(G)` = 重开本关 / 选关 / 单步提示 / 自动演示 / 退出；`帮助(H)` = 操作说明 / 关于
- 状态栏：关卡 / 步数 / 用时 / 最佳
- 撤销、重做无限步；只记步数；重开本关有二次确认
- 通关弹窗：下一关 / 重玩本关 / 回选关
- 计时：首次移动才开始，窗口失焦或打开菜单时暂停
- 最佳成绩：步数优先，步数相同比用时
- 提示：
  - 单步提示：后台求解，高亮主角格 + 方向箭头
  - 自动演示：按求解结果自动走，可暂停、调速、按任意方向键打断，结束后自动回滚到演示前
  - 求解在后台子进程里算，不限时，可再按「提示」取消；无解会提示「本局已无解」
- 断点续玩：存档写在 exe 同目录的 `sokoban_save.json`（当前关卡 + 棋盘 + 步数 + 用时 + 通关记录 + 最佳成绩）
- 选关对话框：显示全部 300 关（全部开放），带通关标记 ✓
- 窗口标题「推箱子 - 第N关」，窗口初始大小随关卡缩放，可自由拉伸（棋盘自动缩放）
- 字符含义：`#` 墙、`_` 地板、`.` 目标点、`$` 箱子、`*` 到位箱、`@` 主角、`+` 主角站在目标点上、空格=界外

## 关卡数据格式

```json
{"count": 20, "levels": [
  {"id": 1, "source": {"p": 1, "k": 1, "t": 0.55}, "rows": 8, "cols": 8,
   "grid": ["  ###   ", "..."]}
]}
```

- 视频关：`source = {p, k, t}`（分 P、第几关、抽帧时刻秒）；`duplicate_of` 表示与更早关卡完全相同
  （视频本身重播：P7 134–139→22–27、P8 141→29 与 146–150→34–38、P11 202–220→91–109、P12 221–236→110–125）
- Microban 关：`source = {set: "Microban", no: 原序号, title: 原标题}`

## 核心协议（`sokoban_core.exe`）

1. `sokoban_core.exe serve`：逐行 JSON
   - `{"cmd":"new","grid":[...],"moves":0,"pushes":0}` / `{"cmd":"move","dir":"U|D|L|R"}` / `undo` / `redo` / `restart` / `state` / `quit`
   - 返回 `{ok, moved, w, h, grid, hero, moves, pushes, won, can_undo, can_redo}`
2. `sokoban_core.exe solve`：stdin 给 `{"grid":[...], "w": 2}`（w 为加权 A* 权重，缺省 1）
   - 返回 `{ok, solvable, verified, moves, pushes, states, ms}`；`moves` 是 U/D/L/R 走子串
   - 无解时 `solvable=false`（A* 队列耗尽 = 穷举证明）；外部杀进程即可取消

## 测试

```
python tools/verify_levels.py 60 6     # 300 关批量求解 + 校验（w=2，单关 60s 超时，6 进程）
python tools/smoke_app.py              # 界面流程冒烟（用临时存档，不碰正式存档）
python tools/pick_microban.py          # 重新生成 levels/levels_microban.json（需 tools/_microban_src.html）
```

本机实测（Windows，8 核）：

- `verify_levels.py 60 6`（只用 w=2）：**292 / 300**「解出 + 走子序列回放校验通过」，总耗时 127s，判无解 0 关
  - 超时 8 个：98、103、124 + 它们的重播关 209、214、235，以及 Microban 的 295（#153）、300（#144）
  - 其中 **300 用 w=4/6/8 都能在 1~6 秒内解出**（界面用 w=2+6 双权重组合，所以界面里 300 正常有解）
  - 98、103、124、295 是硬关：w=2 单独跑 25 分钟（旧版）/ 加冻结死锁后跑 10 分钟 / w 从 1 扫到 96 各 40 秒，都未解出
  - 冻结死锁剪枝提速明显：129 从 1.08M 状态→14k（0.1s）、298 从 50s→6s、123 从 10.6s→5.0s、119 从 35s→23s
  - 最多推数：297（Microban #155 地牢，175 推 / 282 步）
- `smoke_app.py`：开局 → 走子 → 撤销/重做 → 单步提示 → 自动演示（跑完自动回滚）→ 选关对话框（300 项）→ 求解通关 → 重启读档续玩，全部通过
- `dist/推箱子.exe` 启动实测：进程存活、拉起核心子进程、同目录生成 `sokoban_save.json`