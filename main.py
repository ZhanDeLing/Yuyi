"""《余忆》桌面版通用入口。
支持任意电脑 / 学校机房零报错运行：
1. 若本机 Python 已装 PyQt5，直接启动原生 PyQt5 桌面窗口；
2. 若学校机房没装 PyQt5（且不能联网装包），自动无缝回退：用 Python 标准库启动本机离线游戏服务并用浏览器全屏打开，绝不报错退出！
"""
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
GAME = ROOT / 'game'
sys.path.insert(0, str(GAME / 'python-packages'))
import yuyi_core as core
import yuyi_med as med


def _launch_browser_fallback():
    """零第三方依赖兜底模式：学校机房没装 PyQt5 时，复用 phone.py 的本地服务并用固定端口打开浏览器（保留本地存档）。"""
    import webbrowser
    import phone as phone_srv

    html = ROOT / 'index.html'
    if not html.is_file():
        html = ROOT / 'mobile' / '余忆-手机横屏版.html'
    if not html.is_file():
        print('正在从本地模板生成离线游戏页面，请稍候……', flush=True)
        import subprocess
        subprocess.run([sys.executable, str(ROOT / 'mobile' / 'rebuild.py')], check=True)

    preferred_port = 18026
    server = phone_srv.create_server('127.0.0.1', preferred_port, html_path=html, quiet=True)
    port = server.server_address[1]
    url = f'http://127.0.0.1:{port}/'
    print('==================================================', flush=True)
    print('  《余忆》已启动（零依赖本地浏览器桌面模式）', flush=True)
    print('==================================================', flush=True)
    if port != preferred_port:
        print(f'提示：固定端口 {preferred_port} 已被占用，已临时切换至端口 {port}（浏览器本地存档按端口隔离）。', flush=True)
    opened = webbrowser.open(url)
    if opened:
        print(f'已自动打开浏览器：{url}', flush=True)
        print('按 F11 可全屏；如未弹出请手动复制上方网址到浏览器。关闭本窗口即可退出游戏。', flush=True)
    else:
        print(f'未能自动拉起浏览器，请手动在浏览器地址栏打开：{url}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


try:
    from PyQt5.QtCore import Qt, QRectF, QPointF, QUrl, QStandardPaths, QTimer, QThread, pyqtSignal
    from PyQt5.QtGui import QPainter, QColor, QPen, QFont, QFontDatabase, QFontMetricsF, QPixmap, QPolygonF
    from PyQt5.QtWidgets import (
        QApplication, QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel,
        QPushButton, QListWidget, QListWidgetItem, QTextBrowser, QLineEdit,
        QCheckBox, QFormLayout, QTabWidget, QScrollArea, QFrame, QMessageBox
    )
    from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent, QMediaPlaylist
except ImportError:
    if __name__ == '__main__':
        _launch_browser_fallback()
        sys.exit(0)
    raise

BOOK = json.loads((GAME / 'book.json').read_text(encoding='utf8'))
MED_KB = json.loads((GAME / 'medical_kb.json').read_text(encoding='utf8'))
INK = '#48382f'
PAPER = '#fff4e9'
R = QRectF


# ============================================================================
# 一、 异步提问线程与独立弹窗（医学知识与 AI 助手、回忆档案）
# ============================================================================

class AskWorker(QThread):
    """后台线程：发在线 API 请求时不卡住主窗口画面，完成后通过 done 信号回传结果。"""
    done = pyqtSignal(str, dict)

    def __init__(self, query, card_id, api_cfg):
        super().__init__()
        self.query = query
        self.card_id = card_id
        self.api_cfg = dict(api_cfg)

    def run(self):
        res = med.ask_assistant(MED_KB, self.query, current_card_id=self.card_id, api_cfg=self.api_cfg)
        self.done.emit(self.query, res)


class MedicalDialog(QDialog):
    """「医学知识与照护助手」独立弹窗：左栏 8 张卡片，右栏科普正文 + 推荐问题 + 离线/在线双模问答。"""
    def __init__(self, player, initial_card=None):
        super().__init__(player)
        self.player = player
        self.setWindowTitle('余忆 · 医学知识与照护助手')
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint)
        self.setMinimumSize(940, 620)
        self.resize(1040, 680)
        self.setStyleSheet("""
            QDialog { background: #fff7ee; color: #3d2d23; font-family: "SimSun", "Songti SC", "Microsoft YaHei", serif; font-size: 15px; }
            QPushButton { background: #fff4e6; border: 1.5px solid #785f4e; border-radius: 10px; padding: 6px 14px; color: #463226; font-size: 14px; }
            QPushButton:hover { background: #604737; color: #fff8ee; }
            QListWidget { background: #fbf0e3; border: 1.5px solid #dfcbbc; border-radius: 10px; padding: 6px; font-size: 14px; }
            QListWidget::item { padding: 8px; border-radius: 8px; margin-bottom: 4px; }
            QListWidget::item:selected { background: #604737; color: #fff8ee; }
            QTextBrowser { background: #fffdf9; border: 1.4px solid #e2d0bd; border-radius: 12px; padding: 10px; font-size: 15px; line-height: 1.6; }
            QLineEdit { background: #ffffff; border: 1.4px solid #8c7360; border-radius: 9px; padding: 6px 10px; font-size: 14px; }
        """)
        self.worker = None
        self.cur_card_id = initial_card or 'MK01'
        unlocked = self.player.profile.get('unlocked_cards', [])
        if not initial_card and unlocked:
            unread = [cid for cid in unlocked if cid not in self.player.profile.get('read_cards', [])]
            self.cur_card_id = unread[0] if unread else unlocked[-1]

        root = QVBoxLayout(self)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)

        # Tab 1: 知识卡片与问答
        tab_main = QWidget()
        hbox = QHBoxLayout(tab_main)
        self.card_list = QListWidget()
        self.card_list.setFixedWidth(250)
        self.card_list.currentRowChanged.connect(self.on_select_row)
        hbox.addWidget(self.card_list)

        right = QVBoxLayout()
        self.card_view = QTextBrowser()
        self.card_view.setMinimumHeight(270)
        right.addWidget(self.card_view, stretch=3)

        self.q_wrap = QVBoxLayout()
        self.q_wrap.setSpacing(6)
        right.addLayout(self.q_wrap)

        self.chat_view = QTextBrowser()
        self.chat_view.setPlaceholderText('点击上方推荐问题，或在下方输入你的疑问（默认使用离线权威医学知识库检索，无需联网）。')
        right.addWidget(self.chat_view, stretch=2)

        ask_bar = QHBoxLayout()
        self.inp_q = QLineEdit()
        self.inp_q.setPlaceholderText('输入问题，如：为什么会反复问同一句话？母亲患病一定会遗传吗？')
        self.inp_q.returnPressed.connect(self.on_send)
        self.btn_send = QPushButton('提问')
        self.btn_send.clicked.connect(self.on_send)
        ask_bar.addWidget(self.inp_q, stretch=1)
        ask_bar.addWidget(self.btn_send)
        right.addLayout(ask_bar)
        hbox.addLayout(right, stretch=1)
        self.tabs.addTab(tab_main, '医学知识卡片与问答')

        # Tab 2: 离线 / 在线接口配置
        tab_cfg = QWidget()
        cfg_v = QVBoxLayout(tab_cfg)
        info = QLabel(
            '1. 离线模式（默认推荐）：100% 使用本地内置权威医学知识库（WHO / NIA / CDC / Alzheimer\'s Association / NICE NG97），零网络可用。\n'
            '2. 在线模式（可选）：仅使用你自行填写的个人兼容 API。提问时会将问题、相关科普卡片和凭据发往你填写的服务地址（请勿输入个人病历）；断网自动回退离线知识库。\n'
            '3. DeepSeek 示例：接口地址填 https://api.deepseek.com/v1/chat/completions（或填 https://api.deepseek.com 自动补全），模型名称填 deepseek-chat。'
        )
        info.setWordWrap(True)
        cfg_v.addWidget(info)

        preset_row = QHBoxLayout()
        for pname, purl, pmodel in [
            ('一键填 DeepSeek', 'https://api.deepseek.com/v1/chat/completions', 'deepseek-chat'),
            ('一键填 通义千问', 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions', 'qwen-plus'),
            ('一键填 智谱 GLM', 'https://open.bigmodel.cn/api/paas/v4/chat/completions', 'glm-4-flash'),
            ('一键填 Kimi', 'https://api.moonshot.cn/v1/chat/completions', 'moonshot-v1-8k'),
        ]:
            pb = QPushButton(pname)
            pb.clicked.connect(lambda _, u=purl, m=pmodel: (self.inp_url.setText(u), self.inp_model.setText(m), self.chk_online.setChecked(True)))
            preset_row.addWidget(pb)
        cfg_v.addLayout(preset_row)

        form = QFormLayout()
        self.chk_online = QCheckBox('启用在线 AI 模式（需填写下方个人 API Key）')
        self.chk_online.setChecked(bool(self.player.api_cfg.get('online')))
        self.inp_url = QLineEdit(self.player.api_cfg.get('api_url', 'https://api.openai.com/v1/chat/completions'))
        self.inp_model = QLineEdit(self.player.api_cfg.get('model', 'gpt-4o-mini'))
        self.inp_key = QLineEdit(self.player.api_cfg.get('api_key', ''))
        self.inp_key.setEchoMode(QLineEdit.Password)
        self.inp_key.setPlaceholderText('填写你自己的 API Key（掩码保护）')
        self.chk_remember = QCheckBox('仅在本机配置中记住接口参数（不勾选则退出程序即清除）')
        self.chk_remember.setChecked(bool(self.player.api_cfg.get('remember')))
        form.addRow('运行模式：', self.chk_online)
        form.addRow('接口地址：', self.inp_url)
        form.addRow('模型名称：', self.inp_model)
        form.addRow('API Key：', self.inp_key)
        form.addRow('本机保存：', self.chk_remember)
        cfg_v.addLayout(form)

        cfg_btns = QHBoxLayout()
        btn_save_cfg = QPushButton('应用接口设置')
        btn_save_cfg.clicked.connect(self.save_cfg)
        btn_clr_cfg = QPushButton('一键清除本机 Key')
        btn_clr_cfg.clicked.connect(self.clear_cfg)
        cfg_btns.addWidget(btn_save_cfg)
        cfg_btns.addWidget(btn_clr_cfg)
        cfg_v.addLayout(cfg_btns)
        cfg_v.addStretch(1)
        self.tabs.addTab(tab_cfg, '离线 / 在线接口设置')

        btn_close = QPushButton('返回游戏')
        btn_close.clicked.connect(self.accept)
        root.addWidget(btn_close)

        self.refresh_list()
        self.render_chat()

    def save_cfg(self):
        self.player.api_cfg.update(
            online=self.chk_online.isChecked(),
            api_url=self.inp_url.text().strip() or 'https://api.openai.com/v1/chat/completions',
            model=self.inp_model.text().strip() or 'gpt-4o-mini',
            api_key=self.inp_key.text().strip(),
            remember=self.chk_remember.isChecked(),
        )
        self.player.store()
        self.tabs.setCurrentIndex(0)

    def clear_cfg(self):
        self.chk_online.setChecked(False)
        self.inp_key.clear()
        self.chk_remember.setChecked(False)
        self.save_cfg()

    def refresh_list(self):
        self.card_list.blockSignals(True)
        self.card_list.clear()
        unlocked = self.player.profile.get('unlocked_cards', [])
        read_set = set(self.player.profile.get('read_cards', []))
        sel_row = 0
        for idx, c in enumerate(MED_KB['cards']):
            is_un = c['id'] in unlocked
            dot = '● ' if (is_un and c['id'] not in read_set) else ''
            title = c['title'] if is_un else '待剧情解锁（可提前查阅）'
            self.card_list.addItem(QListWidgetItem(f"{dot}{c['id']} · {title}"))
            if c['id'] == self.cur_card_id:
                sel_row = idx
        self.card_list.setCurrentRow(sel_row)
        self.card_list.blockSignals(False)
        self.show_card(sel_row)

    def on_select_row(self, row):
        if 0 <= row < len(MED_KB['cards']):
            self.show_card(row)

    def show_card(self, row):
        c = MED_KB['cards'][row]
        self.cur_card_id = c['id']
        unlocked = self.player.profile.setdefault('unlocked_cards', [])
        read_cards = self.player.profile.setdefault('read_cards', [])
        if c['id'] in unlocked and c['id'] not in read_cards:
            read_cards.append(c['id'])
            self.player.store()
            self.player.repaint()
            self.card_list.item(row).setText(f"{c['id']} · {c['title']}")

        man_html = ''.join(f"<li><b>表现：</b>{m}</li>" for m in c['manifestations'])
        tip_html = ''.join(f"<li><b>照护：</b>{t}</li>" for t in c['care_tips'])
        mis_html = ''.join(f"<li>{m}</li>" for m in c['misconceptions'])
        refs = ' ｜ '.join(c['references'])
        status = '' if c['id'] in unlocked else ' <span style="color:#9a5b3c;">（尚未在当前剧情触发，你正在提前浏览科普）</span>'
        html = (
            f"<p style='color:#8c4b32;background:#fdf0ea;padding:8px;border-radius:8px;'>{MED_KB['meta']['disclaimer']}</p>"
            f"<h3>{c['id']} · {c['title']}{status}</h3>"
            f"<p><b>【对应剧情】</b>{c['story']}</p>"
            f"<p><b>【现实中的医学解释】</b>{c['explanation']}</p>"
            f"<h4>可能出现的表现与日常照护注意事项</h4><ul>{man_html}{tip_html}</ul>"
            f"<h4>需要注意的误区</h4><ul>{mis_html}</ul>"
            f"<p style='font-size:13px;color:#6e5849;'><b>参考资料：</b>{refs}</p>"
        )
        self.card_view.setHtml(html)

        while self.q_wrap.count():
            w = self.q_wrap.takeAt(0).widget()
            if w:
                w.deleteLater()
        for item in c.get('qa', [])[:3]:
            b = QPushButton('推荐提问：' + item['q'])
            b.setToolTip(item['q'])
            b.setStyleSheet('text-align: left; padding: 6px 12px;')
            b.clicked.connect(lambda _, q=item['q']: self.ask_question(q))
            self.q_wrap.addWidget(b)

    def on_send(self):
        q = self.inp_q.text().strip()
        if q:
            self.inp_q.clear()
            self.ask_question(q)

    def ask_question(self, q):
        if self.worker and self.worker.isRunning():
            return
        self.btn_send.setEnabled(False)
        self.btn_send.setText('检索中…')
        self.worker = AskWorker(q, self.cur_card_id, self.player.api_cfg)
        self.worker.done.connect(self.on_answer)
        self.worker.start()

    def on_answer(self, q, res):
        self.btn_send.setEnabled(True)
        self.btn_send.setText('提问')
        self.player.chat_history.append((q, res))
        self.render_chat()

    def render_chat(self):
        blocks = []
        for q, res in self.player.chat_history[-8:]:
            ans = res['answer'].replace('\n', '<br>')
            src = ('<br><span style="color:#7a5c47;font-size:13px;">依据卡片：' + '、'.join(res['sources']) + '</span>') if res.get('sources') else ''
            blocks.append(
                f"<div style='margin-bottom:10px;'><b style='color:#604737;'>问：{q}</b>"
                f"<div style='background:#f5e9da;padding:8px 10px;border-radius:8px;margin-top:4px;'>{ans}{src}</div></div>"
            )
        self.chat_view.setHtml(''.join(blocks))
        sb = self.chat_view.verticalScrollBar()
        sb.setValue(sb.maximum())


class ArchivesDialog(QDialog):
    """「回忆档案」三页签弹窗：结局收藏（原画 + 未解锁提示）、《底特律》式抉择流程图与回溯、旧物与 3D 拆信。"""
    def __init__(self, player, initial_tab=0):
        super().__init__(player)
        self.player = player
        self.setWindowTitle('余忆 · 回忆档案（结局收藏与抉择回溯）')
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint)
        self.resize(980, 680)
        self.setStyleSheet("""
            QDialog { background: #fff7ee; color: #3d2d23; font-family: "SimSun", "Songti SC", serif; font-size: 15px; }
            QPushButton { background: #fff4e6; border: 1.5px solid #785f4e; border-radius: 10px; padding: 6px 14px; color: #463226; }
            QPushButton:hover { background: #604737; color: #fff8ee; }
            QFrame { background: #fffdf9; border: 1.3px solid #e2d0bd; border-radius: 12px; padding: 10px; }
        """)
        v = QVBoxLayout(self)
        tabs = QTabWidget()
        v.addWidget(tabs)

        # 页签 1：结局收藏 (4 结局原画 / 未解锁探索线索)
        t_end = QWidget()
        ev = QVBoxLayout(t_end)
        coll = set(self.player.profile.get('collection', []))
        ev.addWidget(QLabel(f"<b>结局收藏（已发现 {len(coll)} / 4）</b> · 重开游戏、读档或回溯均永久保留。"))
        es = QScrollArea(); es.setWidgetResizable(True)
        ec = QWidget(); ecv = QVBoxLayout(ec)
        for em in core.ENDINGS_META:
            fr = QFrame(); fv = QVBoxLayout(fr)
            opened = em['id'] in coll
            fv.addWidget(QLabel(f"<b>{'结局 ' + em['id'] + ' · 《' + em['title'] + '》' if opened else '未解锁结局（？？？ ）'}</b>"))
            if opened:
                pic = QLabel()
                pic.setAlignment(Qt.AlignCenter)
                pix = QPixmap(str(GAME / em['bg'])).scaled(640, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                pic.setPixmap(pix)
                fv.addWidget(pic)
                lbl = QLabel(em['epilogue']); lbl.setWordWrap(True); fv.addWidget(lbl)
            else:
                clue = QLabel('探索提示：' + em['clue']); clue.setWordWrap(True); clue.setStyleSheet('color:#7a5640;')
                fv.addWidget(clue)
            ecv.addWidget(fr)
        ecv.addStretch(1); es.setWidget(ec); ev.addWidget(es)
        tabs.addTab(t_end, f"结局收藏 {len(coll)}/4")

        # 页签 2：《底特律》式抉择流程图与 9 节点纯净回溯
        t_flow = QWidget()
        flv = QVBoxLayout(t_flow)
        cur_st = self.player.state or self.player.saved
        m = core.assess(cur_st.get('flags', {}) if cur_st else {})
        tip_prefix = '' if cur_st else '尚未开始本轮游玩，下面预览 9 个关键抉择节点；推进剧情经过后会自动点亮。<br>'
        info = QLabel(
            f"<b>故事倾向（源自组员 A 姚诗语「焦躁值」构想 · 仅用于叙事分支，非道德或医学风险评分）</b><br>"
            f"{tip_prefix}"
            f"小满的焦躁：{m['tension']} / 5　　独自承担：{m['burden']} / 4　　停下倾听：{m['listen']} / 4"
        )
        info.setWordWrap(True); flv.addWidget(info)
        cp_dict = (cur_st.get('cp') or {}) if cur_st else {}
        fs = QScrollArea(); fs.setWidgetResizable(True)
        fc = QWidget(); fcv = QVBoxLayout(fc)
        for ck, ch, title in core.CHECKPOINT_ORDER:
            has = ck in cp_dict
            b = QPushButton(f"{ch} · {title}（{'点击从此节点回溯重选' if has else '尚未到达'}）")
            b.setEnabled(has)
            if has:
                b.clicked.connect(lambda _, key=ck: self.do_rewind(key))
            fcv.addWidget(b)
        fcv.addStretch(1); fs.setWidget(fc); flv.addWidget(fs)
        tabs.addTab(t_flow, '抉择流程图与回溯')

        # 页签 3：旧物与 3D 拆信原件
        t_items = QWidget()
        it_v = QVBoxLayout(t_items)
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        inner = QWidget(); iv = QVBoxLayout(inner)
        unlocked = set(self.player.profile.get('archives', []))
        for item in core.ARCHIVES_META:
            fr = QFrame(); fv = QVBoxLayout(fr)
            is_un = item['id'] in unlocked
            tag = '【已收录】' if is_un else '【尚未在剧情中遇到】'
            fv.addWidget(QLabel(f"<b>{tag}{item['title']}（{item['when']}）</b>"))
            desc = QLabel(item['summary'] if is_un else '推进对应章节或支线后自动收录。')
            desc.setWordWrap(True); fv.addWidget(desc)
            if is_un and item['kind'] == 'letter':
                btn = QPushButton('重温开信动画与手写信纸原件'); btn.clicked.connect(self.reopen_letter); fv.addWidget(btn)
            if is_un and item['kind'] == 'audio':
                btn = QPushButton('试听渡轮汽笛声'); btn.clicked.connect(lambda: self.player.play('ferry')); fv.addWidget(btn)
            iv.addWidget(fr)
        iv.addStretch(1); scroll.setWidget(inner); it_v.addWidget(scroll)
        tabs.addTab(t_items, '旧物与信件原件')

        tabs.setCurrentIndex(initial_tab)
        close_btn = QPushButton('返回游戏')
        close_btn.clicked.connect(self.accept)
        v.addWidget(close_btn)

    def do_rewind(self, cp_key):
        cur_st = self.player.state or self.player.saved
        if not cur_st:
            return
        restored = core.jump_checkpoint(BOOK, cur_st, cp_key)
        if restored:
            self.player.state = restored
            self.player.help_step = 0
            self.player.store()
            self.player.play()
            self.accept()

    def reopen_letter(self):
        self.accept()
        self.player.start_letter_ceremony(from_story=False)


class SavesDialog(QDialog):
    """多槽位存读档弹窗：自动存档 + 3 个手动存档位 + 二次确认覆盖/删除/读取。"""
    def __init__(self, player):
        super().__init__(player)
        self.player = player
        self.setWindowTitle('余忆 · 存档与读档')
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint)
        self.resize(780, 560)
        self.setStyleSheet("""
            QDialog { background: #fff7ee; color: #3d2d23; font-family: "SimSun", "Songti SC", serif; font-size: 15px; }
            QPushButton { background: #fff4e6; border: 1.5px solid #785f4e; border-radius: 10px; padding: 6px 14px; color: #463226; }
            QPushButton:hover { background: #604737; color: #fff8ee; }
            QFrame { background: #fffdf9; border: 1.3px solid #e2d0bd; border-radius: 12px; padding: 10px; }
        """)
        self.v = QVBoxLayout(self)
        self.status = QLabel('自动保存每步进度；另有 3 个独立手动存档位。结局收藏独立保留。')
        self.v.addWidget(self.status)
        self.body = QVBoxLayout()
        self.v.addLayout(self.body)
        self.rebuild()
        close_btn = QPushButton('返回游戏'); close_btn.clicked.connect(self.accept)
        self.v.addWidget(close_btn)

    def rebuild(self):
        while self.body.count():
            w = self.body.takeAt(0).widget()
            if w:
                w.deleteLater()
        entries = [('自动存档', -1, {'state': self.player.saved, 'time': self.player.auto_time} if self.player.saved else None)]
        for i in range(3):
            entries.append((f'手动存档 {i + 1}', i, self.player.slots[i]))
        for title, idx, entry in entries:
            fr = QFrame(); row = QHBoxLayout(fr)
            info = f"<b>{title}</b><br>空存档位"
            if entry and entry.get('state') and entry['state']['at'] in BOOK:
                st = entry['state']; node = BOOK[st['at']]
                loc = core.CHECKPOINT_MAP.get(st['at']) or node.get('hint') or '剧情进行中'
                tm = time.strftime('%Y-%m-%d %H:%M', time.localtime(entry.get('time', time.time()))) if entry.get('time') else '上次保存'
                info = f"<b>{title}</b><br>{loc} ｜ {tm}"
            row.addWidget(QLabel(info), stretch=1)
            if idx >= 0:
                bs = QPushButton('覆盖保存' if entry else '保存')
                bs.setEnabled(self.player.state is not None)
                bs.clicked.connect(lambda _, s_i=idx: self.do_save(s_i))
                row.addWidget(bs)
            bl = QPushButton('读取')
            bl.setEnabled(bool(entry and entry.get('state')))
            bl.clicked.connect(lambda _, s_i=idx: self.do_load(s_i))
            row.addWidget(bl)
            if idx >= 0 and entry:
                bd = QPushButton('删除')
                bd.clicked.connect(lambda _, s_i=idx: self.do_delete(s_i))
                row.addWidget(bd)
            self.body.addWidget(fr)

    def do_save(self, idx):
        if not self.player.state:
            return
        if self.player.slots[idx]:
            ans = QMessageBox.question(
                self, '确认覆盖存档', f'确定要覆盖「手动存档 {idx + 1}」吗？原有记录将被替换。',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
        self.player.slots[idx] = {'state': json.loads(json.dumps(self.player.state)), 'time': time.time()}
        ok = self.player.store()
        self.status.setText(f'已保存到手动存档 {idx + 1}。' if ok else f'当前页已暂存，但磁盘写入失败，请检查目录权限。')
        self.rebuild()

    def do_load(self, idx):
        src = self.player.saved if idx == -1 else (self.player.slots[idx]['state'] if self.player.slots[idx] else None)
        ms = core.migrate(BOOK, src)
        if ms:
            self.player.state = ms
            self.player.help_step = 0
            self.player.store()
            self.player.play()
            self.accept()

    def do_delete(self, idx):
        ans = QMessageBox.question(
            self, '确认删除存档', f'确定要删除「手动存档 {idx + 1}」吗？删除后无法恢复。',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if ans != QMessageBox.Yes:
            return
        self.player.slots[idx] = None
        ok = self.player.store()
        self.status.setText(f'已删除手动存档 {idx + 1}。' if ok else '磁盘写入失败，请检查目录权限。')
        self.rebuild()


# ============================================================================
# 二、 主游戏窗口（负责 16:9 舞台自绘、音频双通道、存档与信封动画）
# ============================================================================

class Player(QWidget):
    """主舞台窗口：所有画面均按 1280x720 虚拟坐标系绘制，窗口缩放时等比 cover 不拉伸人物。"""
    def __init__(self, audio=True):
        super().__init__()
        self.setWindowTitle('余忆')
        self.resize(1152, 648)
        self.setMinimumSize(640, 360)
        self.setMouseTracking(True)
        self.family = QFontDatabase.applicationFontFamilies(
            QFontDatabase.addApplicationFont(str(GAME / 'song.otf')))[0]
        self.sys_serif = 'STZhongsong'
        if self.sys_serif not in QFontDatabase().families():
            self.sys_serif = 'SimSun'
        self.file = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)) / 'state.json'
        self.saved = self.state = None
        self.auto_time = 0.0
        self.slots = [None, None, None]
        self.auto_play = False
        self.auto_timer = QTimer(self)
        self.auto_timer.setSingleShot(True)
        self.auto_timer.timeout.connect(self.on_auto_tick)
        self.paused = self.quiet = self.always_hint = self.show_log = self.large_text = False
        self.bgm_vol = 35
        self.sfx_vol = 55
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
        self.anim_timer = QTimer(self)
        self.anim_timer.setInterval(25)
        self.anim_timer.timeout.connect(self.tick_letter_anim)

        self.help_step = 0
        self.last_line_done = 0.0
        self.track = None
        self.cache = {}
        self.hits = []
        self.audio = audio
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
        if audio:
            self.music, self.effect = QMediaPlayer(self), QMediaPlayer(self)
            self.loop = QMediaPlaylist(self)
            self.loop.setPlaybackMode(QMediaPlaylist.CurrentItemInLoop)
            self.music.setPlaylist(self.loop)
        self.play()

    def start_letter_ceremony(self, from_story=True):
        self.paused = self.show_log = False
        if 'letter_full' not in self.profile.setdefault('archives', []):
            self.profile['archives'].append('letter_full')
            self.store()
        self.letter_anim = {'from_story': from_story, 'phase': 'sealed', 'progress': 0.0}
        self.repaint()

    def tick_letter_anim(self):
        if not self.letter_anim:
            self.anim_timer.stop()
            return
        ph = self.letter_anim['phase']
        if ph == 'opening':
            self.letter_anim['progress'] += 0.06
            if self.letter_anim['progress'] >= 1.0:
                self.letter_anim['phase'] = 'paper'
                self.letter_anim['progress'] = 1.0
                self.anim_timer.stop()
        elif ph == 'closing':
            self.letter_anim['progress'] -= 0.1
            if self.letter_anim['progress'] <= 0.0:
                from_story = self.letter_anim['from_story']
                self.letter_anim = None
                self.anim_timer.stop()
                if from_story and self.state:
                    self.state = core.advance(BOOK, self.state, '@finish_letter')
                    self.check_unlocks()
                    self.store()
        self.repaint()

    def check_unlocks(self):
        if not self.state:
            return
        toast = core.update_profile(self.profile, MED_KB, self.state['at'], book=BOOK)
        if toast:
            self.toast_msg = toast
            self.toast_until = time.monotonic() + 2.8

    def stop_auto(self):
        self.auto_play = False
        self.auto_timer.stop()

    def schedule_auto(self):
        self.auto_timer.stop()
        if not self.auto_play or not self.state or self.paused or self.show_log or self.letter_anim or not core.can_fast(BOOK, self.state):
            self.stop_auto()
            return
        q = BOOK[self.state['at']]['lines'][self.state['idx']]
        ms = max(1400, min(3400, 1100 + len(q.get('text', '')) * 55))
        self.auto_timer.start(ms)

    def on_auto_tick(self):
        if self.auto_play and self.state and core.can_fast(BOOK, self.state):
            self.dispatch('next')
        else:
            self.stop_auto()
            self.repaint()

    def play(self, fx=None):
        if not self.audio:
            return
        self.music.setMuted(self.quiet or self.bgm_vol <= 0)
        self.effect.setMuted(self.quiet or self.sfx_vol <= 0)
        self.music.setVolume(0 if self.quiet else self.bgm_vol)
        self.effect.setVolume(0 if self.quiet else self.sfx_vol)
        name = BOOK[self.state['at']]['music'] if self.state else 'arrival'
        def media(folder, name):
            return QMediaContent(QUrl.fromLocalFile(str(GAME / folder / (name + '.mp3'))))
        if self.track != name:
            self.track = name
            self.loop.clear()
            self.loop.addMedia(media('music', name))
            self.loop.setCurrentIndex(0)
            self.music.play()
        if fx and not self.quiet and self.sfx_vol > 0:
            self.effect.setMedia(media('sfx', fx))
            self.effect.play()

    def store(self):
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

    # ---------- 动作分发中枢（所有点击与按键最终都汇流到这里） ----------
    def dispatch(self, key):
        sound = None
        if key == '@env_open' and self.letter_anim and self.letter_anim['phase'] == 'sealed':
            self.play('paper')
            self.letter_anim['phase'] = 'opening'
            self.letter_anim['progress'] = 0.0
            self.anim_timer.start()
            return
        elif key == '@env_close' and self.letter_anim and self.letter_anim['phase'] == 'paper':
            self.play('paper')
            self.letter_anim['phase'] = 'closing'
            self.letter_anim['progress'] = 1.0
            self.anim_timer.start()
            return
        elif key == '@env_cancel' and self.letter_anim:
            self.letter_anim = None
            self.anim_timer.stop()
            self.repaint()
            return
        elif key == '@med':
            self.stop_auto()
            self.paused = False
            self.toast_msg = ''
            dlg = MedicalDialog(self)
            dlg.exec_()
            self.repaint()
            return
        elif key == '@archives':
            self.stop_auto()
            self.paused = False
            dlg = ArchivesDialog(self, initial_tab=0)
            dlg.exec_()
            self.repaint()
            return
        elif key == '@rewind':
            self.stop_auto()
            self.paused = False
            dlg = ArchivesDialog(self, initial_tab=1)
            dlg.exec_()
            self.repaint()
            return
        elif key == '@saves':
            self.stop_auto()
            self.paused = False
            dlg = SavesDialog(self)
            dlg.exec_()
            self.repaint()
            return
        elif key == '@auto':
            self.auto_play = not self.auto_play
            if self.auto_play:
                self.schedule_auto()
            else:
                self.stop_auto()
            self.repaint()
            return
        elif key == '@fast' and self.state:
            self.stop_auto()
            nxt, cnt, t = core.fast_forward(BOOK, self.state, self.profile, kb=MED_KB, mode='all')
            self.state = nxt
            if t:
                self.toast_msg = t
                self.toast_until = time.monotonic() + 2.8
            self.help_step = 0
            self.store()
            self.play()
            self.repaint()
            return
        elif key == '@menu':
            if self.show_log:
                self.show_log = False
            else:
                self.paused = not self.paused
        elif key == '@log':
            self.show_log = True
        elif key == '@log_close':
            self.show_log = False
        elif key == '@hint_mode':
            self.always_hint = not self.always_hint
        elif key == '@font':
            self.large_text = not self.large_text
        elif key == '@bgm-':
            self.quiet = False
            self.bgm_vol = max(0, self.bgm_vol - 10)
        elif key == '@bgm+':
            self.quiet = False
            self.bgm_vol = min(100, self.bgm_vol + 10)
        elif key == '@sfx-':
            self.quiet = False
            self.sfx_vol = max(0, self.sfx_vol - 10)
            sound = 'tap'
        elif key == '@sfx+':
            self.quiet = False
            self.sfx_vol = min(100, self.sfx_vol + 10)
            sound = 'tap'
        elif key == '@help':
            self.help_step += 1
        elif key == '@new':
            self.state = core.start()
            self.help_step = 0
            self.paused = self.show_log = False
            self.check_unlocks()
        elif key == '@exit':
            return self.close()
        elif key == '@resume':
            self.state = json.loads(json.dumps(self.saved)) if self.saved else core.start()
            self.help_step = 0
            self.paused = self.show_log = False
            self.check_unlocks()
        elif key == '@title':
            self.state = None
            self.paused = self.show_log = False
            self.help_step = 0
        elif key == '@mute':
            self.quiet = not self.quiet
            if not self.quiet and self.bgm_vol <= 0 and self.sfx_vol <= 0:
                self.bgm_vol, self.sfx_vol = 35, 55
        elif key == '@screen':
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
        elif self.state:
            if self.state['at'] == 'A' and key == 'read':
                self.play('paper')
                self.start_letter_ceremony(from_story=True)
                return
            if (self.paused or self.show_log) and key != 'skip':
                return
            self.toast_msg = ''
            self.paused = self.show_log = False
            v = core.view(BOOK, self.state, always_hint=self.always_hint, help_step=self.help_step)
            if v['line'] is None and key != 'skip' and (time.monotonic() - self.last_line_done) < 0.22:
                return
            if v['line'] is not None and key == 'next' and self.state['idx'] + 1 >= len(BOOK[self.state['at']]['lines']):
                self.last_line_done = time.monotonic()
            chosen_sfx = next((o['sfx'] for o in v['options'] if o['id'] == key), None)
            next_state = core.advance(BOOK, self.state, key, profile=self.profile)
            sound = core.step_sfx(BOOK, self.state, next_state, chosen_sfx)
            if next_state['at'] != self.state['at'] or next_state['idx'] != self.state['idx']:
                self.help_step = 0
            self.state = next_state
            self.check_unlocks()
            if not core.can_fast(BOOK, self.state):
                self.stop_auto()
        self.store()
        self.play(sound)
        self.repaint()
        if self.auto_play:
            self.schedule_auto()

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

    # ---------- 舞台分模块绘制（标题页 / 对话框 / 热点选项 / 信封动画 / 菜单） ----------
    def title(self):
        unread = core.unread_count(self.profile)
        self.text('余 忆', 138, 68, 400, 145, 104)
        self.text('六楼  ·  二单元  ·  602', 145, 218, 460, 40, 23)
        self.text('三年没回家，门上的钥匙与她想亲口说的话', 145, 256, 520, 36, 20, '#6b5344')
        items = [
            ('开始游戏', '@new', 0, True),
            ('继续游戏', '@resume' if self.saved else None, 0, True),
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
        rsize = 25 if self.large_text else 23
        tsize = 31 if self.large_text else 28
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
            self.button(f"回忆档案（结局收藏 {len(self.profile.get('collection', []))}/4）", '@archives', 440, 416, 400, 48, 21, use_sys_font=True)
            self.button('查看医学知识', '@med', 440, 476, 400, 48, 21, use_sys_font=True)
            self.button('回到标题', '@title', 440, 536, 400, 48, 22)
            return
        banner = v.get('banner', '')
        if banner:
            bsize = 24 if self.large_text else 21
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
            if self.state and self.state['at'] == 'A' and o['id'] == 'read':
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
        ph = self.letter_anim['phase']
        prog = max(0.0, min(1.0, self.letter_anim['progress']))
        lc = core.LETTER_CONTENT

        if ph in ('sealed', 'opening'):
            ex, ey, ew, eh = 405, 225, 470, 275
            # 抽出的信纸（随 prog 上升）
            if ph == 'opening':
                rise = 135 * prog
                self.panel(R(ex + 32, ey + 24 - rise, ew - 64, 220), 6, '#fffbf0')
            # 信封主体
            self.panel(R(ex, ey, ew, eh), 10, '#e6cba8')
            # 旧邮票
            self.panel(R(ex + ew - 80, ey + 24, 54, 64), 4, '#f9f1e4')
            self.text('旧邮票', ex + ew - 80, ey + 24, 54, 64, 14, '#7c5b43', True, use_sys_font=True)
            # 收件人与擦改的铅笔地址
            self.text(lc['envelope_to'], ex + 36, ey + 92, 320, 44, 30, INK)
            self.text(lc['envelope_addr'], ex + 36, ey + 150, 380, 32, 16, '#6e6258', use_sys_font=True)
            # 信封翻盖三角动画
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
                if not self.letter_anim['from_story']:
                    self.button('返回', '@env_cancel', 550, 584, 180, 44, 20, use_sys_font=True)
            return

        # ph in ('paper', 'closing')
        scale_y = prog if ph == 'closing' else 1.0
        self.p.save()
        self.p.translate(640, 360)
        self.p.scale(1.0, max(0.2, scale_y))
        self.p.translate(-640, -360)

        px, py, pw, ph_box = 230, 36, 820, 648
        self.panel(R(px, py, pw, ph_box), 14, '#fffbf2')
        # 信笺横格线
        self.p.setPen(QPen(QColor('#eadbc8'), 1.0))
        for ly in range(py + 76, py + ph_box - 74, 32):
            self.p.drawLine(px + 34, ly, px + pw - 34, ly)

        # 三次修改的称呼
        self.text('小满', px + 42, py + 42, 60, 32, 19, '#9b8877', strike=True)
        self.text('周小满', px + 102, py + 42, 80, 32, 19, '#9b8877', strike=True)
        self.text(lc['salutation'], px + 186, py + 40, 120, 34, 22, INK)

        fsize = 20 if self.large_text else 18
        lf = QFont(self.sys_serif)
        lf.setPixelSize(fsize)
        fm = QFontMetricsF(lf)
        cy = py + 80
        for para in lc['paragraphs']:
            txt = '　　' + para
            h = max(32.0, fm.boundingRect(R(0, 0, pw - 80, 300), Qt.TextWordWrap, txt).height() + 8.0)
            self.text(txt, px + 40, cy, pw - 80, h, fsize, INK, use_sys_font=True)
            cy += h + 6

        # 落款与「妈」字底下的钢笔蓝墨水洇点
        sx = px + pw - 210
        sy = min(cy + 8, py + ph_box - 118)
        self.text(lc['sign_mom'], sx, sy, 40, 34, 22, INK)
        self.p.setPen(Qt.NoPen)
        self.p.setBrush(QColor(38, 78, 134, 210))
        self.p.drawEllipse(R(sx + 18, sy + 30, 7, 7))
        self.text(lc['sign_name'], sx + 54, sy, 110, 34, 22, INK)
        self.p.restore()

        if ph == 'paper':
            lbl = '把信轻轻铺平（继续剧情）' if self.letter_anim['from_story'] else '折好收起'
            self.button(lbl, '@env_close', 470, py + ph_box - 58, 340, 44, 20, use_sys_font=True)

    def history_panel(self):
        self.hits = []
        self.p.fillRect(R(-5000, -5000, 10000, 10000), QColor(37, 25, 16, 118))
        self.panel(R(180, 52, 920, 616), 26)
        self.text('最近对白', 180, 68, 920, 48, 34, center=True)
        entries = (self.state.get('log', []) if self.state else [])[-8:]
        lsize = 25 if self.large_text else 22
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
        self.hits = []
        self.p.fillRect(R(-5000, -5000, 10000, 10000), QColor(37, 25, 16, 108))
        self.panel(R(250, 42, 780, 636), 26)
        self.text('设置与说明', 0, 56, 1280, 46, 34, center=True)
        self.text('原创剧本：姚诗语 ｜ 程序：占德龄 ｜ 美术：杜紫云（部分 AI 辅助，故事虚构，不能用于诊断）', 0, 104, 1280, 30, 17, center=True, use_sys_font=True)

        bv = 0 if self.quiet else self.bgm_vol
        sv = 0 if self.quiet else self.sfx_vol

        self.text('配乐音量', 330, 152, 115, 44, 22)
        self.button('－', '@bgm-', 452, 152, 62, 44, 24)
        self.text(f'{bv}%' if bv > 0 else '关', 518, 152, 86, 44, 22, center=True)
        self.button('＋', '@bgm+', 608, 152, 62, 44, 24)
        self.button('全部静音：开' if self.quiet else '全部静音：关', '@mute', 694, 152, 256, 44, 21)

        self.text('动作声音', 330, 208, 115, 44, 22)
        self.button('－', '@sfx-', 452, 208, 62, 44, 24)
        self.text(f'{sv}%' if sv > 0 else '关', 518, 208, 86, 44, 22, center=True)
        self.button('＋', '@sfx+', 608, 208, 62, 44, 24)
        self.button('对白字号：大字' if self.large_text else '对白字号：标准', '@font', 694, 208, 256, 44, 21)

        self.button('探索提示：一直打开' if self.always_hint else '探索提示：按需查看', '@hint_mode', 330, 266, 340, 44, 21)
        self.button('切换全屏', '@screen', 694, 266, 256, 44, 21)

        self.button('医学知识与 AI 助手', '@med', 330, 324, 300, 44, 21, badge=core.unread_count(self.profile), use_sys_font=True)
        self.button('存档与读档', '@saves', 650, 324, 300, 44, 21, use_sys_font=True)

        y = 382
        self.button(f"回忆档案 {len(self.profile.get('collection', []))}/4", '@archives', 330, y, 300, 44, 21, use_sys_font=True)
        self.button('抉择回溯', '@rewind', 650, y, 300, 44, 21, use_sys_font=True)
        y += 56
        if v:
            self.button('最近对白', '@log', 330, y, 300, 44, 21)
            if v['skip']:
                self.button('略过这段', 'skip', 650, y, 300, 44, 21)
            elif core.can_fast(BOOK, self.state):
                self.button('对白快进', '@fast', 650, y, 300, 44, 21, use_sys_font=True)
            else:
                self.button('回到标题', '@title', 650, y, 300, 44, 21)
            y += 56
            self.button('从头开始', '@new', 330, y, 300, 44, 21)
            self.button('回到标题', '@title', 650, y, 300, 44, 21)
            y += 56
        self.button('返回游戏', '@menu', 330, y, 620, 46, 22)

    def paintEvent(self, event):
        self.p = QPainter(self)
        self.p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.hits = []
        v = core.view(BOOK, self.state, always_hint=self.always_hint, help_step=self.help_step) if self.state else None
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
        unread = core.unread_count(self.profile)
        if v:
            for k, x, y, w in v['layer']:
                self.image('art/' + k + '.png', 640 + (x - 50) * 12.8 * self.zoom, 360 + (y - 50) * 7.2 * self.zoom, 12.8 * w * self.zoom, center=True)
            if v['line']:
                self.dialogue(v['line'])
                if core.can_fast(BOOK, self.state):
                    self.button('自动中' if self.auto_play else '自动', '@auto', 944, 520, 68, 30, 15, use_sys_font=True)
                    self.button('快进', '@fast', 1018, 520, 66, 30, 15, use_sys_font=True)
                    self.button('存读档', '@saves', 1090, 520, 78, 30, 15, use_sys_font=True)
            else:
                self.choices(v)
                if not v['end']:
                    self.button('提示', '@help', 972, 13, 74, 44, 20)
            self.button('医学知识', '@med', 1054, 13, 108, 44, 19, badge=unread, use_sys_font=True)
            self.button('菜单', '@menu', 1170, 13, 87, 44, 20)
            if self.toast_msg and time.monotonic() < self.toast_until:
                tw = min(380, max(200, len(self.toast_msg) * 16 + 28))
                tbox = R(1257 - tw, 64, tw, 34)
                self.p.setPen(QPen(QColor('#967b66'), 1.2))
                self.p.setBrush(QColor(255, 246, 235, 238))
                self.p.drawRoundedRect(tbox, 12, 12)
                self.text(self.toast_msg, 1270 - tw, 64, tw - 24, 34, 15, '#5c4536', use_sys_font=True)
                self.hits.append((tbox, '@med'))
        else:
            self.title()
        self.p.fillRect(R(12, 11, 128, 32), QColor(255, 246, 233, 213))
        self.text('部分 AI 生成', 12, 11, 128, 32, 17, center=True)
        if self.letter_anim:
            self.draw_letter_ceremony()
        elif self.show_log:
            self.history_panel()
        elif self.paused:
            self.menu(v)
        self.p.end()

    # ---------- 鼠标与键盘输入映射（命中检测 + 快捷键 Esc/F11/空格） ----------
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
        if self.letter_anim:
            if e.key() == Qt.Key_Escape and not self.letter_anim['from_story']:
                self.dispatch('@env_cancel')
            return
        if e.key() == Qt.Key_Escape:
            self.dispatch('@log_close' if self.show_log else '@menu')
        elif e.key() == Qt.Key_F11:
            self.dispatch('@screen')
        elif e.key() in (Qt.Key_Return, Qt.Key_Space) and not self.paused and not self.show_log and self.state:
            v = core.view(BOOK, self.state, always_hint=self.always_hint, help_step=self.help_step)
            if v['line'] is not None:
                self.dispatch('next')
        elif not self.paused and not self.show_log:
            if e.key() == Qt.Key_M:
                self.dispatch('@med')
            elif e.key() == Qt.Key_H:
                self.dispatch('@archives')
            elif e.key() == Qt.Key_S:
                self.dispatch('@saves')
            elif self.state and e.key() == Qt.Key_L:
                self.dispatch('@log')
            elif self.state and e.key() == Qt.Key_A and core.can_fast(BOOK, self.state):
                self.dispatch('@auto')
            elif self.state and e.key() == Qt.Key_F and core.can_fast(BOOK, self.state):
                self.dispatch('@fast')


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setApplicationName('Yuyi-v06')
    window = Player()
    window.show()
    sys.exit(app.exec_())
