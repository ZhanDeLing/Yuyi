"""《余忆》桌面版弹窗 View 层。

包含三个独立功能弹窗（只负责展示与把用户操作交给 ViewModel）：
1. MedicalDialog  —— 医学知识卡片与离线/在线双模 AI 问答；
2. ArchivesDialog —— 回忆档案（4 结局收藏 + 9 节点抉择回溯 + 旧物/3D 拆信）；
3. SavesDialog    —— 自动存档 + 3 手动槽位存读档（含二次确认）。
"""
import time
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QCheckBox, QDialog, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
    QScrollArea, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from desktop.viewmodel import BOOK, GAME, MED_KB, core, med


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
        self.vm = player.vm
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
        unlocked = self.vm.profile.get('unlocked_cards', [])
        if not initial_card and unlocked:
            unread = [cid for cid in unlocked if cid not in self.vm.profile.get('read_cards', [])]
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
        self.chk_online.setChecked(bool(self.vm.api_cfg.get('online')))
        self.inp_url = QLineEdit(self.vm.api_cfg.get('api_url', 'https://api.openai.com/v1/chat/completions'))
        self.inp_model = QLineEdit(self.vm.api_cfg.get('model', 'gpt-4o-mini'))
        self.inp_key = QLineEdit(self.vm.api_cfg.get('api_key', ''))
        self.inp_key.setEchoMode(QLineEdit.Password)
        self.inp_key.setPlaceholderText('填写你自己的 API Key（掩码保护）')
        self.chk_remember = QCheckBox('仅在本机配置中记住接口参数（不勾选则退出程序即清除）')
        self.chk_remember.setChecked(bool(self.vm.api_cfg.get('remember')))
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
        self.vm.api_cfg.update(
            online=self.chk_online.isChecked(),
            api_url=self.inp_url.text().strip() or 'https://api.openai.com/v1/chat/completions',
            model=self.inp_model.text().strip() or 'gpt-4o-mini',
            api_key=self.inp_key.text().strip(),
            remember=self.chk_remember.isChecked(),
        )
        self.vm.save_to_disk()
        self.tabs.setCurrentIndex(0)

    def clear_cfg(self):
        self.chk_online.setChecked(False)
        self.inp_key.clear()
        self.chk_remember.setChecked(False)
        self.save_cfg()

    def refresh_list(self):
        self.card_list.blockSignals(True)
        self.card_list.clear()
        unlocked = self.vm.profile.get('unlocked_cards', [])
        read_set = set(self.vm.profile.get('read_cards', []))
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
        unlocked = self.vm.profile.setdefault('unlocked_cards', [])
        read_cards = self.vm.profile.setdefault('read_cards', [])
        if c['id'] in unlocked and c['id'] not in read_cards:
            read_cards.append(c['id'])
            self.vm.save_to_disk()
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
        self.worker = AskWorker(q, self.cur_card_id, self.vm.api_cfg)
        self.worker.done.connect(self.on_answer)
        self.worker.start()

    def on_answer(self, q, res):
        self.btn_send.setEnabled(True)
        self.btn_send.setText('提问')
        self.vm.chat_history.append((q, res))
        self.render_chat()

    def render_chat(self):
        blocks = []
        for q, res in self.vm.chat_history[-8:]:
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
        self.vm = player.vm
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

        # 页签 1：结局收藏
        t_end = QWidget()
        ev = QVBoxLayout(t_end)
        coll = set(self.vm.profile.get('collection', []))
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

        # 页签 2：抉择流程图与 9 节点纯净回溯
        t_flow = QWidget()
        flv = QVBoxLayout(t_flow)
        cur_st = self.vm.state or self.vm.saved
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
        unlocked = set(self.vm.profile.get('archives', []))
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
        if self.vm.rewind(cp_key):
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
        self.vm = player.vm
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
        entries = [('自动存档', -1, {'state': self.vm.saved, 'time': self.vm.auto_time} if self.vm.saved else None)]
        for i in range(3):
            entries.append((f'手动存档 {i + 1}', i, self.vm.slots[i]))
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
                bs.setEnabled(self.vm.state is not None)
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
        if not self.vm.state:
            return
        if self.vm.slots[idx]:
            ans = QMessageBox.question(
                self, '确认覆盖存档', f'确定要覆盖「手动存档 {idx + 1}」吗？原有记录将被替换。',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
        ok = self.vm.save_slot(idx)
        self.status.setText(f'已保存到手动存档 {idx + 1}。' if ok else '当前页已暂存，但磁盘写入失败，请检查目录权限。')
        self.rebuild()

    def do_load(self, idx):
        if self.vm.load_slot(idx):
            self.player.play()
            self.accept()

    def do_delete(self, idx):
        ans = QMessageBox.question(
            self, '确认删除存档', f'确定要删除「手动存档 {idx + 1}」吗？删除后无法恢复。',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if ans != QMessageBox.Yes:
            return
        ok = self.vm.delete_slot(idx)
        self.status.setText(f'已删除手动存档 {idx + 1}。' if ok else '磁盘写入失败，请检查目录权限。')
        self.rebuild()
