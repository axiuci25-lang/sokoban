# 用 Rust 求解器批量验证 300 关：能否解出 + 走子序列是否合法通关
# 用法: python verify_levels.py [超时秒数(默认60)] [工作进程数(默认6)]
import glob, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXE = os.path.join(ROOT, 'core', 'target', 'release', 'sokoban_core.exe')
OUT = os.path.join(ROOT, 'tools', 'verify_report.json')


def load_levels():
    lv = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'levels', 'levels_*.json'))):
        j = json.load(open(p, encoding='utf-8'))
        lv += j['levels']
    lv.sort(key=lambda x: x['id'])
    return lv


def solve_one(args):
    lv, timeout = args
    t0 = time.time()
    try:
        req = {'grid': lv['grid'], 'w': 2}   # 与界面一致：加权 A* 权重 2
        r = subprocess.run([EXE, 'solve'], input=json.dumps(req), text=True,
                           capture_output=True, timeout=timeout, encoding='utf-8')
        out = json.loads(r.stdout.strip() or '{}')
    except subprocess.TimeoutExpired:
        return {'id': lv['id'], 'timeout': True, 'ms': int((time.time() - t0) * 1000)}
    except Exception as e:
        return {'id': lv['id'], 'err': str(e)}
    out['id'] = lv['id']
    return out


def main():
    timeout = float(sys.argv[1]) if len(sys.argv) > 1 else 60
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    lv = load_levels()
    print('共', len(lv), '关')
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(solve_one, [(l, timeout) for l in lv]))
    res.sort(key=lambda x: x['id'])
    json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    ok = [r for r in res if r.get('solvable') and r.get('verified')]
    uns = [r for r in res if r.get('ok') and not r.get('solvable')]
    to = [r for r in res if r.get('timeout')]
    bad = [r for r in res if not (r.get('solvable') and r.get('verified')) and not r.get('timeout') and r.get('ok')]
    print(f'总耗时 {time.time()-t0:.1f}s')
    print('解出+校验通过:', len(ok), '/', len(lv))
    print('判定无解:', [(r['id'], r.get('states')) for r in uns])
    print('超时:', [(r['id'], r.get('ms')) for r in to])
    print('异常/未通过校验:', [(r['id'], r.get('err'), r.get('verified')) for r in bad])
    slow = sorted([r for r in res if r.get('ms')], key=lambda x: -x['ms'])[:8]
    print('最慢:', [(r['id'], r.get('ms'), r.get('states')) for r in slow])
    if ok:
        mx = max(ok, key=lambda x: x.get('pushes', 0))
        print('最多推数:', mx['id'], mx.get('pushes'), 'moves', len(mx.get('moves', '')))


if __name__ == '__main__':
    main()