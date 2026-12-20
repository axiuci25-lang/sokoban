# 关卡数据：读取 levels 目录下每 P 一个的 JSON 文件（levels_p01..p12 + levels_microban），按 id 排序
import glob
import json
import os


class LevelStore:
    def __init__(self, levels_dir):
        self.levels = []
        for path in sorted(glob.glob(os.path.join(levels_dir, 'levels_*.json'))):
            with open(path, encoding='utf-8') as f:
                j = json.load(f)
            for lv in j.get('levels', []):
                self.levels.append(lv)
        self.levels.sort(key=lambda x: x['id'])
        self.by_id = {lv['id']: lv for lv in self.levels}
        if self.levels:
            self.first_id = self.levels[0]['id']
            self.last_id = self.levels[-1]['id']
        else:
            self.first_id = self.last_id = 0

    def __len__(self):
        return len(self.levels)

    def get(self, lid):
        return self.by_id.get(lid)

    def ids(self):
        return [lv['id'] for lv in self.levels]

    def next_id(self, lid):
        """下一关的 id；已是最后一关返回 None"""
        i = self.ids().index(lid) if lid in self.by_id else -1
        if i < 0 or i + 1 >= len(self.levels):
            return None
        return self.levels[i + 1]['id']

    def source_label(self, lid):
        """关卡来源的简短说明（关于/选关里用）"""
        lv = self.by_id.get(lid)
        if not lv:
            return ''
        src = lv.get('source', {})
        if src.get('set') == 'Microban':
            return 'Microban #%s' % src.get('no')
        if 'p' in src:
            return '视频 P%s 第%s关' % (src['p'], src['k'])
        return ''