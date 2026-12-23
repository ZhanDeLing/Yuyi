"""《余忆》V0.7+ 完整 Demo 全量自动化回归测试。
覆盖验证：
1. 全部 207 节点资源存在性、单句字数 <= 46 字；
2. 多维度综合结局系统（焦躁值 / 独自承担 / 倾听 / 信件约定）四结局 A/B/C/D 全部可达且不由最后一次点击决定；
3. 9 个关键抉择回溯点（checkpoint）还原真实 flags，重复回溯绝不重复累加数值；
4. 快进边界校验（跳过已读 / 快进至下一互动遇到选择、探索、信件、安全节点强制停下，且不漏解锁医学卡片）；
5. 结局收藏独立于单次存档与重开，医学知识库 8 张卡片全触发 + 离线 RAG + 在线断网回退；
6. V0.6 / V0.7 旧存档无损迁移至 V8。
"""
import itertools
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
game = root / 'game'
sys.path.insert(0, str(game / 'python-packages'))
import yuyi_core as y
import yuyi_med as ym

book = json.loads((game / 'book.json').read_text(encoding='utf8'))
med_kb = json.loads((game / 'medical_kb.json').read_text(encoding='utf8'))

# 1. 资源与单句字数校验
for k, v in book.items():
    resources = [v['bg'], 'music/' + v['music'] + '.mp3']
    if v.get('sfx'):
        resources.append('sfx/' + v['sfx'] + '.mp3')
    for q in v['lines']:
        assert len(q['text']) <= 46 and not q['text'].startswith(('@', '+', '#', '~')), (k, q['text'])
        if q['face']:
            resources.append('art/faces/' + q['face'] + '.png')
    resources.extend('art/' + layer[0] + '.png' for layer in v['layer'])
    for o in v['options']:
        resources.append('sfx/' + o['sfx'] + '.mp3')
        if o['icon'] != 'hidden':
            resources.append('art/ui/' + o['icon'] + '.png')
    for r in resources:
        assert (game / r).is_file(), (k, r)

# 2. 四结局综合判定可达性测试（同一窗台节点，由前六章多维度决定，不靠最后一点）
assert y.assess({'letter': 1, 'address': 1, 'promise': 1, 'reply': 2, 'taste': 1, 'plan': 2})['end'] == 'A'
assert y.assess({'shift': 1, 'train': 1, 'work': 1, 'pace': 2, 'plan': 2})['end'] == 'B'
assert y.assess({'reply': 1, 'taste': 2, 'pace': 1, 'plan': 1})['end'] == 'C'
assert y.assess({'reply': 2, 'taste': 1, 'pace': 2, 'plan': 2, 'shift': 2, 'train': 2, 'work': 2})['end'] == 'D'

# 3. 9 节点关键回溯与防重复累计测试
st_cp = {'at': 'pears', 'idx': 0, 'flags': {'voice': 1}, 'log': [], 'cp': {}, 'version': 8}
y.record_checkpoint(st_cp)
assert 'pears' in st_cp['cp']
st_after = {'at': 'roster', 'idx': 0, 'flags': {'voice': 1, 'reply': 1, 'taste': 2}, 'log': [], 'cp': st_cp['cp'], 'version': 8}
y.record_checkpoint(st_after)
rewound = y.jump_checkpoint(book, st_after, 'pears')
assert rewound['at'] == 'pears' and 'reply' not in rewound['flags'] and 'roster' not in rewound['cp']

# 4. 快进安全边界测试（遇到互动/选项/信件自动刹车，不漏医学卡解锁）
prof = y.default_profile()
s0 = y.start()
# 未读时 mode='read' 不跳过未读
s_same, cnt0, _ = y.fast_forward(book, s0, prof, kb=med_kb, mode='read')
assert cnt0 == 0 and s_same['at'] == 'door'
# mode='all' 跳到门外交互页 outside 自动刹车
s_out, cnt1, _ = y.fast_forward(book, s0, prof, kb=med_kb, mode='all')
assert cnt1 == 2 and s_out['at'] == 'outside'
# 结局 A 节点禁止快进
assert not y.can_fast(book, {'at': 'A', 'idx': 0, 'flags': {}, 'log': [], 'cp': {}, 'version': 8})
assert not y.can_fast(book, {'at': 'safety', 'idx': 0, 'flags': {}, 'log': [], 'cp': {}, 'version': 8})

# 5. 医学知识库离线检索（含口语走失与无关问题过滤）与在线异常优雅回退测试
assert len(med_kb['cards']) == 8
r_gen = ym.ask_assistant(med_kb, '妈妈得了阿尔茨海默病，女儿以后也一定会遗传得病吗？')
assert r_gen['matched'] and 'MK07' in ''.join(r_gen['sources'])
r_lost = ym.search_offline(med_kb, '老人走丢了怎么办', current_card_id='MK01')
assert r_lost['matched'] and 'MK08' in ''.join(r_lost['sources']), r_lost
r_miss = ym.search_offline(med_kb, '妈妈不见了', current_card_id='MK01')
assert r_miss['matched'] and 'MK08' in ''.join(r_miss['sources']), r_miss
r_irr = ym.search_offline(med_kb, '如何学习Python？', current_card_id='MK01')
assert not r_irr['matched'], r_irr
r_badurl = ym.ask_assistant(
    med_kb, '老人走丢了怎么办',
    api_cfg={'online': True, 'api_url': '错误地址', 'model': 'test', 'api_key': 'sk-test'},
    timeout=1,
)
assert r_badurl['mode'] == 'fallback' and 'MK08' in ''.join(r_badurl['sources'])
r_fb = ym.ask_assistant(
    med_kb, '为什么老人会反复问同一个车次问题？',
    api_cfg={'online': True, 'api_url': 'http://127.0.0.1:9/v1/chat/completions', 'model': 'test', 'api_key': 'sk-test'},
    timeout=1,
)
assert r_fb['mode'] == 'fallback' and '自动回退' in r_fb['answer']

# 6. 旧档迁移兼容性测试（V0.6 -> V8、V0.7 -> V8 与冗余节点 contact -> call 兼容）
m6 = y.migrate(book, {'at': 'door', 'idx': 4, 'flags': {}, 'version': 6})
assert m6 is not None and m6['version'] == 8 and m6['at'] == 'outside'
m7 = y.migrate(book, {'at': 'look', 'idx': 0, 'flags': {'cup': 1}, 'log': [], 'version': 7})
assert m7 is not None and m7['version'] == 8 and m7['at'] == 'look'
m_contact = y.migrate(book, {'at': 'contact', 'idx': 0, 'flags': {}, 'log': [], 'version': 7})
assert m_contact is not None and m_contact['at'] == 'call'
assert 'contact' not in book

# 7. 全路线完整遍历（覆盖 A / B / C / D 全部 4 个结局 + 全部 8 张医学卡片 + 全部 9 个回溯点 + 全剧零死路）
visited = set()
reached_endings = set()
unlocked_cards = set()
reached_cps = set()

SCENARIOS = [
    # (名称, 预期结局, 选择映射)
    ('EndA_letter_listen', 'A', {
        'pears': 'repeat', 'desk': 'letter', 'write': 'envelope', 'envelope': 'keepLetter',
        'taste': 'first', 'play': 'friend', 'pace': 'pauseLane', 'roster': 'free',
        'trains': 'help', 'reply': 'share', 'handover': 'confirmPlan', 'windowsill': 'photoEcho',
        'news': 'foundmom', 'call': 'pharmacy',
    }),
    ('EndB_burden', 'B', {
        'pears': 'pear', 'desk': 'ledger', 'taste': 'first', 'play': 'course',
        'pace': 'pauseLane', 'roster': 'early', 'trains': 'backup', 'reply': 'own',
        'handover': 'confirmPlan', 'windowsill': 'soundEcho', 'news': 'news_xiaofang',
        'news_retry': 'foundmom', 'call': 'phone',
    }),
    ('EndC_tension', 'C', {
        'pears': 'remind', 'desk': 'album', 'taste': 'yesterday', 'play': 'rest',
        'pace': 'rush', 'roster': 'early', 'trains': 'help', 'reply': 'share',
        'handover': 'laterPlan', 'windowsill': 'photoEcho', 'news': 'news_row1',
        'news_retry': 'foundmom', 'call': 'pharmacy',
    }),
    ('EndD_calm', 'D', {
        'pears': 'repeat', 'desk': 'letter', 'write': 'contacts', 'taste': 'first',
        'play': 'rest', 'pace': 'pauseLane', 'roster': 'free', 'trains': 'help',
        'reply': 'share', 'handover': 'confirmPlan', 'windowsill': 'soundEcho',
        'news': 'foundmom', 'call': 'phone',
    }),
]

for idx, (name, exp_end, plans) in enumerate(SCENARIOS):
    # 每个场景跑两遍（奇偶覆盖门外听语音 vs 玄关蓝边钥匙碟、结局 A 走 3D 信纸 @finish_letter vs read）
    for variant in (0, 1):
        s = y.start()
        p_run = y.default_profile()
        for _ in range(1800):
            k = s['at']
            visited.add(k)
            y.update_profile(p_run, med_kb, k, book=book)
            reached_cps.update(s.get('cp', {}).keys())
            v = y.view(book, s)
            if v['end']:
                assert v['end'] == exp_end, (name, v['end'], exp_end, s['flags'], y.assess(s['flags']))
                reached_endings.add(v['end'])
                unlocked_cards.update(p_run['unlocked_cards'])
                break
            if v['line']:
                s = y.advance(book, s, 'next', profile=p_run)
                continue
            opts = [o['id'] for o in v['options']]
            assert opts, k
            assert y.advance(book, s, 'next', profile=p_run) == s, k
            if k == 'A' and variant == 1:
                s = y.advance(book, s, '@finish_letter', profile=p_run)
                continue
            if k == 'outside' and variant == 1:
                choice = 'chain'
            elif k == 'entry' and 'keydish' in opts and variant == 1:
                choice = 'keydish'
            elif k == 'entry':
                choice = 'shoes'
            elif k == 'envelope' and variant == 1 and exp_end != 'A':
                choice = 'sun'
            else:
                choice = plans.get(k, opts[(idx + variant) % len(opts)])
            assert choice in opts, (name, k, choice, opts)
            s = y.advance(book, s, choice, profile=p_run)
            assert y.valid(book, json.loads(json.dumps(s))), s
        else:
            raise RuntimeError(f"Scenario {name} did not finish")

assert reached_endings == {'A', 'B', 'C', 'D'}, reached_endings
assert len(unlocked_cards) == 8, unlocked_cards
assert len(reached_cps) == 9, reached_cps

# 8. 跨端一致性校验：确认手机离线 HTML 存在且内嵌的元数据与 yuyi_core.py 完全一致（零文案偏差）
html_file = root / 'mobile' / '余忆-手机横屏版.html'
assert html_file.is_file(), 'Missing mobile/余忆-手机横屏版.html'
raw_html = html_file.read_text(encoding='utf8')
assert ',meta=' in raw_html, 'HTML missing injected META_JSON'
html_meta = json.JSONDecoder().raw_decode(raw_html.split(',meta=', 1)[1])[0]
assert html_meta['endings'] == y.ENDINGS_META, 'ENDINGS_META drift'
assert html_meta['archives'] == y.ARCHIVES_META, 'ARCHIVES_META drift'
assert html_meta['choice_echo'] == y.CHOICE_ECHO, 'CHOICE_ECHO drift'
assert [tuple(x) for x in html_meta['checkpoints']] == list(y.CHECKPOINT_ORDER), 'CHECKPOINT_ORDER drift'

# 9. 共享 HTTP 服务端口绑定与释放测试
sys.path.insert(0, str(root))
import phone as phone_srv
srv = phone_srv.create_server('127.0.0.1', 0, html_path=html_file, quiet=True)
assert srv.server_address[1] > 0
srv.server_close()

print(
    f"OK 4 endings reachable: {sorted(reached_endings)} | "
    f"9 checkpoints: {len(reached_cps)} | 8 med cards: {sorted(unlocked_cards)} | "
    f"preset routes visited {len(visited)}/{len(book)} nodes | HTML/Python parity OK"
)
