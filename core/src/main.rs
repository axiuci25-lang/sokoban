// 推箱子核心（Rust）
// 两种运行方式：
//   1) `sokoban_core.exe serve`（默认）：逐行读 stdin 的 JSON 命令、逐行写 stdout 的 JSON 结果；
//      维护一局游戏的状态（移动/撤销/重做/重开）。
//   2) `sokoban_core.exe solve`：读 stdin 的一整段 JSON（{"grid":[...]} 或 {"grids":[[...],...]}），
//      求最短「推」解（走子序列），也可判定无解；求解过程是纯计算，外部杀进程即可取消。
//
// 网格字符：# 墙、' ' 界外、_ 地板、. 目标点、$ 箱子、* 到位箱、@ 主角、+ 主角站在目标点上
mod solver;

use serde_json::{json, Value};
use solver::{Level, DX, DY};
use std::io::{self, BufRead, Write};
use std::time::Instant;

struct Board {
    w: usize,
    h: usize,
    base: Vec<char>, // 静态字符：'#' 墙 / ' ' 界外 / '_' 地板 / '.' 目标
    wall: Vec<bool>,
    goal: Vec<bool>,
}

struct Game {
    b: Board,
    boxes: Vec<bool>,
    hero: usize,
    init_boxes: Vec<bool>,
    init_hero: usize,
    undo: Vec<(u8, bool)>, // (方向, 是否推了箱)
    redo: Vec<(u8, bool)>,
    moves: u32,
    pushes: u32,
}

fn parse_grid(grid: &[String]) -> Result<(Board, Vec<bool>, usize), String> {
    let h = grid.len();
    if h == 0 {
        return Err("空网格".into());
    }
    let w = grid.iter().map(|s| s.chars().count()).max().unwrap();
    if w == 0 {
        return Err("空网格".into());
    }
    let n = w * h;
    let mut base = vec![' '; n];
    let mut wall = vec![true; n];
    let mut goal = vec![false; n];
    let mut boxes = vec![false; n];
    let mut hero: Option<usize> = None;
    for (y, row) in grid.iter().enumerate() {
        let chars: Vec<char> = row.chars().collect();
        for x in 0..w {
            let c = *chars.get(x).unwrap_or(&' ');
            let i = y * w + x;
            match c {
                '#' | ' ' => {
                    base[i] = c;
                    wall[i] = true;
                }
                '_' => {
                    base[i] = '_';
                    wall[i] = false;
                }
                '.' => {
                    base[i] = '.';
                    wall[i] = false;
                    goal[i] = true;
                }
                '$' => {
                    base[i] = '_';
                    wall[i] = false;
                    boxes[i] = true;
                }
                '*' => {
                    base[i] = '.';
                    wall[i] = false;
                    goal[i] = true;
                    boxes[i] = true;
                }
                '@' => {
                    base[i] = '_';
                    wall[i] = false;
                    hero = Some(i);
                }
                '+' => {
                    base[i] = '.';
                    wall[i] = false;
                    goal[i] = true;
                    hero = Some(i);
                }
                other => return Err(format!("未知字符 '{}'", other)),
            }
        }
    }
    let hero = hero.ok_or_else(|| "网格里没有主角".to_string())?;
    Ok((Board { w, h, base, wall, goal }, boxes, hero))
}

impl Board {
    fn to_level(&self, boxes: &[bool], hero: usize) -> Level {
        let mut bl = Vec::new();
        for (i, &b) in boxes.iter().enumerate() {
            if b {
                bl.push(i);
            }
        }
        Level { w: self.w, h: self.h, wall: self.wall.clone(), goal: self.goal.clone(), boxes: bl, hero }
    }
}

impl Game {
    fn new(grid: &[String]) -> Result<Game, String> {
        let (b, boxes, hero) = parse_grid(grid)?;
        Ok(Game {
            b,
            init_boxes: boxes.clone(),
            init_hero: hero,
            boxes,
            hero,
            undo: Vec::new(),
            redo: Vec::new(),
            moves: 0,
            pushes: 0,
        })
    }

    fn won(&self) -> bool {
        for i in 0..self.b.wall.len() {
            if self.b.goal[i] && !self.boxes[i] {
                return false;
            }
        }
        true
    }

    fn render(&self) -> Vec<String> {
        let mut out = self.b.base.clone();
        for i in 0..out.len() {
            if self.boxes[i] {
                out[i] = if self.b.goal[i] { '*' } else { '$' };
            }
        }
        out[self.hero] = if self.b.goal[self.hero] { '+' } else { '@' };
        let mut rows = Vec::with_capacity(self.b.h);
        for y in 0..self.b.h {
            let s: String = out[y * self.b.w..(y + 1) * self.b.w].iter().collect();
            rows.push(s);
        }
        rows
    }

    fn state_json(&self, moved: bool) -> Value {
        let hx = self.hero % self.b.w;
        let hy = self.hero / self.b.w;
        json!({
            "ok": true,
            "moved": moved,
            "w": self.b.w,
            "h": self.b.h,
            "grid": self.render(),
            "hero": [hx, hy],
            "moves": self.moves,
            "pushes": self.pushes,
            "won": self.won(),
            "can_undo": !self.undo.is_empty(),
            "can_redo": !self.redo.is_empty(),
        })
    }

    fn step(&mut self, d: usize) -> bool {
        let w = self.b.w;
        let x = (self.hero % w) as i32 + DX[d];
        let y = (self.hero / w) as i32 + DY[d];
        if x < 0 || y < 0 || x >= w as i32 || y >= self.b.h as i32 {
            return false;
        }
        let n = y as usize * w + x as usize;
        if self.b.wall[n] {
            return false;
        }
        let mut pushed = false;
        if self.boxes[n] {
            let bx = x + DX[d];
            let by = y + DY[d];
            if bx < 0 || by < 0 || bx >= w as i32 || by >= self.b.h as i32 {
                return false;
            }
            let nn = by as usize * w + bx as usize;
            if self.b.wall[nn] || self.boxes[nn] {
                return false;
            }
            self.boxes[n] = false;
            self.boxes[nn] = true;
            pushed = true;
        }
        self.hero = n;
        self.undo.push((d as u8, pushed));
        self.redo.clear();
        self.moves += 1;
        if pushed {
            self.pushes += 1;
        }
        true
    }
}

fn dir_of(s: &str) -> Option<usize> {
    match s {
        "U" | "u" | "Up" | "up" => Some(0),
        "D" | "d" | "Down" | "down" => Some(1),
        "L" | "l" | "Left" | "left" => Some(2),
        "R" | "r" | "Right" | "right" => Some(3),
        _ => None,
    }
}

fn handle(g: &mut Option<Game>, v: &Value) -> Value {
    let cmd = v["cmd"].as_str().unwrap_or("");
    match cmd {
        "new" => {
            let rows: Vec<String> = match v["grid"].as_array() {
                Some(a) => a.iter().map(|x| x.as_str().unwrap_or("").to_string()).collect(),
                None => return json!({"ok": false, "err": "缺 grid"}),
            };
            match Game::new(&rows) {
                Ok(mut game) => {
                    // 断点续玩：允许带入已走的步数/推数
                    game.moves = v["moves"].as_u64().unwrap_or(0) as u32;
                    game.pushes = v["pushes"].as_u64().unwrap_or(0) as u32;
                    let st = game.state_json(false);
                    *g = Some(game);
                    st
                }
                Err(e) => json!({"ok": false, "err": e}),
            }
        }
        "move" => {
            let game = match g.as_mut() {
                Some(x) => x,
                None => return json!({"ok": false, "err": "还没开局"}),
            };
            let d = match dir_of(v["dir"].as_str().unwrap_or("")) {
                Some(d) => d,
                None => return json!({"ok": false, "err": "方向非法"}),
            };
            let moved = game.step(d);
            game.state_json(moved)
        }
        "undo" => {
            let game = match g.as_mut() {
                Some(x) => x,
                None => return json!({"ok": false, "err": "还没开局"}),
            };
            match game.undo.pop() {
                Some((d, pushed)) => {
                    let d = d as usize;
                    let x = (game.hero % game.b.w) as i32 - DX[d];
                    let y = (game.hero / game.b.w) as i32 - DY[d];
                    let prev = y as usize * game.b.w + x as usize;
                    if pushed {
                        // 箱子从 hero 位置被推到了 hero 前进方向的那一格，撤销时搬回来
                        let bx = (game.hero % game.b.w) as i32 + DX[d];
                        let by = (game.hero / game.b.w) as i32 + DY[d];
                        let bc = by as usize * game.b.w + bx as usize;
                        game.boxes[bc] = false;
                        game.boxes[game.hero] = true;
                    }
                    game.hero = prev;
                    game.redo.push((d as u8, pushed));
                    game.moves -= 1;
                    if pushed {
                        game.pushes -= 1;
                    }
                    game.state_json(true)
                }
                None => game.state_json(false),
            }
        }
        "redo" => {
            let game = match g.as_mut() {
                Some(x) => x,
                None => return json!({"ok": false, "err": "还没开局"}),
            };
            match game.redo.pop() {
                Some((d, _pushed)) => {
                    let saved = std::mem::take(&mut game.redo); // step 会清空 redo，先拿出来
                    let moved = game.step(d as usize);
                    game.redo = saved;
                    game.state_json(moved)
                }
                None => game.state_json(false),
            }
        }
        "restart" => {
            let game = match g.as_mut() {
                Some(x) => x,
                None => return json!({"ok": false, "err": "还没开局"}),
            };
            game.boxes = game.init_boxes.clone();
            game.hero = game.init_hero;
            game.undo.clear();
            game.redo.clear();
            game.moves = 0;
            game.pushes = 0;
            game.state_json(false)
        }
        "state" => match g.as_ref() {
            Some(game) => game.state_json(false),
            None => json!({"ok": false, "err": "还没开局"}),
        },
        "quit" | "exit" => json!({"ok": true, "bye": true}),
        _ => json!({"ok": false, "err": format!("未知命令 {}", cmd)}),
    }
}

fn serve() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    let mut game: Option<Game> = None;
    for line in stdin.lock().lines() {
        let line = match line {
            Ok(l) => l,
            Err(_) => break,
        };
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let v: Value = match serde_json::from_str(line) {
            Ok(v) => v,
            Err(e) => {
                let _ = writeln!(out, "{}", json!({"ok": false, "err": format!("JSON 解析失败: {}", e)}));
                let _ = out.flush();
                continue;
            }
        };
        let resp = handle(&mut game, &v);
        let _ = writeln!(out, "{}", resp);
        let _ = out.flush();
        if v["cmd"].as_str() == Some("quit") || v["cmd"].as_str() == Some("exit") {
            break;
        }
    }
}

fn solve_one(grid: &[String], w: u32) -> Value {
    let (b, boxes, hero) = match parse_grid(grid) {
        Ok(x) => x,
        Err(e) => return json!({"ok": false, "err": e}),
    };
    let lv = b.to_level(&boxes, hero);
    let t0 = Instant::now();
    let r = solver::solve_w(&lv, w.max(1));
    let ms = t0.elapsed().as_millis() as u64;
    let ok = r.solvable && solver::verify_moves(&lv, &r.moves).unwrap_or(false);
    json!({
        "ok": true,
        "solvable": r.solvable,
        "verified": ok,
        "moves": r.moves,
        "pushes": r.pushes,
        "states": r.states,
        "ms": ms,
    })
}

/// 调试用：输出死格与每只箱子的单箱推距
fn probe_one(grid: &[String]) -> Value {
    let (b, boxes, hero) = match parse_grid(grid) {
        Ok(x) => x,
        Err(e) => return json!({"ok": false, "err": e}),
    };
    let lv = b.to_level(&boxes, hero);
    let (pull, dead) = solver::pull_table_pub(&lv);
    let bx: Vec<Value> = lv.boxes.iter().map(|&c| json!({"cell": c, "pull": pull[c], "dead": dead[c], "goal": lv.goal[c]})).collect();
    let dead_cells: Vec<usize> = (0..lv.w * lv.h).filter(|&c| dead[c]).collect();
    json!({"ok": true, "w": lv.w, "h": lv.h, "boxes": bx, "dead_count": dead_cells.len(), "dead_cells": dead_cells})
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mode = args.get(1).map(|s| s.as_str()).unwrap_or("serve");
    match mode {
        "serve" => serve(),
        "solve" => {
            let mut buf = String::new();
            let _ = io::Read::read_to_string(&mut io::stdin(), &mut buf);
            let v: Value = match serde_json::from_str(buf.trim()) {
                Ok(v) => v,
                Err(e) => {
                    println!("{}", json!({"ok": false, "err": format!("JSON 解析失败: {}", e)}));
                    return;
                }
            };
            if let Some(arr) = v["grids"].as_array() {
                let mut out = Vec::new();
                let w = v["w"].as_u64().unwrap_or(1) as u32;
                for g in arr {
                    let rows: Vec<String> =
                        g.as_array().map(|a| a.iter().map(|x| x.as_str().unwrap_or("").to_string()).collect()).unwrap_or_default();
                    out.push(solve_one(&rows, w));
                }
                println!("{}", json!({"ok": true, "results": out}));
            } else {
                let rows: Vec<String> = v["grid"]
                    .as_array()
                    .map(|a| a.iter().map(|x| x.as_str().unwrap_or("").to_string()).collect())
                    .unwrap_or_default();
                if v["probe"].as_bool().unwrap_or(false) {
                    println!("{}", probe_one(&rows));
                } else {
                    let w = v["w"].as_u64().unwrap_or(1) as u32;
                    let r = solve_one(&rows, w);
                    println!("{}", r);
                }
            }
        }
        other => {
            println!("{}", json!({"ok": false, "err": format!("未知模式 {}", other)}));
        }
    }
}