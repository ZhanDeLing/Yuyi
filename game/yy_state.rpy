# Yuyi RenPy ViewModel: saves, profile, AI thread, fast-forward
# ============================================================================
define config.name = "余忆"
define config.version = "0.7"
define config.screen_width = 1280
define config.screen_height = 720
define config.save_directory = "Yuyi-v06"
define config.window_title = "余忆"
define config.rollback_enabled = False
define config.has_autosave = False
define config.has_quicksave = False
define config.quit_action = Quit(confirm=False)
define config.main_menu_music = "music/arrival.mp3"
define build.name = "Yuyi"
define build.directory_name = "Yuyi-0.7"
default persistent.yysave = None
default persistent.yyslots = None
default persistent.yyprofile = None
default persistent.yyapi = None
default persistent.quiet = False
default persistent.bgm_vol = 40
default persistent.sfx_vol = 60
default persistent.large_text = False
default persistent.always_hint = False

init python:
    import builtins as yy_builtin
    import json
    import os
    import time
    import yuyi_core as yc
    import yuyi_med as ym

    novel = json.loads(renpy.file("book.json").read().decode("utf-8"))
    med_kb = json.loads(renpy.file("medical_kb.json").read().decode("utf-8"))
    last_line_done_yy = 0.0

    # 为医学知识与自由问答选择与 song.otf 风格最接近的全字库宋体（优先华文中宋）
    def pick_full_font():
        candidates = [
            "C:/Windows/Fonts/STZHONGS.TTF",
            "C:/Windows/Fonts/simsun.ttc",
            "C:/Windows/Fonts/msyh.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        ]
        for p in candidates:
            if os.path.exists(p):
                return p
        return "SourceHanSansLite.ttf"

    def paste_clip_to_api_yy(field_key):
        """从系统剪贴板粘贴文本到接口配置（解决 Ren'Py 输入框默认不支持 Ctrl+V 的问题）。"""
        txt = ""
        try:
            import ctypes
            CF_UNICODETEXT = 13
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            if user32.OpenClipboard(0):
                try:
                    h = user32.GetClipboardData(CF_UNICODETEXT)
                    if h:
                        p = kernel32.GlobalLock(h)
                        if p:
                            try:
                                txt = ctypes.wstring_at(p)
                            finally:
                                kernel32.GlobalUnlock(h)
                finally:
                    user32.CloseClipboard()
        except Exception:
            txt = ""
        txt = (txt or "").strip()
        if txt:
            yy_api_mem[field_key] = txt
            renpy.notify("已粘贴剪贴板内容")
            renpy.restart_interaction()
        else:
            renpy.notify("剪贴板为空，请先复制后再点粘贴")

    def apply_api_preset_yy(url, model):
        yy_api_mem["api_url"] = url
        yy_api_mem["model"] = model
        yy_api_mem["online"] = True
        save_api_yy()
        renpy.notify("已填入 " + model + " 预设，请粘贴你的 API Key")
        renpy.restart_interaction()

    MED_FONT = pick_full_font()

    yy_med_tab = "cards"
    yy_arc_tab = "endings"
    yy_sel_card = "MK01"
    yy_query_input = ""
    yy_chat_log = []
    yy_toast = ""
    yy_toast_ts = 0.0
    yy_letter_phase = "sealed"
    yy_letter_story = False
    yy_auto_play = False

    def get_slots_yy():
        try:
            arr = json.loads(persistent.yyslots or "null")
            if isinstance(arr, yy_builtin.list):
                return (arr + [None, None, None])[:3]
        except Exception:
            pass
        return [None, None, None]

    def save_slot_yy(idx, st):
        arr = get_slots_yy()
        arr[idx] = {"state": st, "time": time.time()} if st else None
        persistent.yyslots = json.dumps(arr, ensure_ascii=False)
        renpy.save_persistent()

    def load_slot_yy(idx):
        arr = get_slots_yy()
        entry = arr[idx]
        if entry and isinstance(entry, yy_builtin.dict):
            return yc.migrate(novel, entry.get("state"))
        return None

    def yy_title_restore(st):
        if st is None:
            renpy.notify("无法读取该进度")
            return
        checkpoint(st)
        renpy.run(Start("again"))

    def erase_all_yy():
        persistent.yysave = None
        persistent.yyslots = None
        persistent.yyprofile = None
        renpy.save_persistent()

    yy_api_mem = {
        "online": False,
        "api_url": "https://api.openai.com/v1/chat/completions",
        "model": "gpt-4o-mini",
        "api_key": "",
        "remember": False,
    }
    try:
        if persistent.yyapi:
            saved_api = json.loads(persistent.yyapi)
            if isinstance(saved_api, yy_builtin.dict):
                yy_api_mem.update(saved_api, remember=True)
    except Exception:
        pass

    def get_profile_yy():
        try:
            p = json.loads(persistent.yyprofile or "null")
            if isinstance(p, yy_builtin.dict):
                p.setdefault("unlocked_cards", [])
                p.setdefault("read_cards", [])
                p.setdefault("archives", [])
                p.setdefault("collection", [])
                p.setdefault("seen", [])
                return p
        except Exception:
            pass
        return yc.default_profile()

    def save_profile_yy(p):
        persistent.yyprofile = json.dumps(p, ensure_ascii=False)
        renpy.save_persistent()

    def check_unlocks_yy(node_id):
        global yy_toast, yy_toast_ts, yy_sel_card
        p = get_profile_yy()
        t = yc.update_profile(p, med_kb, node_id, book=novel)
        save_profile_yy(p)
        if t:
            yy_toast = t
            yy_toast_ts = time.monotonic() + 2.8
            if p["unlocked_cards"]:
                yy_sel_card = p["unlocked_cards"][-1]

    def unread_med_yy():
        return yc.unread_count(get_profile_yy())

    def open_med_yy(cid=None):
        global yy_sel_card, yy_toast
        p = get_profile_yy()
        if cid:
            yy_sel_card = cid
        elif p["unlocked_cards"]:
            unread = [x for x in p["unlocked_cards"] if x not in p["read_cards"]]
            yy_sel_card = unread[0] if unread else p["unlocked_cards"][-1]
        if yy_sel_card in p["unlocked_cards"] and yy_sel_card not in p["read_cards"]:
            p["read_cards"].append(yy_sel_card)
            save_profile_yy(p)
        yy_toast = ""
        renpy.show_screen("med_yy")

    def select_med_card_yy(cid):
        global yy_sel_card
        yy_sel_card = cid
        p = get_profile_yy()
        if cid in p["unlocked_cards"] and cid not in p["read_cards"]:
            p["read_cards"].append(cid)
            save_profile_yy(p)

    yy_ai_busy = False

    def _ask_med_worker_yy(q, sel_card, api_snap):
        global yy_ai_busy
        try:
            res = ym.ask_assistant(med_kb, q, current_card_id=sel_card, api_cfg=api_snap)
        except Exception:
            res = ym.search_offline(med_kb, q, current_card_id=sel_card)
        yy_chat_log.append((q, res))
        yy_ai_busy = False
        renpy.restart_interaction()

    def ask_med_yy(q_text=None):
        global yy_query_input, yy_ai_busy
        q = (q_text if q_text is not None else yy_query_input).strip()
        if not q or yy_ai_busy:
            return
        if q_text is None:
            yy_query_input = ""
        if yy_api_mem.get("online") and (yy_api_mem.get("api_key") or "").strip():
            yy_ai_busy = True
            api_snap = dict(yy_api_mem)
            renpy.invoke_in_thread(_ask_med_worker_yy, q, yy_sel_card, api_snap)
            return
        res = ym.ask_assistant(med_kb, q, current_card_id=yy_sel_card, api_cfg=yy_api_mem)
        yy_chat_log.append((q, res))

    def save_api_yy():
        if yy_api_mem.get("remember"):
            persistent.yyapi = json.dumps({
                "online": yy_api_mem["online"],
                "api_url": yy_api_mem["api_url"],
                "model": yy_api_mem["model"],
                "api_key": yy_api_mem["api_key"],
            }, ensure_ascii=False)
        else:
            persistent.yyapi = None
        renpy.save_persistent()

    def clear_api_yy():
        yy_api_mem["online"] = False
        yy_api_mem["api_key"] = ""
        yy_api_mem["remember"] = False
        persistent.yyapi = None
        renpy.save_persistent()

    def open_letter_yy(from_story=False):
        global yy_letter_phase, yy_letter_story
        yy_letter_phase = "sealed"
        yy_letter_story = from_story
        p = get_profile_yy()
        if "letter_full" not in p["archives"]:
            p["archives"].append("letter_full")
            save_profile_yy(p)
        renpy.show_screen("letter_yy")

    def apply_yyaudio():
        if persistent.bgm_vol is None:
            persistent.bgm_vol = 40
        if persistent.sfx_vol is None:
            persistent.sfx_vol = 60
        preferences.set_mute("music", bool(persistent.quiet or persistent.bgm_vol <= 0))
        preferences.set_mute("sfx", bool(persistent.quiet or persistent.sfx_vol <= 0))
        preferences.set_volume("music", max(0, min(100, int(persistent.bgm_vol))) / 100.0)
        preferences.set_volume("sfx", max(0, min(100, int(persistent.sfx_vol))) / 100.0)

    def adj_yybgm(delta):
        persistent.quiet = False
        persistent.bgm_vol = max(0, min(100, int(persistent.bgm_vol or 0) + delta))
        apply_yyaudio()

    def adj_yysfx(delta):
        persistent.quiet = False
        persistent.sfx_vol = max(0, min(100, int(persistent.sfx_vol or 0) + delta))
        apply_yyaudio()
        if persistent.sfx_vol > 0:
            renpy.sound.play("sfx/tap.mp3")

    def toggle_yysound():
        persistent.quiet = not persistent.quiet
        if not persistent.quiet and persistent.bgm_vol <= 0 and persistent.sfx_vol <= 0:
            persistent.bgm_vol = 40
            persistent.sfx_vol = 60
        apply_yyaudio()

    def toggle_yyhint():
        persistent.always_hint = not persistent.always_hint

    def toggle_yyfont():
        persistent.large_text = not persistent.large_text

    def checkpoint(s):
        persistent.yysave = json.dumps(s, ensure_ascii=False)
        renpy.save_persistent()

    def replay():
        try:
            raw = json.loads(persistent.yysave or "null")
            st = yc.migrate(novel, raw)
            if st is not None:
                return st
        except Exception:
            pass
        return None

    def position_yy(o):
        return (int(o["x"] * 12.8), int(o["y"] * 7.2))

    def size_yy(o):
        w = int(o["w"] * 12.8) if o.get("w") else 91
        h = int(o["h"] * 7.2) if o.get("h") else 112
        return (w, h)

    def overlay_yy(k, w):
        path = "art/" + k + ".png"
        iw, ih = renpy.image_size(path)
        return Transform(path, xysize=(int(12.8 * w), int(12.8 * w * ih / iw)))

    def cover_bg_yy(path):
        iw, ih = renpy.image_size(path)
        scale = max(1280.0 / iw, 720.0 / ih)
        return Transform(path, xysize=(int(round(iw * scale)), int(round(ih * scale))), align=(0.5, 0.5))

    def find_action(v, a):
        return next((o["sfx"] for o in v["options"] if o["id"] == a), None)

    build.classify("game/art/**.svg", None)
    build.classify("game/art/actors/**", None)
    build.classify("game/python-packages/**.py", "all")
    build.classify("mobile/**", None)
    build.classify("*.py", None)
    build.classify("requirements.txt", None)
    build.classify("docs/**", None)
    build.classify("tests/**", None)
    build.classify("**.pyc", None)
    build.classify("**.log", None)
    build.classify("**.bak", None)

# ---------- 样式表（全站统一使用系统全字库华文中宋 MED_FONT，任意汉字三端均不缺字） ----------
