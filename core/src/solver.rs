// 推箱子求解器
// 思路：以「推」为搜索单位做 A*（玩家走动不计推数、只影响可达性），
//       用反向拉箱图（pull）预先算出「单箱到各个目标的最少推数」→ 死格表 + 匈牙利指派下界启发，
//       再配合 2×2 死块检测剪枝；A* 队列耗尽仍无解 → 返回不可解（穷举证明）。
use std::cmp::Reverse;
use std::collections::{BinaryHeap, HashMap, VecDeque};

pub const INF: u32 = u32::MAX / 4;
const BIGC: i64 = 1_000_000; // 匈牙利算法里的「不可达」代价

// 方向：0=上 1=下 2=左 3=右
pub const DX: [i32; 4] = [0, 0, -1, 1];
pub const DY: [i32; 4] = [-1, 1, 0, 0];
pub const DCH: [char; 4] = ['U', 'D', 'L', 'R'];

#[derive(Clone)]
pub struct Level {
    pub w: usize,
    pub h: usize,
    pub wall: Vec<bool>, // true = 墙 / 界外
    pub goal: Vec<bool>, // 目标格
    pub boxes: Vec<usize>,
    pub hero: usize,
}

impl Level {
    #[inline]
    pub fn nb(&self, cell: usize, d: usize) -> Option<usize> {
        let x = (cell % self.w) as i32 + DX[d];
        let y = (cell / self.w) as i32 + DY[d];
        if x < 0 || y < 0 || x >= self.w as i32 || y >= self.h as i32 {
            None
        } else {
            Some(y as usize * self.w + x as usize)
        }
    }
}

/// 绕箱子换边可达性：conn[cell*4+side] 是 bitmask（side 表示玩家站在 cell 的哪一侧邻格）
fn conn_table(lv: &Level) -> Vec<u8> {
    let n = lv.w * lv.h;
    let mut conn = vec![0u8; n * 4];
    let mut seen = vec![0u32; n];
    let mut stamp = 0u32;
    let mut q: Vec<usize> = Vec::with_capacity(n);
    for b in 0..n {
        if lv.wall[b] {
            continue;
        }
        for s in 0..4 {
            let p = match lv.nb(b, s) {
                Some(p) if !lv.wall[p] => p,
                _ => continue,
            };
            stamp += 1;
            q.clear();
            q.push(p);
            seen[p] = stamp;
            let mut mask = 1u8 << s;
            let mut qi = 0;
            while qi < q.len() {
                let cur = q[qi];
                qi += 1;
                for s2 in 0..4 {
                    if let Some(p2) = lv.nb(b, s2) {
                        if p2 == cur {
                            mask |= 1 << s2;
                        }
                    }
                }
                for d in 0..4 {
                    if let Some(nx) = lv.nb(cur, d) {
                        if nx != b && !lv.wall[nx] && seen[nx] != stamp {
                            seen[nx] = stamp;
                            q.push(nx);
                        }
                    }
                }
            }
            conn[b * 4 + s] = mask;
        }
    }
    conn
}

/// 反向「拉箱」图：状态 = 格子*4 + 玩家相对箱子的方位；从 seeds 这些目标格出发做 0-1 BFS
/// 返回 pull_min[cell]：单个箱子从 cell 推到 seeds 里任一目标所需的最少推数（INF=永远到不了）
fn pull_from(lv: &Level, conn: &[u8], seeds: &[usize]) -> Vec<u32> {
    let n = lv.w * lv.h;
    let mut dist = vec![INF; n * 4];
    let mut dq: VecDeque<usize> = VecDeque::new();
    for &c in seeds {
        for s in 0..4 {
            if let Some(p) = lv.nb(c, s) {
                if !lv.wall[p] {
                    let st = c * 4 + s;
                    if dist[st] > 0 {
                        dist[st] = 0;
                        dq.push_back(st);
                    }
                }
            }
        }
    }
    while let Some(st) = dq.pop_front() {
        let d = dist[st];
        let b = st / 4;
        let s = st % 4;
        let mask = conn[st];
        for s2 in 0..4 {
            if mask >> s2 & 1 == 1 {
                let st2 = b * 4 + s2;
                if dist[st2] > d {
                    dist[st2] = d;
                    dq.push_front(st2);
                }
            }
        }
        // 反向拉一步：箱子 b 被拉到玩家所在一侧 p，玩家退到 p 的同方向下一格 p2
        if let Some(p) = lv.nb(b, s) {
            if !lv.wall[p] {
                if let Some(p2) = lv.nb(p, s) {
                    if !lv.wall[p2] {
                        let st2 = p * 4 + s;
                        if dist[st2] > d + 1 {
                            dist[st2] = d + 1;
                            dq.push_back(st2);
                        }
                    }
                }
            }
        }
    }
    let mut pull_min = vec![INF; n];
    for c in 0..n {
        let mut m = INF;
        for s in 0..4 {
            let v = dist[c * 4 + s];
            if v < m {
                m = v;
            }
        }
        pull_min[c] = m;
    }
    // 箱子就摆在目标格上时推数为 0（即使该目标格四周都被墙堵死、没有可站的邻格）
    for &c in seeds {
        pull_min[c] = 0;
    }
    pull_min
}

fn pull_table(lv: &Level) -> (Vec<u32>, Vec<bool>) {
    let conn = conn_table(lv);
    let seeds: Vec<usize> = (0..lv.w * lv.h).filter(|&c| lv.goal[c]).collect();
    let pull_min = pull_from(lv, &conn, &seeds);
    let dead = (0..lv.w * lv.h).map(|c| !lv.wall[c] && !lv.goal[c] && pull_min[c] >= INF).collect();
    (pull_min, dead)
}

pub fn pull_table_pub(lv: &Level) -> (Vec<u32>, Vec<bool>) {
    pull_table(lv)
}

/// 匈牙利算法：方阵最小权匹配（O(n^3)）
fn hungarian(cost: &[Vec<i64>]) -> i64 {
    let n = cost.len();
    if n == 0 {
        return 0;
    }
    let m = cost[0].len();
    let inf = i64::MAX / 4;
    let mut u = vec![0i64; n + 1];
    let mut v = vec![0i64; m + 1];
    let mut p = vec![0usize; m + 1];
    let mut way = vec![0usize; m + 1];
    for i in 1..=n {
        p[0] = i;
        let mut j0 = 0usize;
        let mut minv = vec![inf; m + 1];
        let mut used = vec![false; m + 1];
        loop {
            used[j0] = true;
            let i0 = p[j0];
            let mut delta = inf;
            let mut j1 = 0usize;
            for j in 1..=m {
                if !used[j] {
                    let cur = cost[i0 - 1][j - 1] - u[i0] - v[j];
                    if cur < minv[j] {
                        minv[j] = cur;
                        way[j] = j0;
                    }
                    if minv[j] < delta {
                        delta = minv[j];
                        j1 = j;
                    }
                }
            }
            for j in 0..=m {
                if used[j] {
                    u[p[j]] += delta;
                    v[j] -= delta;
                } else {
                    minv[j] -= delta;
                }
            }
            j0 = j1;
            if p[j0] == 0 {
                break;
            }
        }
        loop {
            let j1 = way[j0];
            p[j0] = p[j1];
            j0 = j1;
            if j0 == 0 {
                break;
            }
        }
    }
    let mut res = 0i64;
    for j in 1..=m {
        if p[j] != 0 {
            res += cost[p[j] - 1][j - 1];
        }
    }
    res
}

struct Hctx {
    /// gcost[g][cell]：箱子从 cell 推到第 g 个目标所需最少推数（BIGC=不可达）
    gcost: Vec<Vec<i64>>,
    ngoal: usize,
}

impl Hctx {
    fn new(lv: &Level) -> Hctx {
        let conn = conn_table(lv);
        let goals: Vec<usize> = (0..lv.w * lv.h).filter(|&c| lv.goal[c]).collect();
        let mut gcost = Vec::new();
        for &g in &goals {
            let pm = pull_from(lv, &conn, &[g]);
            gcost.push(pm.into_iter().map(|x| if x >= INF { BIGC } else { x as i64 }).collect());
        }
        Hctx { gcost, ngoal: goals.len() }
    }

    /// 箱子→目标的匈牙利指派下界（箱子数 == 目标数时用；箱子多于目标时退化为「每箱到最近目标」之和）
    fn h(&self, boxes: &[u16]) -> u32 {
        if self.ngoal == 0 {
            return 0;
        }
        if boxes.len() == self.ngoal {
            let mut cost = vec![vec![BIGC; self.ngoal]; self.ngoal];
            for (i, &b) in boxes.iter().enumerate() {
                let bi = b as usize;
                for g in 0..self.ngoal {
                    cost[i][g] = self.gcost[g][bi];
                }
            }
            let v = hungarian(&cost);
            if v >= BIGC {
                INF
            } else {
                v as u32
            }
        } else {
            let mut h = 0i64;
            for &b in boxes {
                let bi = b as usize;
                let mut m = BIGC;
                for g in 0..self.ngoal {
                    if self.gcost[g][bi] < m {
                        m = self.gcost[g][bi];
                    }
                }
                h += m;
            }
            if h >= BIGC {
                INF
            } else {
                h as u32
            }
        }
    }
}

struct Ctx<'a> {
    lv: &'a Level,
    dead: Vec<bool>,
    seen: Vec<u32>,
    stamp: u32,
}

impl<'a> Ctx<'a> {
    /// 从 start 出发在「未占箱」区域洪水填充，返回最小格号（规范化玩家位置用）；out 里是全部可达格
    fn flood(&mut self, start: usize, boxes: &[u16], out: &mut Vec<u16>) -> u16 {
        out.clear();
        self.stamp += 1;
        let st = self.stamp;
        self.seen[start] = st;
        out.push(start as u16);
        let mut qi = 0;
        let mut mn = start as u16;
        while qi < out.len() {
            let cur = out[qi] as usize;
            qi += 1;
            if (cur as u16) < mn {
                mn = cur as u16;
            }
            for d in 0..4 {
                if let Some(nx) = self.lv.nb(cur, d) {
                    if !self.lv.wall[nx] && self.seen[nx] != st && boxes.binary_search(&(nx as u16)).is_err() {
                        self.seen[nx] = st;
                        out.push(nx as u16);
                    }
                }
            }
        }
        mn
    }
}

/// 2×2 死块：某个 2×2 方块里全是「墙或箱子」且不含目标格 → 死局
fn block_dead(lv: &Level, boxes: &[u16], cell: usize) -> bool {
    let w = lv.w as i32;
    let h = lv.h as i32;
    let cx = (cell % lv.w) as i32;
    let cy = (cell / lv.w) as i32;
    for dy in [-1i32, 0] {
        for dx in [-1i32, 0] {
            let x0 = cx + dx;
            let y0 = cy + dy;
            if x0 < 0 || y0 < 0 || x0 + 1 >= w || y0 + 1 >= h {
                continue;
            }
            let cs = [
                y0 as usize * lv.w + x0 as usize,
                y0 as usize * lv.w + (x0 + 1) as usize,
                (y0 + 1) as usize * lv.w + x0 as usize,
                (y0 + 1) as usize * lv.w + (x0 + 1) as usize,
            ];
            let mut all_block = true;
            let mut has_goal = false;
            for &c in cs.iter() {
                if lv.goal[c] {
                    has_goal = true;
                }
                if !(lv.wall[c] || boxes.binary_search(&(c as u16)).is_ok()) {
                    all_block = false;
                    break;
                }
            }
            if all_block && !has_goal {
                return true;
            }
        }
    }
    false
}

struct Node {
    boxes: Vec<u16>,
    player: u16,
    g: u32,
    parent: i32,
    push_cell: u16,
    dir: u8,
}

pub struct SolveResult {
    pub solvable: bool,
    pub moves: String,
    pub pushes: u32,
    pub states: u64,
}

fn is_win(lv: &Level, boxes: &[u16]) -> bool {
    let mut covered = 0;
    for &b in boxes {
        if lv.goal[b as usize] {
            covered += 1;
        }
    }
    let total = lv.goal.iter().filter(|g| **g).count();
    covered >= total
}

/// 把「推」的链路还原成逐步走子（U/D/L/R）：每推之前先 BFS 走最短路径到推的位置
fn reconstruct(lv: &Level, nodes: &[Node], goal_idx: usize, init_boxes: &[u16], init_hero: usize) -> String {
    let n = lv.w * lv.h;
    let mut chain: Vec<(usize, usize)> = Vec::new();
    let mut i = goal_idx as i32;
    while i >= 0 {
        let nd = &nodes[i as usize];
        if nd.parent >= 0 {
            chain.push((nd.push_cell as usize, nd.dir as usize));
        }
        i = nd.parent;
    }
    chain.reverse();
    let mut boxes: Vec<usize> = init_boxes.iter().map(|&b| b as usize).collect();
    let mut player = init_hero;
    let mut out = String::new();
    let mut prev = vec![i32::MAX; n];
    let mut q: VecDeque<usize> = VecDeque::new();
    for (cell, dir) in chain {
        for v in prev.iter_mut() {
            *v = i32::MAX;
        }
        q.clear();
        prev[player] = -2;
        q.push_back(player);
        while let Some(cur) = q.pop_front() {
            if cur == cell {
                break;
            }
            for d in 0..4 {
                if let Some(nx) = lv.nb(cur, d) {
                    if !lv.wall[nx] && prev[nx] == i32::MAX && !boxes.contains(&nx) {
                        prev[nx] = (cur * 4 + d) as i32;
                        q.push_back(nx);
                    }
                }
            }
        }
        let mut path: Vec<char> = Vec::new();
        let mut cur = cell;
        let mut guard = 0;
        while prev[cur] != -2 && guard < 1_000_000 {
            guard += 1;
            let p = prev[cur] as usize;
            let d = p % 4;
            path.push(DCH[d]);
            cur = p / 4;
        }
        path.reverse();
        for c in path {
            out.push(c);
        }
        out.push(DCH[dir]);
        let box_cell = lv.nb(cell, dir).expect("推的位置越界");
        let dst = lv.nb(box_cell, dir).expect("箱子的目标格越界");
        let bi = boxes.iter().position(|&x| x == box_cell).expect("推的位置没有箱子");
        boxes[bi] = dst;
        player = box_cell;
    }
    out
}

/// 冻结死锁（frozen deadlock）：在「墙 + 已冻结箱子」当障碍的前提下，反复找那些
/// 在某个轴的两个方向都推不动的箱子（前方是墙/冻结箱，或身后站人位是墙/冻结箱），
/// 迭代到不动点。冻结且不在目标点上的箱子 = 死局。
fn frozen_deadlock(lv: &Level, boxes: &[u16]) -> bool {
    let n = lv.w * lv.h;
    let mut frozen = vec![false; n];
    let mut changed = true;
    while changed {
        changed = false;
        for &b in boxes {
            let bi = b as usize;
            if frozen[bi] {
                continue;
            }
            let mut blocked = [false; 4];
            for d in 0..4 {
                let front = match lv.nb(bi, d) {
                    Some(x) => lv.wall[x] || frozen[x],
                    None => true,
                };
                let back = match lv.nb(bi, d ^ 1) {
                    Some(x) => lv.wall[x] || frozen[x],
                    None => true,
                };
                blocked[d] = front || back;
            }
            if blocked[0] && blocked[1] && blocked[2] && blocked[3] {
                frozen[bi] = true;
                changed = true;
            }
        }
    }
    for &b in boxes {
        if frozen[b as usize] && !lv.goal[b as usize] {
            return true;
        }
    }
    false
}

pub fn solve(lv: &Level) -> SolveResult {
    solve_w(lv, 1)
}

/// 加权 A*：优先值 f = g + w*h（w=1 即普通 A*；w>1 更快找到一条解，但不保证推数最少）
pub fn solve_w(lv: &Level, w: u32) -> SolveResult {
    let n = lv.w * lv.h;
    let (_pull, dead) = pull_table(lv);
    let hctx = Hctx::new(lv);
    let mut boxes: Vec<u16> = lv.boxes.iter().map(|&b| b as u16).collect();
    boxes.sort_unstable();
    if is_win(lv, &boxes) {
        return SolveResult { solvable: true, moves: String::new(), pushes: 0, states: 1 };
    }
    if boxes.iter().any(|&b| dead[b as usize]) {
        return SolveResult { solvable: false, moves: String::new(), pushes: 0, states: 1 };
    }
    if frozen_deadlock(lv, &boxes) {
        return SolveResult { solvable: false, moves: String::new(), pushes: 0, states: 1 };
    }
    let mut ctx = Ctx { lv, dead: dead.clone(), seen: vec![0u32; n], stamp: 0 };
    let mut nodes: Vec<Node> = Vec::new();
    let mut visited: HashMap<(Vec<u16>, u16), u32> = HashMap::new();
    let mut heap: BinaryHeap<Reverse<(u32, u32)>> = BinaryHeap::new();
    let mut reach: Vec<u16> = Vec::with_capacity(n);

    let canon0 = ctx.flood(lv.hero, &boxes, &mut reach);
    visited.insert((boxes.clone(), canon0), 0);
    let h0 = hctx.h(&boxes);
    nodes.push(Node { boxes: boxes.clone(), player: canon0, g: 0, parent: -1, push_cell: 0, dir: 0 });
    heap.push(Reverse((h0.saturating_mul(w), 0)));

    let mut states: u64 = 1;
    let mut goal_idx: Option<usize> = None;
    let mut reach_list: Vec<u16> = Vec::new();

    while let Some(Reverse((_f, idx))) = heap.pop() {
        let (node_boxes, node_player, node_g) = {
            let nd = &nodes[idx as usize];
            (nd.boxes.clone(), nd.player as usize, nd.g)
        };
        ctx.flood(node_player, &node_boxes, &mut reach_list);
        for i in 0..reach_list.len() {
            let p = reach_list[i] as usize;
            for d in 0..4 {
                let b = match lv.nb(p, d) {
                    Some(b) => b,
                    None => continue,
                };
                if lv.wall[b] || node_boxes.binary_search(&(b as u16)).is_err() {
                    continue;
                }
                let dst = match lv.nb(b, d) {
                    Some(x) => x,
                    None => continue,
                };
                if lv.wall[dst] || node_boxes.binary_search(&(dst as u16)).is_ok() {
                    continue;
                }
                if ctx.dead[dst] {
                    continue;
                }
                let mut nb = node_boxes.clone();
                let pos = nb.binary_search(&(b as u16)).unwrap();
                nb[pos] = dst as u16;
                nb.sort_unstable();
                if block_dead(lv, &nb, dst) {
                    continue;
                }
                if frozen_deadlock(lv, &nb) {
                    continue;
                }
                let canon = ctx.flood(b, &nb, &mut reach);
                if visited.contains_key(&(nb.clone(), canon)) {
                    continue;
                }
                let h = hctx.h(&nb);
                if h >= INF {
                    continue;
                }
                let g = node_g + 1;
                visited.insert((nb.clone(), canon), nodes.len() as u32);
                nodes.push(Node {
                    boxes: nb.clone(),
                    player: canon,
                    g,
                    parent: idx as i32,
                    push_cell: p as u16,
                    dir: d as u8,
                });
                let ni = (nodes.len() - 1) as u32;
                states += 1;
                if is_win(lv, &nb) {
                    goal_idx = Some(ni as usize);
                    break;
                }
                heap.push(Reverse((g.saturating_add(h.saturating_mul(w)), ni)));
            }
            if goal_idx.is_some() {
                break;
            }
        }
        if goal_idx.is_some() {
            break;
        }
    }

    match goal_idx {
        Some(gi) => {
            let moves = reconstruct(lv, &nodes, gi, &boxes, lv.hero);
            let pushes = nodes[gi].g;
            SolveResult { solvable: true, moves, pushes, states }
        }
        None => SolveResult { solvable: false, moves: String::new(), pushes: 0, states },
    }
}

/// 校验走子串是否合法并能通关（给定初始网格）
pub fn verify_moves(lv: &Level, moves: &str) -> Result<bool, String> {
    let mut boxes: Vec<usize> = lv.boxes.clone();
    boxes.sort_unstable();
    let mut hero = lv.hero;
    for ch in moves.chars() {
        let d = match ch {
            'U' => 0,
            'D' => 1,
            'L' => 2,
            'R' => 3,
            _ => return Err(format!("非法字符 {}", ch)),
        };
        let nx = lv.nb(hero, d).ok_or_else(|| "越界".to_string())?;
        if lv.wall[nx] {
            return Err("撞墙".to_string());
        }
        if let Ok(pos) = boxes.binary_search(&nx) {
            let dst = lv.nb(nx, d).ok_or_else(|| "箱子越界".to_string())?;
            if lv.wall[dst] || boxes.binary_search(&dst).is_ok() {
                return Err("箱子推不动".to_string());
            }
            boxes[pos] = dst;
            boxes.sort_unstable();
        }
        hero = nx;
    }
    let mut covered = 0;
    for &b in &boxes {
        if lv.goal[b] {
            covered += 1;
        }
    }
    let total = lv.goal.iter().filter(|g| **g).count();
    Ok(covered >= total)
}