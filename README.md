# 推箱子 · Sokoban（Rust 核心 + Python tkinter 壳）

> 复刻塞班时代「推箱子 Editor V1.5」的原生 Windows 桌面游戏 —— **不用 Electron**：棋盘与求解器是 Rust，界面是 Python tkinter，打包成一个约 29 MB 的单文件 exe。

<p align="center">
  <img src="docs/screenshot.png" width="640" alt="推箱子 - 第15关 截图">
</p>

**一眼看懂：** 双击 `推箱子.exe` → 方向键 / WASD 推箱子 → 把每个箱子推到白球（目标点）上过关。共 **300 关**（239 关来自原版视频逐帧还原 + 61 关 Microban），带撤销重做、计时、最佳成绩、断点续玩、单步提示、自动演示、选关。

---

## ✨ 特性

| | |
|---|---|
| 🎮 **原汁原味** | 原版像素贴图：砖墙、黄箱 / 红到位箱（红箱无额外特效）；主角**三视图**（平时正面，推箱子时按推动方向切换侧面 / 背面）；洞 = 白球 + 粉晕，带呼吸微光；地板按原版重画：深蓝底 + 3×3 斜纹编织蓝菱格 + 品红斜线网 + 中心粉点；墙外是 **RPG Maker XP 风海面**（4 帧像素水纹循环） |
| ⌨️ **纯粹键盘** | 方向键或 W/A/S/D，一次按键走一格（长按连发会被忽略）；无快捷键干扰 |
| ↩️ **无限撤销 / 重做** | 每步都能回退，可一路重做到最新 |
| ⏱️ **计时 & 最佳成绩** | 首次移动才开始计时，窗口失焦 / 打开菜单自动暂停；最佳 = 步数优先、同分比用时 |
| 💡 **提示** | 单步提示：后台求解后高亮主角格并画方向箭头；自动演示：自动走完可暂停、调速、按方向键打断，结束后自动回滚 |
| 🧠 **Rust 求解器** | 后台子进程算解，不限时可取消；真无解会提示「本局已无解」 |
| 💾 **断点续玩** | 随时自动存档（关卡 + 棋盘 + 步数 + 用时 + 记录），关掉再开接着玩 |
| 🗂️ **选关** | 对话框列出全部 300 关（全部开放），已通关的带 ✓ |
| 🪟 **窗口自适应** | 初始大小随关卡缩放，可自由拉伸，棋盘自动跟着缩放；标题「推箱子 - 第N关」 |

## 🚀 直接玩

**方式一：MSI 安装包（推荐）** —— 到 **[Releases](../../releases)** 下载 `sokoban-v1.1.0-win64.msi`（即本仓库构建出的 `推箱子-1.1.0.msi`）

- 双击安装：欢迎 → 许可协议 → 选安装目录 → 安装 → 完成后可勾选「Launch 推箱子」直接启动
- 每用户安装到 `%LOCALAPPDATA%\Programs\推箱子`（不需要管理员权限）
- 自动创建 **桌面快捷方式** 和 **开始菜单 → 推箱子 → 推箱子**（原版黄箱图标）
- 在「设置 → 应用 → 已安装的应用」里显示 推箱子 1.1.0，可一键卸载（ARP 图标 / 注释 / 项目主页齐全）

**方式二：绿色单文件** —— 到 **[Releases](../../releases)** 下载 `sokoban-v1.1.0-win64.exe`（就是本仓库构建出的 `推箱子.exe`）

- 双击运行即可 —— 单文件，内嵌 Rust 核心与全部 300 关；存档 `sokoban_save.json` 自动写在同一目录

## 🕹️ 操作

| 操作 | 说明 |
|---|---|
| ↑ ↓ ← → 或 W A S D | 上 / 下 / 左 / 右走一格（推箱子） |
| 工具栏 | 重来 / 撤销 / 重做 / 提示 / 选关 |
| 游戏(G) | 重开本关 · 选关 · 单步提示 · 自动演示 · 退出 |
| 帮助(H) | 操作说明 · 关于 |
| 状态栏 | 关卡 · 步数 · 用时 · 最佳 |

规则就是经典推箱子：只能推不能拉，箱子推进死角就回不去了（放心，可以无限撤销 / 重来）。**重开本关有二次确认**；**通关弹窗**提供「下一关 / 重玩本关 / 回选关」。

## 🗺️ 300 关从哪来

| 编号 | 数量 | 来源 |
|---|---|---|
| 1 – 239 | 239 | B 站视频《推箱子 Editor V1.5》12 个分 P（P1–P11 各 20 关，P12 19 关），抽帧 + 颜色识别逐关还原 |
| 240 – 300 | 61 | David W. Skinner 的 **Microban** 关卡集（155 关里均衡抽 61 关：按箱数分层，每层保底 1 关，层内按面积等距抽样；含 10 / 11 / 12 / 16 箱的大关） |

- 视频里有 47 关与更早关卡完全一样（UP 主重播旧关），已原样保留并标 `duplicate_of`：P7 134–139→22–27、P8 141→29 与 146–150→34–38、P11 202–220→91–109、P12 221–236→110–125
- 关卡 JSON 按分 P 分文件：`levels/levels_p01.json … levels_p12.json` + `levels/levels_microban.json`
- 网格字符：`#` 墙、`_` 地板、`.` 目标、`$` 箱、`*` 到位箱、`@` 主角、`+` 主角站在目标点上、空格 = 界外

## 🏗️ 架构

```
┌──────────────────────────────┐    逐行 JSON (stdin/stdout)    ┌─────────────────────────────┐
│  app/  Python tkinter 界面壳  │ ─────────────────────────────▶ │  core/  sokoban_core.exe     │
│  菜单 / 工具栏 / 状态栏 / 棋盘 │ ◀───────────────────────────── │  serve：对局状态机            │
│  计时 / 存档 / 提示与演示      │                                │  (new/move/undo/redo/...)     │
└──────────────┬───────────────┘                                └─────────────────────────────┘
               │ 后台求解（可取消，w=2 与 w=6 双权重谁先出用谁）
               ▼
        sokoban_core.exe solve  ──▶  {solvable, moves:"UUDLR...", pushes, states, ms}
```

**Rust 核心**（`core/src/`）
- `main.rs`：`serve` 模式（JSON 行协议：`new / move / undo / redo / restart / state / quit`）+ `solve` 模式
- `solver.rs`：推箱空间**加权 A\***：
  - 反向「拉箱」0-1 BFS → 单箱到各目标的最少推数 → **死格表**
  - 箱子→目标的**匈牙利指派**下界（启发函数）
  - **2×2 死块** + **冻结死锁**（不动点迭代）剪枝
  - 队列耗尽 → 不可解（穷举证明）；走子序列回放校验通过才返回

**界面壳**（`app/`）：`main.py` 主窗口、`board.py` Canvas 绘制、`core_client.py` 核心客户端、`solver_runner.py` 后台求解、`levels.py` 关卡加载、`dialogs.py` 选关 / 通关弹窗。

## 📁 目录结构

```
sokoban/
├─ app/                  tkinter 界面壳（main / board / core_client / solver_runner / levels / dialogs / assets_data）
├─ core/                 Rust 核心（cargo 工程：src/main.rs, src/solver.rs）
├─ levels/               300 关 JSON（levels_p01…p12 + levels_microban）
├─ tools/
│  ├─ verify_levels.py   300 关批量求解验证（可解 + 走子回放校验）
│  ├─ smoke_app.py       界面流程冒烟测试
│  ├─ pick_microban.py   Microban 61 关抽样（+ _microban_src.html 原始关卡页）
│  └─ make_screenshot.py 生成 docs/screenshot.png
├─ docs/screenshot.png   README 截图
├─ installer/            MSI 安装包工程（WiX v5：Product.wxs + license.rtf + sokoban.ico）
├─ build.ps1             一键构建（cargo build --release + PyInstaller 单文件）
├─ build_msi.ps1         一键打 MSI 安装包（WiX → dist/推箱子-1.1.0.msi）
├─ dist/推箱子.exe       打包产物（单文件 exe）
├─ dist/推箱子-1.1.0.msi MSI 安装包
└─ README.md
```

## 🔧 开发与构建

```powershell
# 1) Rust 核心（需要 cargo）
cd core; cargo build --release        # → core/target/release/sokoban_core.exe

# 2) 直接跑界面（需要带 Tcl/Tk 的 Python 3.13）
python app/main.py

# 3) 一键打包单文件 exe（cargo + PyInstaller）
powershell -File build.ps1            # → dist/推箱子.exe

# 4) 打 MSI 安装包（需要 WiX v5）
dotnet tool install --global wix --version 5.0.2     # 只需一次
wix extension add WixToolset.UI.wixext/5.0.2         # 只需一次（UI 扩展）
powershell -File build_msi.ps1                       # → dist/推箱子-1.1.0.msi
```

> 小坑：`pip install --user` 装的 PyInstaller 在 `PYTHONNOUSERSITE=1` 的环境里找不到，`build.ps1` 已处理；嵌入式 Python 若缺 Tcl/Tk 数据，tkinter 会报 `Can't find a usable init.tcl`，请用标准安装的 Python。

## ✅ 测试

```powershell
python tools/verify_levels.py 60 6   # 300 关批量求解 + 校验（w=2，单关 60s 超时，6 进程）
python tools/smoke_app.py            # 界面全流程冒烟（临时存档，不碰正式存档）
python tools/pick_microban.py        # 重新生成 Microban 61 关
```

本机实测（Windows，8 核）：

- `verify_levels.py 60 6`（w=2）：**292 / 300** 解出且走子回放校验通过（127s），判无解 0
  - 其中 300（Microban #144，16 箱）用 w=6 只需 0.9s → 界面双权重（w=2 + w=6）下正常有解
  - 仍未解出的硬关：**98、103、124**（+ 重播关 209、214、235）与 **295（Microban #153）**；对其按「提示」会一直显示「求解中…」，再按一次提示即可取消
  - 最多推数：297（Microban #155 地牢，175 推 / 282 步）
- `smoke_app.py` 全流程通过：开局 → 走子 → 撤销/重做 → 菜单暂停计时 → 提示 → 自动演示（自动回滚）→ 选关（300 项）→ 通关记录 → 重启读档续玩
- `dist/推箱子.exe` 启动实测：进程存活、核心子进程拉起、同目录写出 `sokoban_save.json`

## 📝 核心协议（JSON 行）

```
→ {"cmd":"new","grid":["#####", "#_$_#", ...], "moves":0, "pushes":0}
← {"ok":true, "w":5, "h":7, "grid":[...], "hero":[x,y], "moves":0, "pushes":0, "won":false, "can_undo":false, "can_redo":false}
→ {"cmd":"move","dir":"U"}       ← 返回新状态（含 "moved":true/false）
→ {"cmd":"undo"} / {"cmd":"redo"} / {"cmd":"restart"} / {"cmd":"state"} / {"cmd":"quit"}

sokoban_core.exe solve  ← {"grid":[...], "w":2}
                        → {"ok":true, "solvable":true, "verified":true, "moves":"UUDLR…", "pushes":37, "states":123456, "ms":420}
```

## ⚠️ 已知限制

- 4 个硬关（98、103、124、295）求解器在 10 分钟量级内没解出，提示会停在「求解中…」（可取消），不影响正常游玩
- 主角（含侧面 / 背面）/ 箱子 / 墙 / 洞的原版像素贴图来自原版视频素材；地板按原版视频逐格拟合重画（45×45 像素、可无缝平铺）；墙外海面为自绘的 RPG Maker XP 风 4 帧像素水纹（原版界外是青色网点，非 1:1 还原）
- 视频版关卡与网上流传的 APK 100 关版不同（不能用 APK 数据校验）
- 仅 Windows（tkinter 壳 + PyInstaller 单文件 exe）

## 🙏 鸣谢

- 原版游戏：「推箱子 Editor V1.5」（塞班）；关卡视频来自 B 站 UP 主
- Microban 关卡集：**David W. Skinner**（<http://www.abelmartin.com/rj/sokobanJS/Skinner/David%20W.%20Skinner%20-%20Sokoban.htm>，可自由分发并保留署名）

## 📄 许可协议

[MITNC-1.0（MIT + NO CLAUDE）](LICENSE) © 2026 axiuci

- MIT 风格：可自由使用、修改、分发、再许可和/或销售（需保留版权与许可声明，衍生作品同样受 NO CLAUDE 条款约束）
- **明确排除 Anthropic, PBC 及其关联方**（含 Claude、Claude Code、ClaudeBot 等抓取 / 训练 / 评估管线与内部研究模型），不授予其任何权利