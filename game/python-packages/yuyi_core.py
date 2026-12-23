"""余忆 · 工程共用的纯 Python 状态机（Ren'Py 主端与 PyQt5 桌面端共同调用）。

核心设计思想（什么是“状态机”）：
  游戏每走一步，都由一份极简字典 `state` 完整描述：
    - at:      当前停靠在 book.json 里的哪个剧情节点（例如 "door" / "look" / "pears"）
    - idx:     当前读到了这个节点第几句台词（从 0 开始）
    - flags:   标志位字典，记录玩家做过哪些动作和选择（例如 {"cup": 1, "reply": 2, "pace": 1}）
    - log:     最近已读的 18 句对白，供菜单里的「最近对白」只读回看
    - cp:      9 个关键抉择节点的纯净快照字典，供「回忆档案 → 抉择回溯」无重复累加地回到过去
    - version: 存档版本号（V0.7+ 统一为 8，自动无损兼容 V0.6 / V0.7 旧档）
  所有数据都是原生 dict/list/str/int，可直接 JSON 存盘，零引擎耦合。
"""
import copy

# 「最近对白」只读回看最多保留的条数
MAX_LOG = 18

# 四大结局元数据（100% 复用游戏内置原画，严禁使用风格割裂的外来图）
ENDINGS_META = [
    {
        "id": "A",
        "title": "未寄出的信",
        "bg": "art/cg/letter.png",
        "epilogue": "那封写了地址的信，和你们约好一起念的那一天。",
        "clue": "在缝纫机旁打开线抽屉，把现住址写到信封上并约好一起念；一路上多停下来听听母亲的话（倾听 ≥ 2）。",
    },
    {
        "id": "B",
        "title": "双生镜像",
        "bg": "art/bg/lounge.png",
        "epilogue": "一次次赶车、排班、接下交接。后来，谁来陪小满坐坐？",
        "clue": "周五排班、周四赶头班车、独自扛下交接、在路口赶时间……看看小满给自己留下了几次喘息的机会（独自承担 ≥ 3）。",
    },
    {
        "id": "C",
        "title": "走失的黄昏",
        "bg": "art/cg/shoulder.png",
        "epilogue": "那条匆匆回复的消息，和约好见面的长凳。",
        "clue": "留意小满几次赶时间、焦急时的语气（提醒车次、追问昨天、路口催促），以及换班那天匆匆定下的碰头地点（焦躁 ≥ 3 且匆匆回复）。",
    },
    {
        "id": "D",
        "title": "以陌生人的名义",
        "bg": "art/bg/darkdoor.png",
        "epilogue": "有些时候，母女俩只是安安静静坐一会儿。",
        "clue": "试着把事情分给身边人搭把手，把碰头地点说清楚；不强求答案，静静陪她走过春夏秋冬。",
    },
]

# 9 个关键抉择节点（参考《底特律：化身为人》故事流回溯设计）
CHECKPOINT_ORDER = [
    ("pears", "第一章", "梨与车次"),
    ("roster", "第二章", "周五排班"),
    ("desk", "第三章", "缝纫机旁"),
    ("taste", "第四章", "尝萝卜干"),
    ("play", "第四章", "社区见闻"),
    ("pace", "第五章", "路口的电话"),
    ("trains", "第五章", "两班车"),
    ("reply", "第六章", "工作交接"),
    ("handover", "第六章", "碰头地点"),
]
CHECKPOINT_MAP = {k: title for k, _, title in CHECKPOINT_ORDER}

# 关键抉择的克制微反馈（《底特律》式叙事提示，不弹网游数字，只写具体行为痕迹）
CHOICE_ECHO = {
    "remind": "小满提醒了妈妈 · 已记录关键抉择",
    "repeat": "小满顺着妈妈再答了一遍 · 已记录关键抉择",
    "pear": "小满先接过了那块梨 · 已记录关键抉择",
    "early": "小满把周五早晨也排满了 · 已记录关键抉择",
    "free": "小满留出了周五早上的空档 · 已记录关键抉择",
    "keepLetter": "母女约好一起念这封信 · 已记录关键抉择",
    "first": "小满先尝了一口萝卜干 · 已记录关键抉择",
    "yesterday": "小满追问起昨天出门的事 · 已记录关键抉择",
    "rush": "小满催着妈妈往前走 · 已记录关键抉择",
    "pauseLane": "小满收起手机陪着她走 · 已记录关键抉择",
    "backup": "小满订了五点起的头班车 · 已记录关键抉择",
    "help": "小满请陈姨先陪到候诊室 · 已记录关键抉择",
    "own": "小满把周五交接全留给了自己 · 已记录关键抉择",
    "share": "小满把前半段交给了搭班同事 · 已记录关键抉择",
    "laterPlan": "小满匆匆回了一句明早再定 · 已记录关键抉择",
    "confirmPlan": "小满放慢语气核对了长凳位置 · 已记录关键抉择",
}

# 回忆档案 · 旧物与信件元数据（与剧情节点绑定自动收录，跨周目保留）
ARCHIVES_META = [
    {
        "id": "env_found",
        "title": "红线底下的信封（小满收）",
        "when": "第三章 · 线抽屉",
        "triggers": ["letter"],
        "kind": "note",
        "summary": "压在一卷红线下的未封口信封，母亲写着「小满收」，贴了一枚翘角的旧邮票，说“等我写好了，你再问问我，愿不愿意一起念”。",
    },
    {
        "id": "letter_full",
        "title": "未寄出的信（母亲手写原件）",
        "when": "尾声 A · 老屋窗边",
        "triggers": ["read", "read_after", "endA"],
        "kind": "letter",
        "summary": "铅笔地址擦了又改、一直写到花店楼上的信封，与第一行改了三次称呼、“妈”字底下洇出一颗小蓝点的手写信纸。可随时重新展开细读。",
    },
    {
        "id": "news_clip",
        "title": "纺织厂青年技术标兵光荣榜",
        "when": "第四章 · 铁盒底层",
        "triggers": ["foundmom"],
        "kind": "note",
        "summary": "「林秀兰，接了三百二十个断头，全车间第一。」第二排左起第三位，拍照前听小芳说肚子饿，眼睛悄悄往旁边瞟。",
    },
    {
        "id": "ferry_rec",
        "title": "录音：江边，第一遍",
        "when": "第四章 · 江边步道",
        "triggers": ["play", "listen", "final"],
        "kind": "audio",
        "summary": "「开始了没？」「开始了。」——母亲特意删掉了安静的第二遍，只留下这一段有你答应声、笑声与远处渡轮汽笛的录音。",
    },
    {
        "id": "sea_selfie",
        "title": "九月海边的母女合照",
        "when": "第六章 · 海滨步道",
        "triggers": ["selfie"],
        "kind": "note",
        "summary": "九月不挤的星期三，海鸥真正飞起来的一刻。镜头转向你们俩时，母亲顺手替你理平了翻进去的衣领。",
    },
]

LETTER_CONTENT = {
    "envelope_to": "小满　收",
    "envelope_addr": "（铅笔字擦改了三回）……花店楼上",
    "crossed_salutations": ["小满", "周小满"],
    "salutation": "闺女，",
    "paragraphs": [
        "你三岁那年，有一回我下夜班，你爸把你送到厂门口。你一直哭，说袜子里有东西。回家一摸，是我缝袜子打的结。",
        "那天我困得厉害。蹲在路边给你穿鞋的时候，我真想自己一个人再往前走一段。",
        "你趴到我背上，说你帮我看路，叫我闭上眼睡。",
        "你长大以后有次说不想去外地，我气得两顿饭没吃。你还给我留了个菜包。其实我怕你留下来，过几年也蹲在路边，心里怪我。",
        "你有你的委屈。我以前听你一开口就想教你怎么办。有件事我现在才好意思问。你头一天上班，给我打电话，是不是哭了？",
        "要是哪天我问过又忘了，你肯讲就再讲一回。要是不想讲了，咱俩也能光坐一会儿。",
    ],
    "sign_mom": "妈",
    "sign_name": "林秀兰",
}

# 禁止被快进跨过的关键情感/安全节点
NO_FAST_NODES = {"safety", "A", "B", "C", "D", "resident", "read", "read_after"}


def assess(flags):
    """基于组员 A（姚诗语）焦躁值构想扩展的多维叙事分支判定（非道德评分，非医学风险评分）。

    综合四类维度决定终局：
      - tension（焦躁值 0~5）：来自提醒车次、追问昨天、路口催促与匆匆回复换班消息
      - burden（独自承担 0~4）：来自排班、头班车、交接与路口赶时间四处独自扛下
      - listen（倾听值 0~4）：来自耐心再答/接梨、先尝萝卜干、陪聊小芳/歇息与路口收手机陪走
      - 信件约定：发现抽屉信封(letter) + 写信封地址(address=1) + 签下一起念约定(promise=1)
    """
    f = flags or {}
    rush = int(f.get("reply") == 1) + int(f.get("taste") == 2)
    pace_delta = 2 if f.get("pace") == 1 else (-1 if f.get("pace") == 2 else 0)
    plan_delta = 1 if f.get("plan") == 1 else (-1 if f.get("plan") == 2 else 0)
    tension = max(0, max(0, rush + pace_delta) + plan_delta)
    burden = sum(1 for k in ("shift", "train", "work", "pace") if f.get(k) == 1)
    listen = (
        int(f.get("reply") in (2, 3))
        + int(f.get("taste") == 1)
        + int(f.get("visit") in (2, 3))
        + int(f.get("pace") == 2)
    )
    if f.get("plan") == 1 and tension >= 3:
        end = "C"
    elif f.get("letter") and f.get("address") == 1 and f.get("promise") == 1 and listen >= 2:
        end = "A"
    elif burden >= 3:
        end = "B"
    else:
        end = "D"
    return {"tension": min(5, tension), "burden": burden, "listen": listen, "end": end}


def default_profile():
    """跨周目、跨存档独立保留的全局档案（结局收藏、已读对白索引、医学卡片、回忆旧物）。"""
    return {
        "unlocked_cards": [],
        "read_cards": [],
        "archives": [],
        "collection": [],
        "seen": [],
    }


def update_profile(profile, kb, node_id, book=None):
    """到达某个剧情节点时自动解锁医学卡片、旧物档案与结局收藏。返回新医学卡片的轻提示文字。"""
    if not isinstance(profile, dict):
        profile = default_profile()
    unlocked = profile.setdefault("unlocked_cards", [])
    profile.setdefault("read_cards", [])
    archives = profile.setdefault("archives", [])
    collection = profile.setdefault("collection", [])
    profile.setdefault("seen", [])
    toast = ""
    if kb:
        for card in kb.get("cards", []):
            if card["id"] not in unlocked and node_id in card.get("triggers", []):
                unlocked.append(card["id"])
                toast = "新增医学手记 · " + card["title"]
    for item in ARCHIVES_META:
        if node_id in item["triggers"] and item["id"] not in archives:
            archives.append(item["id"])
    if book and node_id in book and book[node_id].get("end"):
        eid = book[node_id]["end"]
        if eid not in collection:
            collection.append(eid)
    return toast


def unread_count(profile):
    if not isinstance(profile, dict):
        return 0
    read_set = set(profile.get("read_cards", []))
    return sum(1 for cid in profile.get("unlocked_cards", []) if cid not in read_set)


def record_checkpoint(state):
    """在 9 个关键抉择节点入口处保存纯净快照（不含嵌套 cp），确保回溯后数值完全还原、绝不重复累计。"""
    at = state.get("at")
    if at not in CHECKPOINT_MAP or state.get("idx", 0) != 0:
        return
    cp = state.setdefault("cp", {})
    snap = {k: v for k, v in state.items() if k != "cp"}
    cp[at] = copy.deepcopy(snap)


def jump_checkpoint(book, state, cp_key):
    """从关键节点回溯：恢复该节点当时的纯净状态，并仅保留该节点及之前的回溯点。"""
    cp_all = state.get("cp") or {}
    if cp_key not in cp_all:
        return None
    kept = {}
    for k, _, _ in CHECKPOINT_ORDER:
        if k in cp_all:
            kept[k] = copy.deepcopy(cp_all[k])
        if k == cp_key:
            break
    restored = copy.deepcopy(cp_all[cp_key])
    restored["cp"] = kept
    return resolve(book, restored)


def line_key(state):
    return f"{state['at']}:{state['idx']}"


def can_fast(book, state):
    """判断当前是否允许快进/自动播放（遇到选项、探索、结局、重要信件或安全节点必须停止）。"""
    if not state:
        return False
    node = book.get(state["at"])
    if not node or node.get("end") or state["at"] in NO_FAST_NODES:
        return False
    return state["idx"] < len(node.get("lines", []))


def start():
    """初始化一局全新游戏的起始状态。"""
    return {"at": "door", "idx": 0, "flags": {}, "log": [], "cp": {}, "version": 8}


def migrate(book, s):
    """兼容 V0.6 / V0.7 / V0.8 存档，自动补齐字段并修正越界页码，绝不无声清档。"""
    if not isinstance(s, dict) or not isinstance(s.get("flags"), dict):
        return None
    if s.get("version") not in (6, 7, 8):
        return None
    st = copy.deepcopy(s)
    st["version"] = 8
    if not isinstance(st.get("log"), list):
        st["log"] = []
    if not isinstance(st.get("cp"), dict):
        st["cp"] = {}
    at = st.get("at")
    if at == "contact":
        at = "call"
        st["at"] = "call"
        st["idx"] = 0
    if at not in book:
        return None
    lines = book[at]["lines"]
    idx = st.get("idx", 0)
    if not isinstance(idx, int) or idx < 0:
        idx = 0
    if idx > len(lines):
        idx = len(lines)
    if idx == len(lines) and not book[at]["options"] and not book[at].get("end"):
        if book[at].get("to"):
            to = book[at]["to"]
            st["at"] = assess(st["flags"])["end"] if to == "outcome" else to
            st["idx"] = 0
        elif lines:
            st["idx"] = len(lines) - 1
    else:
        st["idx"] = idx
    st = resolve(book, st)
    record_checkpoint(st)
    return st if valid(book, st) else None


def passed(rule, flags):
    """条件表达式求值器（支持 "", "full", "!flag", "a,b,c:3", "k=1"）。"""
    if rule == "full":
        return pressure({"flags": flags}) == 3
    if not rule:
        return True
    if rule.startswith("!"):
        return not passed(rule[1:], flags)
    if ":" in rule:
        keys, number = rule.split(":")
        return sum(bool(flags.get(k)) for k in keys.split(",")) >= int(number)
    if "=" in rule:
        key, value = rule.split("=")
        return flags.get(key) == int(value)
    return bool(flags.get(rule))


def pressure(state):
    """保留兼容：统计三处核心排班/车次/交接全满次数。"""
    return sum(state["flags"].get(k, 0) == 1 for k in ("shift", "train", "work"))


def resolve(book, state):
    """先跳过不满足的分支或已经完成的搜寻，再交给界面。"""
    for _ in range(100):
        scene = book[state["at"]]
        target = next((to for cond, to in scene.get("routes", []) if passed(cond, state["flags"])), None)
        if not target:
            record_checkpoint(state)
            return state
        state.update(at=assess(state["flags"])["end"] if target == "outcome" else target, idx=0)
    raise ValueError("场景存在自动跳转")


def help_text(book, state, step=1):
    """按当前状态和求助次数返回渐进提示，不改变剧情存档。"""
    at = state["at"]
    node = book[at]
    flags = state["flags"]
    if at == "look":
        items = [("cup", "茶几上的水杯"), ("kitchen", "厨房电饭煲"), ("note", "卧室门边"), ("shirt", "阳台旧衬衣")]
        rem = [name for k, name in items if not flags.get(k)]
        done = 4 - len(rem)
        if done < 3:
            need = "一二三"[2 - done]
            return "等饭时看看屋里，还差" + need + "处：" + "、".join(rem) + "。"
        if rem:
            return "已经可以点下方「回去吃饭」，也可以再看看" + rem[0] + "。"
        return "点下方的「回去吃饭」，去餐桌开饭。"
    if at in ("news", "news_retry"):
        if step <= 1:
            return "在合照里找妈妈：找找谁没看镜头，正悄悄往旁边瞟。"
        if step == 2:
            return "她在中间那一排靠左，正侧过头朝右边笑。"
        return "第二排左起第三位就是年轻时的林秀兰（已为你标出）。"
    if at == "outside":
        if not flags.get("voice"):
            return "可以点门右边的门铃进屋，也可以先看陈姨前几天的消息或看看走廊。"
        return "点门右边的门铃进屋，也可以再看看信箱、门牌。"
    if at == "entry":
        if not flags.get("voice"):
            return "可以先看看鞋柜上的蓝边钥匙碟，或直接打开鞋柜换鞋。"
        return "点右下角的鞋柜换鞋进屋。"
    if at == "treasures":
        items = [("badge", "出入证"), ("braid", "辫子"), ("postcard", "明信片")]
        rem = [name for k, name in items if not flags.get(k)]
        need = 2 - (3 - len(rem))
        if need > 0:
            return "在铁盒底层再挑" + ("一" if need == 1 else "两") + "样看看：" + "、".join(rem) + "。"
    if at == "desk":
        return "趁妈妈穿针，可以从线抽屉、账本、旧相册里选一样细看（只能选一样）。"
    if node.get("guide"):
        return node["guide"]
    if node.get("hint"):
        return node["hint"]
    opts = [o["label"] for o in node["options"] if passed(o.get("if"), flags)]
    if opts:
        return "当前可点：" + "、".join(opts)
    return "点对话框继续往下读。"


def view(book, state, always_hint=False, help_step=0):
    """把底层状态 `state` 加工成界面直接可画的渲染模型（ViewModel）。"""
    node = book[state["at"]]
    pos = state["idx"]
    model = dict(node)
    model["line"] = node["lines"][pos] if pos < len(node["lines"]) else None
    opts = [] if model["line"] else [dict(o) for o in node["options"] if passed(o.get("if"), state["flags"])]
    if state["at"] in ("news", "news_retry") and help_step >= 3:
        for o in opts:
            if o["id"] == "foundmom":
                o["icon"] = "inspect"
    model["options"] = opts
    banner = node.get("hint", "")
    if help_step > 0 and not model["line"] and not node.get("end"):
        banner = help_text(book, state, help_step)
    elif always_hint and not banner and not model["line"] and not node.get("end"):
        banner = help_text(book, state, 1)
    model["banner"] = banner
    return model


def _record_line(log, q):
    entry = {"role": q.get("role", ""), "text": q.get("text", "")}
    if not log or log[-1] != entry:
        log.append(entry)
        if len(log) > MAX_LOG:
            del log[:-MAX_LOG]


def advance(book, state, action="next", profile=None, mark_seen=True):
    """推进单步剧情：普通点击只能读下一句；必须完成物件动作或回答才能离开交互页。"""
    node = view(book, state)
    if action == "skip" and node.get("skip"):
        new = copy.deepcopy(state)
        new.update(at=node["skip"], idx=0)
        return resolve(book, new)
    if action == "@finish_letter" and state["at"] in ("A", "read"):
        new = copy.deepcopy(state)
        new.update(at="read_after", idx=0)
        return resolve(book, new)
    new = copy.deepcopy(state)
    if "log" not in new or not isinstance(new["log"], list):
        new["log"] = []
    if node["line"]:
        if action != "next":
            return state
        if mark_seen and isinstance(profile, dict):
            lk = line_key(state)
            seen_list = profile.setdefault("seen", [])
            if lk not in seen_list:
                seen_list.append(lk)
        _record_line(new["log"], node["line"])
        new["idx"] += 1
        if new["idx"] < len(node["lines"]) or book[state["at"]]["options"]:
            return new
        to = node["to"]
    else:
        item = next((o for o in node["options"] if o["id"] == action), None)
        if item is None:
            return state
        new["flags"].update(item.get("set", {}))
        to = item["to"]
    if not to:
        return state
    target = assess(new["flags"])["end"] if to == "outcome" else to
    new.update(at=target, idx=0)
    return resolve(book, new)


def fast_forward(book, state, profile, kb=None, mode="read", limit=200):
    """安全快进引擎：
      - mode='read'：仅跳过已读对白（seen 中存在的行）；
      - mode='all' ：快进至下一互动/选择/探索/重要信件节点（不标记未读为已读）。
      全程不遗漏变量更新、医学卡片解锁、回忆档案收录与关键回溯点记录。
    """
    cur = copy.deepcopy(state)
    count = 0
    last_toast = ""
    seen_set = set(profile.get("seen", [])) if isinstance(profile, dict) else set()
    while count < limit and can_fast(book, cur):
        if mode == "read" and line_key(cur) not in seen_set:
            break
        nxt = advance(book, cur, "next", profile=profile, mark_seen=(mode == "read"))
        if nxt == cur:
            break
        cur = nxt
        t = update_profile(profile, kb, cur["at"], book=book)
        if t:
            last_toast = t
        count += 1
    return cur, count, last_toast


def step_sfx(book, prev_state, next_state, chosen_sfx=None):
    """计算本次推进应播放的动作音效（按钮音效 > 客厅满三处碗筷轻响 > 新场景入场音效）。"""
    if chosen_sfx:
        return chosen_sfx
    if prev_state["at"] != next_state["at"]:
        at = next_state["at"]
        if at == "look":
            now_done = sum(bool(next_state["flags"].get(k)) for k in ("cup", "kitchen", "note", "shirt"))
            if now_done == 3 and not next_state["flags"].get("look_bell"):
                next_state["flags"]["look_bell"] = 1
                return "bowls"
        enter_fx = book[at].get("sfx")
        if enter_fx:
            return enter_fx
    return None


def valid(book, s):
    """校验一份存档字典是否合法且不会越界崩溃。"""
    try:
        if not isinstance(s, dict) or s.get("version") not in (6, 7, 8):
            return False
        if not isinstance(s.get("flags"), dict):
            return False
        at = s["at"]
        if not (0 <= s["idx"] <= len(book[at]["lines"])):
            return False
        v = view(book, s)
        return bool(v["line"] or v["options"] or book[at].get("end"))
    except (KeyError, TypeError, IndexError):
        return False
