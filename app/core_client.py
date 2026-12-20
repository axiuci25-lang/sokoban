# Rust 核心（sokoban_core.exe）的客户端
# serve 模式：子进程常驻，逐行 JSON 请求/应答，维护当前对局的棋盘状态
import json
import os
import subprocess

# Windows 下隐藏子进程的控制台窗口
CREATE_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class CoreError(Exception):
    pass


class CoreClient:
    def __init__(self, exe_path):
        self.exe = exe_path
        self.proc = None
        self._start()

    def _start(self):
        self.proc = subprocess.Popen(
            [self.exe, 'serve'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding='utf-8', bufsize=1,
            cwd=os.path.dirname(self.exe), creationflags=CREATE_NO_WINDOW)

    def close(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(json.dumps({'cmd': 'quit'}) + '\n')
                self.proc.stdin.flush()
                self.proc.wait(timeout=1)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass

    def call(self, obj):
        if self.proc.poll() is not None:      # 子进程意外退出，重启一次
            self._start()
        try:
            self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + '\n')
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        except Exception as e:
            raise CoreError('与核心通信失败: %s' % e)
        if not line:
            raise CoreError('核心无响应')
        res = json.loads(line)
        if not res.get('ok'):
            raise CoreError(res.get('err', '核心返回错误'))
        return res

    # ---- 便捷封装 ----
    def new(self, grid, moves=0, pushes=0):
        return self.call({'cmd': 'new', 'grid': list(grid), 'moves': int(moves), 'pushes': int(pushes)})

    def move(self, d):
        return self.call({'cmd': 'move', 'dir': d})

    def undo(self):
        return self.call({'cmd': 'undo'})

    def redo(self):
        return self.call({'cmd': 'redo'})

    def restart(self):
        return self.call({'cmd': 'restart'})

    def state(self):
        return self.call({'cmd': 'state'})