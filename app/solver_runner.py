# 后台求解任务：同时起两个 `sokoban_core.exe solve` 子进程（不同权重 w 的加权 A*），
# 谁先出结果用谁；不限时；取消 = 全部 kill。
import json
import subprocess
import threading

CREATE_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

# 两个权重互补：w=2 对大多数关最快（且解较短），w=6 在个别对称/大状态空间关更快
DEFAULT_WEIGHTS = (2, 6)


class SolverTask:
    def __init__(self, exe_path, grid, weights=DEFAULT_WEIGHTS):
        self.exe = exe_path
        self.grid = list(grid)
        self.result = None      # 求解结果 dict（{"ok","solvable","verified","moves",...}）
        self.done = False
        self.cancelled = False
        self.error = None
        self._lock = threading.Lock()
        self._remaining = len(weights)
        self._procs = []
        for w in weights:
            p = subprocess.Popen(
                [self.exe, 'solve'],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, encoding='utf-8', creationflags=CREATE_NO_WINDOW)
            self._procs.append(p)
            t = threading.Thread(target=self._run, args=(p, w), daemon=True)
            t.start()

    def _run(self, p, w):
        try:
            out, _ = p.communicate(json.dumps({'grid': self.grid, 'w': w}, ensure_ascii=False))
            if not self.cancelled and out:
                res = json.loads(out)
                with self._lock:
                    if self.result is None:
                        self.result = res
                        self.done = True
                if self.result is res:
                    self._kill_others(except_p=p)
        except Exception as e:      # 被 kill 时会走异常分支，属正常
            if not self.cancelled:
                with self._lock:
                    if self.error is None:
                        self.error = str(e)
        finally:
            with self._lock:
                self._remaining -= 1
                if self._remaining <= 0:
                    self.done = True

    def _kill_others(self, except_p=None):
        for p in self._procs:
            if p is except_p:
                continue
            try:
                if p.poll() is None:
                    p.kill()
            except Exception:
                pass

    def cancel(self):
        self.cancelled = True
        self._kill_others()
        self.done = True