# 后台求解任务：单独起一个 `sokoban_core.exe solve` 子进程，线程里等结果
# 不限时；取消 = 直接 kill 子进程（线程随之退出，结果丢弃）
import json
import subprocess
import threading

CREATE_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class SolverTask:
    def __init__(self, exe_path, grid):
        self.exe = exe_path
        self.grid = list(grid)
        self.result = None      # 求解结果 dict（{"ok","solvable","verified","moves",...}）
        self.done = False
        self.cancelled = False
        self.error = None
        self.proc = subprocess.Popen(
            [self.exe, 'solve'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding='utf-8', creationflags=CREATE_NO_WINDOW)
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        try:
            out, _ = self.proc.communicate(json.dumps({'grid': self.grid}, ensure_ascii=False))
            if not self.cancelled and out:
                self.result = json.loads(out)
        except Exception as e:      # 被 kill 时会走异常分支，属正常
            if not self.cancelled:
                self.error = str(e)
        finally:
            self.done = True

    def cancel(self):
        self.cancelled = True
        try:
            if self.proc.poll() is None:
                self.proc.kill()
        except Exception:
            pass