# 从 Microban 155 关里「均衡」挑 61 关（按箱数分层比例分配，层内按棋盘面积等距抽样）
# 输入：_microban_src.html（sneezingtiger.com 的 Microban 文本页，作者 David W. Skinner，155 关）
# 输出：levels_microban.json（id 240–300，共 61 关）
import json, os, re
from collections import deque, Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(HERE, '_microban_src.html')
OUT = os.path.join(ROOT, 'levels', 'levels_microban.json')
WANT = 61
FIRST_ID = 240


def parse():
    raw = open(SRC, 'rb').read().decode('latin-1')
    m = re.search(r'<pre[^>]*>(.*?)</pre>', raw, re.S)
    block = m.group(1).replace('\r\n', '\n')
    levels, cur = [], None
    for ln in block.split('\n'):
        mm = re.match(r'^\s*Level\s+(\d+)\s*$', ln)
        if mm:
            if cur:
                levels.append(cur)
            cur = {'no': int(mm.group(1)), 'rows': []}
            continue
        if cur is None:
            continue
        if ln.strip().startswith("'"):      # 关卡标题行（如 'Duh!'）
            cur['title'] = ln.strip().strip("'")
            continue
        cur['rows'].append(ln)
    if cur:
        levels.append(cur)
    return levels


def conv(lv):
    """Microban 文本 → 我们的网格字符： # 墙、_ 地板、. 目标、$ 箱、* 到位箱、@ 英雄、+ 英雄在目标上、空格=界外"""
    rows = lv['rows']
    while rows and not rows[0].strip():
        rows.pop(0)
    while rows and not rows[-1].strip():
        rows.pop()
    w = max(len(r) for r in rows)
    g = [list(r.ljust(w)) for r in rows]
    h = len(g)
    out = [[False] * w for _ in range(h)]
    dq = deque()
    for y in range(h):
        for x in (0, w - 1):
            if g[y][x] == ' ' and not out[y][x]:
                out[y][x] = True
                dq.append((y, x))
    for x in range(w):
        for y in (0, h - 1):
            if g[y][x] == ' ' and not out[y][x]:
                out[y][x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and g[ny][nx] == ' ' and not out[ny][nx]:
                out[ny][nx] = True
                dq.append((ny, nx))
    for y in range(h):
        for x in range(w):
            if g[y][x] == ' ' and not out[y][x]:
                g[y][x] = '_'
    return [''.join(r) for r in g]


def pick(levels):
    """按箱数分层，层内按面积排序等距抽样；层名额 = 按比例向下取整 + 最大余数补足"""
    strata = {}
    for lv in levels:
        strata.setdefault(lv['box'], []).append(lv)
    total = len(levels)
    bs = sorted(strata)
    # 每个箱数层先保底 1 关（保证 10 箱、16 箱这种大关也进来），剩下的名额按各层关数比例分配
    alloc = {b: 1 for b in bs}
    remain = WANT - len(bs)
    quota = {b: remain * len(strata[b]) / total for b in bs}
    add = {b: int(q) for b, q in quota.items()}
    rem = remain - sum(add.values())
    order = sorted(bs, key=lambda b: (-(quota[b] - add[b]), b))
    for b in order[:rem]:
        add[b] += 1
    for b in bs:
        alloc[b] += add[b]
    chosen = []
    for b in sorted(strata):
        arr = sorted(strata[b], key=lambda lv: (lv['cols'] * lv['rows'], lv['no']))
        k = alloc[b]
        n = len(arr)
        idxs = []
        for j in range(k):
            i = int((j + 0.5) * n / k)
            while i in idxs:
                i += 1
            idxs.append(min(i, n - 1))
        for i in idxs:
            chosen.append(arr[i])
    return chosen, alloc


def main():
    levels = parse()
    for lv in levels:
        g = conv(lv)
        flat = ''.join(g)
        lv['grid'] = g
        lv['cols'] = len(g[0])
        lv['rows'] = len(g)
        lv['box'] = flat.count('$') + flat.count('*')
        lv['tgt'] = flat.count('.') + flat.count('*') + flat.count('+')
        lv['hero'] = flat.count('@') + flat.count('+')
        assert lv['box'] == lv['tgt'] and lv['hero'] == 1, lv['no']
    # 与视频 239 关去重检查（归一化：去掉界外空格）
    def norm(g):
        return ''.join(''.join(r).replace(' ', '') for r in g)
    video_keys = set()
    for p in range(1, 13):
        for v in json.load(open(os.path.join(ROOT, 'levels', 'levels_p%02d.json' % p), encoding='utf-8'))['levels']:
            video_keys.add(norm(v['grid']))
    clash = [lv['no'] for lv in levels if norm(lv['grid']) in video_keys]
    print('与视频关重复的 Microban 关:', clash)
    levels = [lv for lv in levels if norm(lv['grid']) not in video_keys]
    chosen, alloc = pick(levels)
    print('分层名额:', alloc, '总', len(chosen))
    out = []
    for i, lv in enumerate(chosen):
        out.append({
            'id': FIRST_ID + i,
            'source': {'set': 'Microban', 'no': lv['no'], 'title': lv.get('title')},
            'rows': lv['rows'], 'cols': lv['cols'], 'grid': lv['grid'],
        })
    json.dump({'count': len(out), 'levels': out}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('写出', OUT, len(out), '关: ids', out[0]['id'], '..', out[-1]['id'])
    print('箱数分布:', sorted(Counter(lv['box'] for lv in chosen).items()))
    print('尺寸种类:', len(set((lv['cols'], lv['rows']) for lv in chosen)))
    print('Microban 原序号:', [lv['no'] for lv in chosen])


if __name__ == '__main__':
    main()
