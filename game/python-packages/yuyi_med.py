"""余忆 · 医学知识库检索（离线本地 RAG）与用户自配置在线 AI 助手模块。

什么是 RAG（检索增强生成）：
  大模型直接聊医学容易“胡编乱造”。RAG 的做法是先从我们核查过的本地权威资料
  （game/medical_kb.json，源自 WHO / NIA / CDC / Alzheimer's Association / NICE NG97）
  里把最相关的卡片挑出来，再基于这些卡片回答玩家，保证有据可依。

本模块严格区分两个层次：
  1. 离线模式（默认，零网络零密钥）：纯本地二元分词 + 同义词加权检索，直接返回权威卡片与预设解答。
  2. 在线模式（用户自填个人 API）：把检索到的 3 张权威卡片拼入 System Prompt 护栏再调用接口；
     若断网、超时（12秒）或 Key 无效，自动优雅回退到离线检索，绝不崩溃。
"""
import json
import re
import urllib.error
import urllib.request


def _bigrams(text):
    """中文轻量二元分词（Bigram）：把句子拆成相邻两字组合，无需安装 jieba 等第三方分词库。"""
    clean = re.sub(r"[\s，。？！、：；“”‘’「」『』（）()【】《》·\-—,.?!:;]", "", text.lower())
    if len(clean) <= 1:
        return {clean} if clean else set()
    return {clean[i:i + 2] for i in range(len(clean) - 1)}


STOP_PHRASES = (
    "怎么办", "怎么样", "怎么", "如何", "为什么", "为啥", "什么情况", "什么",
    "老人", "老年人", "妈妈", "母亲", "爸爸", "父母", "家人", "家属", "患者",
    "应该", "可以", "能否", "需要", "请问", "一下", "是不是", "有没有", "怎么处理", "学习",
)


def _content_bigrams(text):
    """去除高频泛问词后的实词二元分词，防止“老人/怎么办/如何”造成跨主题误匹配。"""
    t = (text or "").lower()
    for p in STOP_PHRASES:
        t = t.replace(p, " ")
    return _bigrams(t)


def expand_query(kb, query):
    """口语同义词扩展：例如玩家输入“烧焦/煤气”，自动补全“多任务/糊粥/关火”等医学库检索词。"""
    q = query.lower()
    extra = []
    for root, words in kb.get("synonyms", {}).items():
        if root in q or any(w in q for w in words):
            extra.append(root)
            extra.extend(words)
    return q + " " + " ".join(extra)

def triggered_cards(kb, node_id):
    """返回到达某个剧情节点时应当解锁的医学知识卡片 ID 列表。"""
    out = []
    for card in kb.get("cards", []):
        if node_id in card.get("triggers", []):
            out.append(card["id"])
    return out

def search_offline(kb, query, current_card_id=None, top_k=2):
    """离线本地检索：优先精确/高相似匹配预设 QA，其次匹配卡片各章节知识。"""
    raw_q = (query or "").strip()
    if not raw_q:
        return {
            "mode": "offline",
            "matched": False,
            "answer": "请输入你想了解的阿尔茨海默病科普或日常照护问题，或直接点击上方的推荐问题。",
            "sources": [],
        }

    # 1. 先检查是否直接点击了某张卡片下的预设问题
    for card in kb.get("cards", []):
        for item in card.get("qa", []):
            if item["q"].strip() == raw_q:
                return {
                    "mode": "offline",
                    "matched": True,
                    "answer": item["a"],
                    "sources": [f"{card['id']}《{card['title']}》"],
                }

    exp_q = expand_query(kb, raw_q)
    q_bi = _content_bigrams(raw_q)

    # 2. 对所有预设 QA 和卡片做关键词 + 实词二元分词加权打分
    scored_qa = []
    for card in kb.get("cards", []):
        kw_hits = sum(2.8 for kw in card.get("keywords", []) if kw.lower() in exp_q)
        for item in card.get("qa", []):
            qa_bi = _content_bigrams(item["q"] + item["a"])
            overlap = len(q_bi & qa_bi)
            exact_q = len(_content_bigrams(item["q"]) & q_bi) * 2.2
            if kw_hits <= 0 and exact_q <= 0 and overlap < 2:
                continue
            card_bonus = 0.6 if (card["id"] == current_card_id and (kw_hits > 0 or overlap >= 2)) else 0.0
            score = kw_hits + exact_q + overlap * 0.55 + card_bonus
            if score >= 2.6:
                scored_qa.append((score, card, item))

    scored_qa.sort(key=lambda x: x[0], reverse=True)
    if scored_qa and scored_qa[0][0] >= 2.8:
        best_score, best_card, best_item = scored_qa[0]
        ans = best_item["a"]
        srcs = [f"{best_card['id']}《{best_card['title']}》"]
        if len(scored_qa) > 1 and scored_qa[1][1]["id"] != best_card["id"] and scored_qa[1][0] >= best_score * 0.72:
            sec_card, sec_item = scored_qa[1][1], scored_qa[1][2]
            ans += f"\n\n—— 补充参考（{sec_card['title']}）——\n{sec_item['a']}"
            srcs.append(f"{sec_card['id']}《{sec_card['title']}》")
        return {"mode": "offline", "matched": True, "answer": ans, "sources": srcs}

    # 3. 退而匹配卡片整体解释、注意事项与误区
    scored_cards = []
    for card in kb.get("cards", []):
        kw_hits = sum(2.8 for kw in card.get("keywords", []) if kw.lower() in exp_q)
        full_txt = (
            card["title"] + card["explanation"]
            + "".join(card.get("care_tips", []))
            + "".join(card.get("misconceptions", []))
        )
        overlap = len(q_bi & _content_bigrams(full_txt))
        if kw_hits <= 0 and overlap < 2:
            continue
        bonus = 0.5 if (card["id"] == current_card_id and (kw_hits > 0 or overlap >= 2)) else 0.0
        score = kw_hits + overlap * 0.45 + bonus
        if score >= 2.4:
            scored_cards.append((score, card))

    scored_cards.sort(key=lambda x: x[0], reverse=True)
    if scored_cards:
        picked = [c for _, c in scored_cards[:top_k]]
        parts = ["【离线知识库检索结果】"]
        srcs = []
        for c in picked:
            srcs.append(f"{c['id']}《{c['title']}》")
            tips = "；".join(c.get("care_tips", [])[:2])
            misc = c.get("misconceptions", [""])[0]
            parts.append(
                f"● {c['title']}：\n"
                f"  医学解释：{c['explanation']}\n"
                f"  照护建议：{tips}\n"
                f"  常见误区：{misc}"
            )
        parts.append("（注：游戏剧情中的单一行为不能等同于临床诊断；如有现实就医需求请前往医院记忆门诊或神经内科。）")
        return {"mode": "offline", "matched": True, "answer": "\n\n".join(parts), "sources": srcs}

    return {
        "mode": "offline",
        "matched": False,
        "answer": (
            "【离线知识库提示】未在本地医学知识库中检索到与该问题直接匹配的条目。\n"
            "你可以尝试询问：反复问同一个问题、贴便签与钥匙碟、做饭忘关火、迷路与联系卡、记忆门诊就诊准备、遗传风险、走失打 110 或晚期陪伴等话题；"
            "也可以在右上角「接口设置」中填写你自己的兼容 API 开启在线问答。"
        ),
        "sources": [],
    }

def build_rag_messages(kb, query, current_card_id=None):
    """为在线 API 构建基于本地权威医学知识库的受控上下文 Prompt。"""
    exp_q = expand_query(kb, query)
    q_bi = _bigrams(query)
    ranked = []
    for card in kb.get("cards", []):
        kw_hits = sum(2.5 for kw in card.get("keywords", []) if kw.lower() in exp_q)
        overlap = len(q_bi & _bigrams(card["title"] + card["explanation"] + "".join(card.get("care_tips", []))))
        bonus = 2.0 if card["id"] == current_card_id else 0.0
        ranked.append((kw_hits + overlap * 0.5 + bonus, card))
    ranked.sort(key=lambda x: x[0], reverse=True)
    top_cards = [c for _, c in ranked[:3]]

    ctx_blocks = []
    sources = []
    for c in top_cards:
        sources.append(f"{c['id']}《{c['title']}》")
        ctx_blocks.append(
            f"[{c['id']} {c['title']}]\n"
            f"- 对应剧情：{c['story']}\n"
            f"- 医学解释：{c['explanation']}\n"
            f"- 照护注意：{' '.join(c['care_tips'])}\n"
            f"- 误区警示：{' '.join(c['misconceptions'])}\n"
            f"- 权威来源：{'; '.join(c['references'])}"
        )
    system_prompt = (
        "你是互动叙事游戏《余忆》内置的阿尔茨海默病医学科普与照护助手。\n"
        "请严格遵守以下规则：\n"
        "1. 必须优先依据下方【本地权威医学知识库】（源自 WHO、NIA、CDC、Alzheimer's Association、NICE NG97）作答，语气温暖、克制、客观、易懂。\n"
        "2. 严禁给虚构角色划定临床分期，严禁对玩家或其家属下达医学诊断、开具具体处方药剂量或编造偏方。必须提醒单一日常行为不能等同于临床诊断，现实中如有疑虑应前往正规医院神经内科或记忆门诊。\n"
        "3. 若问题超出阿尔茨海默病、认知健康、家庭照护及《余忆》剧情范畴，请礼貌说明本助手仅提供相关医学科普与照护参考。\n\n"
        "【本地权威医学知识库】\n" + "\n\n".join(ctx_blocks)
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": query.strip()},
    ], sources

def normalize_api_url(raw_url):
    """自动补全常见只填根域名的 OpenAI 兼容接口地址（如 https://api.deepseek.com -> .../v1/chat/completions）。"""
    u = (raw_url or "https://api.openai.com/v1/chat/completions").strip()
    if not (u.startswith("http://") or u.startswith("https://")):
        return u
    clean = u.rstrip("/")
    if clean.endswith("/chat/completions"):
        return clean
    if clean.endswith("/v1"):
        return clean + "/chat/completions"
    # 如果只填了域名（路径为空），自动补全 /v1/chat/completions
    parts = clean.split("://", 1)[1]
    if "/" not in parts:
        return clean + "/v1/chat/completions"
    return u


def ask_assistant(kb, query, current_card_id=None, api_cfg=None, timeout=12):
    """统一问答入口：未开启在线模式或未填 Key 时走纯正离线检索；在线失败自动回退离线知识库。"""
    cfg = api_cfg or {}
    online = bool(cfg.get("online")) and bool((cfg.get("api_key") or "").strip())
    if not online:
        return search_offline(kb, query, current_card_id=current_card_id)

    url = normalize_api_url(cfg.get("api_url"))
    model = (cfg.get("model") or "gpt-4o-mini").strip()
    api_key = (cfg.get("api_key") or "").strip()
    messages, sources = build_rag_messages(kb, query, current_card_id=current_card_id)

    payload = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": 600,
    }).encode("utf-8")

    try:
        if not (url.startswith("http://") or url.startswith("https://")):
            raise ValueError("接口地址必须以 http:// 或 https:// 开头")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            reply = (data.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
            if not reply:
                raise ValueError("接口返回了空回答")
            return {
                "mode": "online",
                "matched": True,
                "answer": reply,
                "sources": ["在线 AI 助手 · 参考 " + "、".join(sources)],
            }
    except Exception as exc:
        fallback = search_offline(kb, query, current_card_id=current_card_id)
        code = getattr(exc, "code", None)
        if code == 401:
            reason = "HTTP 401：API Key 无效、未激活或账户余额不足"
        elif code == 404:
            reason = "HTTP 404：接口地址或模型名称不正确（如 DeepSeek 应填 deepseek-chat）"
        elif code == 429:
            reason = "HTTP 429：请求过于频繁或额度不足"
        else:
            reason = str(getattr(exc, "reason", None) or code or exc)
        return {
            "mode": "fallback",
            "matched": fallback["matched"],
            "answer": f"（在线接口连接失败 [{reason}]，已自动回退至本地离线医学知识库）\n\n" + fallback["answer"],
            "sources": fallback["sources"],
        }
