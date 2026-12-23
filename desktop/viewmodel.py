"""《余忆》桌面版 ViewModel 层（状态与持久化管家）。

职责：
- 统一管理剧情进度、多槽位存档、个人档案（结局收藏/已读卡片/旧物）、音量与偏好设置、AI 接口配置；
- 纯 Python 编写，不依赖 PyQt5，既方便阅读修改，也可以脱离图形界面直接运行单元测试。
"""
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / 'game'
if str(GAME / 'python-packages') not in sys.path:
    sys.path.insert(0, str(GAME / 'python-packages'))

import yuyi_core as core
import yuyi_med as med

BOOK = json.loads((GAME / 'book.json').read_text(encoding='utf8'))
MED_KB = json.loads((GAME / 'medical_kb.json').read_text(encoding='utf8'))
INK = '#48382f'
PAPER = '#fff4e9'


class GameViewModel:
    """集中持有桌面版所有界面状态、存档数据与纯逻辑操作。"""

    def __init__(self, state_file: Path):
        self.file = Path(state_file)
        self.saved = None
        self.state = None
        self.auto_time = 0.0
        self.slots = [None, None, None]

        # 播放与界面状态
        self.auto_play = False
        self.paused = False
        self.quiet = False
        self.always_hint = False
        self.show_log = False
        self.large_text = False
        self.bgm_vol = 35
        self.sfx_vol = 55

        # 跨存档永久资料（结局收藏、已解锁医学卡片、旧物档案）
        self.profile = core.default_profile()
        self.api_cfg = {
            'online': False,
            'api_url': 'https://api.openai.com/v1/chat/completions',
            'model': 'gpt-4o-mini',
            'api_key': '',
            'remember': False,
        }
        self.chat_history = []
        self.toast_msg = ''
        self.toast_until = 0.0
        # 信封动画状态: None 或 dict(from_story, phase, progress)
        self.letter_anim = None

        self.help_step = 0
        self.last_line_done = 0.0
        self.load_from_disk()

    def load_from_disk(self):
        """从本机 state.json 恢复存档、设置、结局收藏与可选的本地 API 配置。"""
        try:
            obj = json.loads(self.file.read_text(encoding='utf8'))
            migrated = core.migrate(BOOK, obj.get('state'))
            if migrated is not None:
                self.saved = migrated
            self.quiet = bool(obj.get('quiet', False))
            self.always_hint = bool(obj.get('always_hint', False))
            self.large_text = bool(obj.get('large_text', False))
            if isinstance(obj.get('bgm_vol'), int):
                self.bgm_vol = max(0, min(100, obj['bgm_vol']))
            if isinstance(obj.get('sfx_vol'), int):
                self.sfx_vol = max(0, min(100, obj['sfx_vol']))
            if isinstance(obj.get('profile'), dict):
                self.profile.update(obj['profile'])
            self.auto_time = float(obj.get('auto_time', 0.0) or 0.0)
            if isinstance(obj.get('slots'), list):
                self.slots = [
                    {'state': ms, 'time': float(e.get('time', 0.0) or 0.0)}
                    if (isinstance(e, dict) and (ms := core.migrate(BOOK, e.get('state'))))
                    else None
                    for e in (obj['slots'] + [None, None, None])[:3]
                ]
            if isinstance(obj.get('api_local'), dict):
                self.api_cfg.update(obj['api_local'], remember=True)
        except (ValueError, OSError, KeyError, TypeError):
            pass

    def save_to_disk(self) -> bool:
        """原子写入 state.json，磁盘异常时返回 False 而不崩溃。"""
        if self.state:
            self.saved = self.state
            self.auto_time = time.time()
        payload = dict(
            state=self.saved,
            auto_time=self.auto_time,
            slots=self.slots,
            quiet=self.quiet,
            always_hint=self.always_hint,
            large_text=self.large_text,
            bgm_vol=self.bgm_vol,
            sfx_vol=self.sfx_vol,
            profile=self.profile,
        )
        if self.api_cfg.get('remember'):
            payload['api_local'] = {
                'online': self.api_cfg['online'],
                'api_url': self.api_cfg['api_url'],
                'model': self.api_cfg['model'],
                'api_key': self.api_cfg['api_key'],
            }
        try:
            self.file.parent.mkdir(exist_ok=True, parents=True)
            tmp = self.file.with_suffix('.tmp')
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf8')
            tmp.replace(self.file)
            return True
        except OSError:
            return False

    def current_view(self):
        if not self.state:
            return None
        return core.view(BOOK, self.state, always_hint=self.always_hint, help_step=self.help_step)

    def current_track(self) -> str:
        return BOOK[self.state['at']]['music'] if self.state else 'arrival'

    def check_unlocks(self):
        if not self.state:
            return
        toast = core.update_profile(self.profile, MED_KB, self.state['at'], book=BOOK)
        if toast:
            self.toast_msg = toast
            self.toast_until = time.monotonic() + 2.8

    def save_slot(self, idx: int) -> bool:
        if not self.state or not (0 <= idx < 3):
            return False
        self.slots[idx] = {'state': json.loads(json.dumps(self.state)), 'time': time.time()}
        return self.save_to_disk()

    def load_slot(self, idx: int) -> bool:
        src = self.saved if idx == -1 else (self.slots[idx]['state'] if (0 <= idx < 3 and self.slots[idx]) else None)
        ms = core.migrate(BOOK, src)
        if not ms:
            return False
        self.state = ms
        self.help_step = 0
        self.save_to_disk()
        return True

    def delete_slot(self, idx: int) -> bool:
        if not (0 <= idx < 3):
            return False
        self.slots[idx] = None
        return self.save_to_disk()

    def rewind(self, cp_key: str) -> bool:
        cur_st = self.state or self.saved
        if not cur_st:
            return False
        restored = core.jump_checkpoint(BOOK, cur_st, cp_key)
        if not restored:
            return False
        self.state = restored
        self.help_step = 0
        self.save_to_disk()
        return True
