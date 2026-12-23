"""《余忆》桌面版主舞台 View 层。

职责：
- 按 1280x720 虚拟坐标系绘制标题页、剧情对白、探索热点、3D 拆信动画、历史对白与暂停菜单；
- 响应鼠标点击与快捷键，把状态读写交给 GameViewModel，把声音交给 AudioManager，把弹窗交给 dialogs.py。
"""
import json
from pathlib import Path
import time

from PyQt5.QtCore import QPointF, QRectF, QStandardPaths, QTimer, Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QPainter, QPen, QPixmap, QPolygonF
from PyQt5.QtWidgets import QWidget

from desktop.audio import AudioManager
from desktop.dialogs import ArchivesDialog, MedicalDialog, SavesDialog
from desktop.viewmodel import BOOK, GAME, INK, MED_KB, PAPER, GameViewModel, core

R = QRectF


class Player(QWidget):
    """主舞台窗口：所有画面均按 1280x720 虚拟坐标系绘制，窗口缩放时等比 cover 不拉伸人物。"""

    def __init__(self, audio=True):
        super().__init__()
        self.setWindowTitle('余忆')
        self.resize(1152, 648)
        self.setMinimumSize(640, 360)
        self.setMouseTracking(True)

        self.family = QFontDatabase.applicationFontFamilies(
            QFontDatabase.addApplicationFont(str(GAME / 'song.otf'))
        )[0]
        self.sys_serif = 'STZhongsong'
        if self.sys_serif not in QFontDatabase().families():
            self.sys_serif = 'SimSun'

        state_file = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)) / 'state.json'
        self.vm = GameViewModel(state_file)
        self.audio_mgr = AudioManager(self, GAME, enabled=audio)

        self.auto_timer = QTimer(self)
        self.auto_timer.setSingleShot(True)
        self.auto_timer.timeout.connect(self.on_auto_tick)

        self.anim_timer = QTimer(self)
        self.anim_timer.setInterval(25)
        self.anim_timer.timeout.connect(self.tick_letter_anim)

        self.cache = {}
        self.hits = []
        self.play()

    def start_letter_ceremony(self, from_story=True):
        self.vm.paused = self.vm.show_log = False
        if 'letter_full' not in self.vm.profile.setdefault('archives', []):
            self.vm.profile['archives'].append('letter_full')
            self.vm.save_to_disk()
        self.vm.letter_anim = {'from_story': from_story, 'phase': 'sealed', 'progress': 0.0}
        self.repaint()

    def tick_letter_anim(self):
        anim = self.vm.letter_anim
        if not anim:
            self.anim_timer.stop()
            return
        ph = anim['phase']
        if ph == 'opening':
            anim['progress'] += 0.06
            if anim['progress'] >= 1.0:
                anim['phase'] = 'paper'
                anim['progress'] = 1.0
                self.anim_timer.stop()
        elif ph == 'closing':
            anim['progress'] -= 0.1
            if anim['progress'] <= 0.0:
                from_story = anim['from_story']
                self.vm.letter_anim = None
                self.anim_timer.stop()
                if from_story and self.vm.state:
                    self.vm.state = core.advance(BOOK, self.vm.state, '@finish_letter')
                    self.vm.check_unlocks()
                    self.vm.save_to_disk()
                if self.vm.auto_play:
                    self.schedule_auto()
        self.repaint()

    def pause_auto_timer(self):
        self.auto_timer.stop()

    def stop_auto(self):
        self.vm.auto_play = False
        self.auto_timer.stop()

    def schedule_auto(self):
        self.auto_timer.stop()
        vm = self.vm
        if not vm.auto_play or not vm.state or BOOK[vm.state['at']].get('end'):
            if vm.auto_play:
                self.stop_auto()
            return
        if vm.paused or vm.show_log or vm.letter_anim or not core.can_fast(BOOK, vm.state):
            return
        q = BOOK[vm.state['at']]['lines'][vm.state['idx']]
        ms = max(1400, min(3400, 1100 + len(q.get('text', '')) * 55))
        self.auto_timer.start(ms)

    def on_auto_tick(self):
        vm = self.vm
        if not vm.auto_play or not vm.state or BOOK[vm.state['at']].get('end'):
            self.stop_auto()
            self.repaint()
            return
        if core.can_fast(BOOK, vm.state):
            self.dispatch('next')

    def play(self, fx=None):
        vm = self.vm
        self.audio_mgr.sync(vm.current_track(), vm.bgm_vol, vm.sfx_vol, vm.quiet, fx=fx)

    # ---------- 动作分发中枢（所有点击与按键最终都汇流到这里） ----------
    def dispatch(self, key):
        vm = self.vm
        sound = None
        if key == '@env_open' and vm.letter_anim and vm.letter_anim['phase'] == 'sealed':
            self.play('paper')
            vm.letter_anim['phase'] = 'opening'
            vm.letter_anim['progress'] = 0.0
            self.anim_timer.start()
            return
        elif key == '@env_close' and vm.letter_anim and vm.letter_anim['phase'] == 'paper':
            self.play('paper')
            vm.letter_anim['phase'] = 'closing'
            vm.letter_anim['progress'] = 1.0
            self.anim_timer.start()
            return
        elif key == '@env_cancel' and vm.letter_anim:
            vm.letter_anim = None
            self.anim_timer.stop()
            self.repaint()
            return
        elif key == '@med':
            self.pause_auto_timer()
            vm.paused = False
            vm.toast_msg = ''
            MedicalDialog(self).exec_()
            self.repaint()
            if vm.auto_play:
                self.schedule_auto()
            return
        elif key == '@archives':
            self.pause_auto_timer()
            vm.paused = False
            ArchivesDialog(self, initial_tab=0).exec_()
            self.repaint()
            if vm.auto_play:
                self.schedule_auto()
            return
        elif key == '@rewind':
            self.pause_auto_timer()
            vm.paused = False
            ArchivesDialog(self, initial_tab=1).exec_()
            self.repaint()
            if vm.auto_play:
                self.schedule_auto()
            return
        elif key == '@saves':
            self.pause_auto_timer()
            vm.paused = False
            SavesDialog(self).exec_()
            self.repaint()
            if vm.auto_play:
                self.schedule_auto()
            return
        elif key == '@auto':
            vm.auto_play = not vm.auto_play
            if vm.auto_play:
                self.schedule_auto()
            else:
                self.stop_auto()
            self.repaint()
            return
        elif key == '@fast' and vm.state:
            self.stop_auto()
            nxt, _, t = core.fast_forward(BOOK, vm.state, vm.profile, kb=MED_KB, mode='all')
            vm.state = nxt
            if t:
                vm.toast_msg = t
                vm.toast_until = time.monotonic() + 2.8
            vm.help_step = 0
            vm.save_to_disk()
            self.play()
            self.repaint()
            return
        elif key == '@menu':
            if vm.show_log:
                vm.show_log = False
            else:
                vm.paused = not vm.paused
        elif key == '@log':
            vm.show_log = True
        elif key == '@log_close':
            vm.show_log = False
        elif key == '@hint_mode':
            vm.always_hint = not vm.always_hint
        elif key == '@font':
            vm.large_text = not vm.large_text
        elif key == '@bgm-':
            vm.quiet = False
            vm.bgm_vol = max(0, vm.bgm_vol - 10)
        elif key == '@bgm+':
            vm.quiet = False
            vm.bgm_vol = min(100, vm.bgm_vol + 10)
        elif key == '@sfx-':
            vm.quiet = False
            vm.sfx_vol = max(0, vm.sfx_vol - 10)
            sound = 'tap'
        elif key == '@sfx+':
            vm.quiet = False
            vm.sfx_vol = min(100, vm.sfx_vol + 10)
            sound = 'tap'
        elif key == '@help':
            vm.help_step += 1
        elif key == '@new':
            vm.state = core.start()
            vm.help_step = 0
            vm.paused = vm.show_log = False
            vm.check_unlocks()
        elif key == '@exit':
            return self.close()
        elif key == '@resume':
            vm.state = json.loads(json.dumps(vm.saved)) if vm.saved else core.start()
            vm.help_step = 0
            vm.paused = vm.show_log = False
            vm.check_unlocks()
        elif key == '@title':
            vm.state = None
            vm.paused = vm.show_log = False
            vm.help_step = 0
        elif key == '@mute':
            vm.quiet = not vm.quiet
            if not vm.quiet and vm.bgm_vol <= 0 and vm.sfx_vol <= 0:
                vm.bgm_vol, vm.sfx_vol = 35, 55
        elif key == '@screen':
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
        elif vm.state:
            if vm.state['at'] == 'A' and key == 'read':
                self.play('paper')
                self.start_letter_ceremony(from_story=True)
                return
            if (vm.paused or vm.show_log) and key != 'skip':
                return
            vm.toast_msg = ''
            vm.paused = vm.show_log = False
            v = vm.current_view()
            if v['line'] is None and key != 'skip' and (time.monotonic() - vm.last_line_done) < 0.22:
                return
            if v['line'] is not None and key == 'next' and vm.state['idx'] + 1 >= len(BOOK[vm.state['at']]['lines']):
                vm.last_line_done = time.monotonic()
            chosen_sfx = next((o['sfx'] for o in v['options'] if o['id'] == key), None)
            next_state = core.advance(BOOK, vm.state, key, profile=vm.profile)
            sound = core.step_sfx(BOOK, vm.state, next_state, chosen_sfx)
            if next_state['at'] != vm.state['at'] or next_state['idx'] != vm.state['idx']:
                vm.help_step = 0
            vm.state = next_state
            vm.check_unlocks()
            if BOOK[vm.state['at']].get('end'):
                self.stop_auto()
            elif not core.can_fast(BOOK, vm.state):
                self.pause_auto_timer()
        vm.save_to_disk()
        self.play(sound)
        self.repaint()
        if vm.auto_play:
            self.schedule_auto()

    # ---------- 基础绘图原语 ----------
    def pixmap(self, path):
        if path not in self.cache:
            if len(self.cache) > 22:
                self.cache.clear()
            self.cache[path] = QPixmap(str(GAME / path))
        return self.cache[path]

    def image(self, path, x, y, width, height=0, center=False):
        im = self.pixmap(path)
        h = height or im.height() * width / im.width()
        box = R(x - width / 2, y - h / 2, width, h) if center else R(x, y, width, h)
        self.p.drawPixmap(box, im, R(im.rect()))
        return box

    def cover_image(self, path, w=1280, h=720):
        im = self.pixmap(path)
        iw, ih = im.width(), im.height()
        sc = max(w / iw, h / ih)
        dw, dh = iw * sc, ih * sc
        box = R((w - dw) / 2, (h - dh) / 2, dw, dh)
        self.p.drawPixmap(box, im, R(im.rect()))

    def panel(self, box, radius=18, color=PAPER):
        self.p.setPen(QPen(QColor(INK), 1.6))
        self.p.setBrush(QColor(color))
        self.p.drawRoundedRect(box, radius, radius)

    def text(self, t, x, y, w, h, size, color=INK, center=False, use_sys_font=False, strike=False):
        font = QFont(self.sys_serif if use_sys_font else self.family)
        font.setPixelSize(size)
        font.setStrikeOut(strike)
        self.p.setFont(font)
        self.p.setPen(QColor(color))
        flags = Qt.AlignCenter if center else Qt.AlignLeft | Qt.AlignVCenter
        self.p.drawText(R(x, y, w, h), flags | Qt.TextWrapAnywhere, t)

    def button(self, t, key, x, y, w=270, h=52, size=24, badge=0, use_sys_font=False):
        box = R(x, y, w, h)
        self.panel(box, min(18, h * .4))
        self.text(t, x, y, w, h, size, INK if key else '#ad9d91', True, use_sys_font=use_sys_font)
        if badge > 0:
            self.p.setPen(QPen(QColor(PAPER), 1.5))
            self.p.setBrush(QColor('#965b44'))
            self.p.drawEllipse(R(x + w - 16, y + 6, 9, 9))
        if key:
            self.hits.append((box, key))

    # ---------- 舞台分模块绘制 ----------
    def title(self):
        unread = core.unread_count(self.vm.profile)
        self.text('余 忆', 138, 68, 400, 145, 104)
        self.text('六楼  ·  二单元  ·  602', 145, 218, 460, 40, 23)
        self.text('三年没回家，门上的钥匙与她想亲口说的话', 145, 256, 520, 36, 20, '#6b5344')
        items = [
            ('开始游戏', '@new', 0, True),
            ('继续游戏', '@resume' if self.vm.saved else None, 0, True),
            ('医学知识', '@med', unread, True),
            ('回忆档案', '@archives', 0, True),
            ('设置与说明', '@menu', 0, True),
            ('退出', '@exit', 0, True),
        ]
        for i, (t, k, b, sysf) in enumerate(items):
            self.button(t, k, 145, 304 + i * 58, 270, 48, 23, badge=b, use_sys_font=sysf)

    def dialogue(self, q):
        self.hits.append((R(0, 0, 1280, 720), 'next'))
        self.image('art/ui/dialogue.png', 112, 558, 1056, 142)
        x = 155
        if q['face']:
            self.image('art/faces/' + q['face'] + '.png', 130, 537, 154, 154)
            x = 299
        rsize = 25 if self.vm.large_text else 23
        tsize = 31 if self.vm.large_text else 28
        if q['role']:
            self.text(q['role'], x, 567, 300, 34, rsize, '#90563c')
        self.text(q['text'], x, 600 if q['role'] else 577, 1100 - x, 85 if q['role'] else 100, tsize)
        self.text('▼', 1110, 630, 38, 42, 25)

    def choices(self, v):
        opts = v['options']
        if v['end']:
            self.p.fillRect(R(-5000, -5000, 10000, 10000), QColor(255, 242, 229, 211))
            self.text(v['hint'], 0, 136, 1280, 100, 56, center=True)
            self.text('余 忆    ·    完', 0, 244, 1280, 62, 24, center=True)
            self.button('回看关键选择', '@rewind', 440, 356, 400, 48, 22, use_sys_font=True)
            self.button(f"回忆档案（结局收藏 {len(self.vm.profile.get('collection', []))}/4）", '@archives', 440, 416, 400, 48, 21, use_sys_font=True)
            self.button('查看医学知识', '@med', 440, 476, 400, 48, 21, use_sys_font=True)
            self.button('回到标题', '@title', 440, 536, 400, 48, 22)
            return
        banner = v.get('banner', '')
        if banner:
            bsize = 24 if self.vm.large_text else 21
            w = min(840, max(240, len(banner) * (bsize + 1) + 56))
            h = 76 if len(banner) > 34 else 50
            self.panel(R(600 - w / 2, 12, w, h))
            self.text(banner, 618 - w / 2, 12, w - 36, h, bsize, center=True)
        labels = [o for o in opts if not o['x']]
        mixed = len(opts) > len(labels)
        for o in opts:
            if not o['x']:
                continue
            x = 640 + (o['x'] - 50) * 12.8 * self.zoom
            y = 360 + (o['y'] - 50) * 7.2 * self.zoom
            if self.vm.state and self.vm.state['at'] == 'A' and o['id'] == 'read':
                box = R(x - 78, y - 54, 156, 108)
                self.panel(box, 14, '#fff6e8cc')
                self.text('展开信纸', x - 78, y - 54, 156, 108, 22, '#5a3e2e', True)
                self.hits.append((box, o['id']))
                continue
            if o['icon'] != 'hidden':
                self.image('art/ui/' + o['icon'] + '.png', x, y, 67, 67, True)
            hw = o['w'] * 12.8 * self.zoom if o.get('w') else 88
            hh = o['h'] * 7.2 * self.zoom if o.get('h') else 100
            self.hits.append((R(x - hw / 2, y - hh / 2, hw, hh), o['id']))
        for i, o in enumerate(labels):
            w = 400 if mixed else 560
            y = 626 if mixed else 430 - len(labels) * 36 + i * 72
            self.button(o['label'], o['id'], 640 - w / 2, y, w)

    def draw_letter_ceremony(self):
        self.hits = []
        self.p.fillRect(R(-5000, -5000, 10000, 10000), QColor(36, 25, 17, 158))
        anim = self.vm.letter_anim
        ph = anim['phase']
        prog = max(0.0, min(1.0, anim['progress']))
        lc = core.LETTER_CONTENT

        if ph in ('sealed', 'opening'):
            ex, ey, ew, eh = 405, 225, 470, 275
            if ph == 'opening':
                rise = 135 * prog
                self.panel(R(ex + 32, ey + 24 - rise, ew - 64, 220), 6, '#fffbf0')
            self.panel(R(ex, ey, ew, eh), 10, '#e6cba8')
            self.panel(R(ex + ew - 80, ey + 24, 54, 64), 4, '#f9f1e4')
            self.text('旧邮票', ex + ew - 80, ey + 24, 54, 64, 14, '#7c5b43', True, use_sys_font=True)
            self.text(lc['envelope_to'], ex + 36, ey + 92, 320, 44, 30, INK)
            self.text(lc['envelope_addr'], ex + 36, ey + 150, 380, 32, 16, '#6e6258', use_sys_font=True)
            flap_tip_y = ey + 135 * (1.0 - 2.0 * prog)
            poly = QPolygonF([QPointF(ex, ey), QPointF(ex + ew, ey), QPointF(ex + ew / 2, flap_tip_y)])
            self.p.setPen(QPen(QColor('#856548'), 1.8))
            self.p.setBrush(QColor('#d9b88f'))
            self.p.drawPolygon(poly)

            tip = '正在抽出信纸……' if ph == 'opening' else '轻触信封封口，展开妈妈写的信'
            self.panel(R(440, 526, 400, 44), 16, '#fff6ea')
            self.text(tip, 440, 526, 400, 44, 19, INK, True, use_sys_font=True)
            if ph == 'sealed':
                self.hits.append((R(ex, ey, ew, eh), '@env_open'))
                if not anim['from_story']:
                    self.button('返回', '@env_cancel', 550, 584, 180, 44, 20, use_sys_font=True)
            return

        scale_y = prog if ph == 'closing' else 1.0
        self.p.save()
        self.p.translate(640, 360)
        self.p.scale(1.0, max(0.2, scale_y))
        self.p.translate(-640, -360)

        px, py, pw, ph_box = 230, 36, 820, 648
        self.panel(R(px, py, pw, ph_box), 14, '#fffbf2')
        self.p.setPen(QPen(QColor('#eadbc8'), 1.0))
        for ly in range(py + 76, py + ph_box - 74, 32):
            self.p.drawLine(px + 34, ly, px + pw - 34, ly)

        self.text('小满', px + 42, py + 42, 60, 32, 19, '#9b8877', strike=True)
        self.text('周小满', px + 102, py + 42, 80, 32, 19, '#9b8877', strike=True)
        self.text(lc['salutation'], px + 186, py + 40, 120, 34, 22, INK)

        fsize = 20 if self.vm.large_text else 18
        lf = QFont(self.sys_serif)
        lf.setPixelSize(fsize)
        fm = QFontMetricsF(lf)
        cy = py + 80
        for para in lc['paragraphs']:
            txt = '　　' + para
            h = max(32.0, fm.boundingRect(R(0, 0, pw - 80, 300), Qt.TextWordWrap, txt).height() + 8.0)
            self.text(txt, px + 40, cy, pw - 80, h, fsize, INK, use_sys_font=True)
            cy += h + 6

        sx = px + pw - 210
        sy = min(cy + 8, py + ph_box - 118)
        self.text(lc['sign_mom'], sx, sy, 40, 34, 22, INK)
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(QColor(38, 78, 134, 210))
        self.p.drawEllipse(R(sx + 18, sy + 30, 7, 7))
        self.text(lc['sign_name'], sx + 54, sy, 110, 34, 22, INK)
        self.p.restore()

        if ph == 'paper':
            lbl = '把信轻轻铺平（继续剧情）' if anim['from_story'] else '折好收起'
            self.button(lbl, '@env_close', 470, py + ph_box - 58, 340, 44, 20, use_sys_font=True)

    def history_panel(self):
        self.hits = []
        self.p.fillRect(R(-5000, -5000, 10000, 10000), QColor(37, 25, 16, 118))
        self.panel(R(180, 52, 920, 616), 26)
        self.text('最近对白', 180, 68, 920, 48, 34, center=True)
        entries = (self.vm.state.get('log', []) if self.vm.state else [])[-8:]
        lsize = 25 if self.vm.large_text else 22
        if not entries:
            self.text('暂无已读对白。', 230, 280, 820, 48, 24, '#7a6556', True)
        else:
            y = 128
            for item in entries:
                role = item.get('role', '')
                txt = item.get('text', '')
                label = (role + '：' + txt) if role else txt
                h = 58 if len(label) > 32 else 40
                if y + h > 588:
                    break
                self.text(label, 224, y, 832, h, lsize, '#6b3f2b' if role else INK)
                y += h + 10
        self.button('返回', '@log_close', 480, 600, 320, 48, 23)

    def menu(self, v):
        vm = self.vm
        self.hits = []
        self.p.fillRect(R(-5000, -5000, 10000, 10000), QColor(37, 25, 16, 108))
        self.panel(R(250, 42, 780, 636), 26)
        self.text('设置与说明', 0, 56, 1280, 46, 34, center=True)
        self.text('原创剧本：姚诗语 ｜ 程序：占德龄 ｜ 美术：杜紫云（部分 AI 辅助，故事虚构，不能用于诊断）', 0, 104, 1280, 30, 17, center=True, use_sys_font=True)

        bv = 0 if vm.quiet else vm.bgm_vol
        sv = 0 if vm.quiet else vm.sfx_vol

        self.text('配乐音量', 330, 152, 115, 44, 22)
        self.button('－', '@bgm-', 452, 152, 62, 44, 24)
        self.text(f'{bv}%' if bv > 0 else '关', 518, 152, 86, 44, 22, center=True)
        self.button('＋', '@bgm+', 608, 152, 62, 44, 24)
        self.button('全部静音：开' if vm.quiet else '全部静音：关', '@mute', 694, 152, 256, 44, 21)

        self.text('动作声音', 330, 208, 115, 44, 22)
        self.button('－', '@sfx-', 452, 208, 62, 44, 24)
        self.text(f'{sv}%' if sv > 0 else '关', 518, 208, 86, 44, 22, center=True)
        self.button('＋', '@sfx+', 608, 208, 62, 44, 24)
        self.button('对白字号：大字' if vm.large_text else '对白字号：标准', '@font', 694, 208, 256, 44, 21)

        self.button('探索提示：一直打开' if vm.always_hint else '探索提示：按需查看', '@hint_mode', 330, 266, 340, 44, 21)
        self.button('切换全屏', '@screen', 694, 266, 256, 44, 21)

        self.button('医学知识与 AI 助手', '@med', 330, 324, 300, 44, 21, badge=core.unread_count(vm.profile), use_sys_font=True)
        self.button('存档与读档', '@saves', 650, 324, 300, 44, 21, use_sys_font=True)

        y = 382
        self.button(f"回忆档案 {len(vm.profile.get('collection', []))}/4", '@archives', 330, y, 300, 44, 21, use_sys_font=True)
        self.button('抉择回溯', '@rewind', 650, y, 300, 44, 21, use_sys_font=True)
        y += 56
        if v:
            self.button('最近对白', '@log', 330, y, 300, 44, 21)
            if v['skip']:
                self.button('略过这段', 'skip', 650, y, 300, 44, 21)
            elif core.can_fast(BOOK, vm.state):
                self.button('对白快进', '@fast', 650, y, 300, 44, 21, use_sys_font=True)
            else:
                self.button('回到标题', '@title', 650, y, 300, 44, 21)
            y += 56
            self.button('从头开始', '@new', 330, y, 300, 44, 21)
            self.button('回到标题', '@title', 650, y, 300, 44, 21)
            y += 56
        self.button('返回游戏', '@menu', 330, y, 620, 46, 22)

    def paintEvent(self, event):
        vm = self.vm
        self.p = QPainter(self)
        self.p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.hits = []
        v = vm.current_view()
        scale = min(self.width() / 1280, self.height() / 720)
        self.p.translate((self.width() - 1280 * scale) / 2, (self.height() - 720 * scale) / 2)
        self.p.scale(scale, scale)
        self.transformUI = self.p.worldTransform().inverted()[0]
        self.zoom = max(self.width() / 1280, self.height() / 720) / scale
        self.p.save()
        self.p.translate(640, 360)
        self.p.scale(self.zoom, self.zoom)
        self.p.translate(-640, -360)
        self.cover_image(v['bg'] if v else 'art/bg/cover.png', 1280, 720)
        self.p.restore()
        unread = core.unread_count(vm.profile)
        if v:
            for k, x, y, w in v['layer']:
                self.image('art/' + k + '.png', 640 + (x - 50) * 12.8 * self.zoom, 360 + (y - 50) * 7.2 * self.zoom, 12.8 * w * self.zoom, center=True)
            if v['line']:
                self.dialogue(v['line'])
                if core.can_fast(BOOK, vm.state):
                    self.button('自动中' if vm.auto_play else '自动', '@auto', 944, 520, 68, 30, 15, use_sys_font=True)
                    self.button('快进', '@fast', 1018, 520, 66, 30, 15, use_sys_font=True)
                    self.button('存读档', '@saves', 1090, 520, 78, 30, 15, use_sys_font=True)
            else:
                self.choices(v)
                if not v['end']:
                    self.button('提示', '@help', 972, 13, 74, 44, 20)
            self.button('医学知识', '@med', 1054, 13, 108, 44, 19, badge=unread, use_sys_font=True)
            self.button('菜单', '@menu', 1170, 13, 87, 44, 20)
            if vm.toast_msg and time.monotonic() < vm.toast_until:
                tw = min(380, max(200, len(vm.toast_msg) * 16 + 28))
                tbox = R(1257 - tw, 64, tw, 34)
                self.p.setPen(QPen(QColor('#967b66'), 1.2))
                self.p.setBrush(QColor(255, 246, 235, 238))
                self.p.drawRoundedRect(tbox, 12, 12)
                self.text(vm.toast_msg, 1270 - tw, 64, tw - 24, 34, 15, '#5c4536', use_sys_font=True)
                self.hits.append((tbox, '@med'))
        else:
            self.title()
        self.p.fillRect(R(12, 11, 128, 32), QColor(255, 246, 233, 213))
        self.text('部分 AI 生成', 12, 11, 128, 32, 17, center=True)
        if vm.letter_anim:
            self.draw_letter_ceremony()
        elif vm.show_log:
            self.history_panel()
        elif vm.paused:
            self.menu(v)
        self.p.end()

    # ---------- 鼠标与键盘输入映射 ----------
    def hit(self, e):
        p = self.transformUI.map(QPointF(e.x(), e.y()))
        return next((k for box, k in reversed(self.hits) if box.contains(p)), None)

    def mouseMoveEvent(self, e):
        self.setCursor(Qt.PointingHandCursor if self.hit(e) else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        k = self.hit(e)
        if e.button() == Qt.LeftButton and k:
            self.dispatch(k)

    def keyPressEvent(self, e):
        if e.isAutoRepeat():
            return
        vm = self.vm
        if vm.letter_anim:
            if e.key() == Qt.Key_Escape and not vm.letter_anim['from_story']:
                self.dispatch('@env_cancel')
            return
        if e.key() == Qt.Key_Escape:
            self.dispatch('@log_close' if vm.show_log else '@menu')
        elif e.key() == Qt.Key_F11:
            self.dispatch('@screen')
        elif e.key() in (Qt.Key_Return, Qt.Key_Space) and not vm.paused and not vm.show_log and vm.state:
            v = vm.current_view()
            if v and v['line'] is not None:
                self.dispatch('next')
        elif not vm.paused and not vm.show_log:
            if e.key() == Qt.Key_M:
                self.dispatch('@med')
            elif e.key() == Qt.Key_H:
                self.dispatch('@archives')
            elif e.key() == Qt.Key_S:
                self.dispatch('@saves')
            elif vm.state and e.key() == Qt.Key_L:
                self.dispatch('@log')
            elif vm.state and e.key() == Qt.Key_A and core.can_fast(BOOK, vm.state):
                self.dispatch('@auto')
            elif vm.state and e.key() == Qt.Key_F and core.can_fast(BOOK, vm.state):
                self.dispatch('@fast')
