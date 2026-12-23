# ============================================================================
# 《余忆》Ren'Py 8.6.2 主演出入口（正式桌面版）
# 结构导航：
#   1. 顶部 define/default：游戏名、1280x720 画布尺寸、持久设置与音量默认值
#   2. init python：加载 book.json 与 medical_kb.json，衔接 yuyi_core / yuyi_med
#   3. style & transform：全局奶油暖棕样式与信纸展开动画
#   4. screen 界面层：标题页 / 信封信纸 / 回忆档案 / 医学助手 / 最近对白 / 暂停设置 / 主舞台
#   5. label start / read_yy：游戏主循环（存盘 -> 计算视图 -> 切配乐 -> 等点击 -> 推进状态）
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
style default:
    font MED_FONT
    color "#3f3029"
    language "eastasian"
    size 27
style yy_button:
    background Solid("#fff5e9ed")
    hover_background Solid("#604838")
    insensitive_background Solid("#fff5e97b")
    padding (16, 7)
    yminimum 46
style yy_button_text:
    color "#493629"
    hover_color "#fff8ec"
    insensitive_color "#8d7968"
    size 24
    align (.5, .5)
style vscrollbar:
    xsize 10
    base_bar Solid("#eadbca")
    thumb Solid("#9a7d68")
    hover_thumb Solid("#604838")
style scrollbar:
    ysize 10
    base_bar Solid("#eadbca")
    thumb Solid("#9a7d68")
    hover_thumb Solid("#604838")
style main_med_button_text is yy_button_text:
    font MED_FONT
    size 24
style pause_btn is yy_button:
    padding (14, 6)
    yminimum 44
style pause_btn_text is yy_button_text:
    font MED_FONT
    size 20
style med_text is default:
    font MED_FONT
    size 18
    color "#3d2d23"
style med_button is yy_button:
    padding (14, 6)
    yminimum 38
style med_button_text is yy_button_text:
    font MED_FONT
    size 18
style small_button is yy_button:
    padding (12, 6)
    yminimum 43
style small_button_text is yy_button_text:
    font MED_FONT
    size 19

transform env_open_anim:
    yoffset 0 alpha 1.0
    easein 0.45 yoffset -60 alpha 0.0

transform paper_unfold_anim:
    yzoom 0.35 yoffset 40 alpha 0.0
    easeout 0.48 yzoom 1.0 yoffset 0 alpha 1.0

# ---------- 独立界面层（Screens） ----------
screen confirm(message, yes_action, no_action):
    modal True
    zorder 200
    add Solid("#24191199")
    frame:
        align (.5, .5)
        xsize 620
        padding (32, 26)
        background Solid("#fff7ee")
        vbox:
            spacing 18
            xfill True
            text message style "med_text" size 21 xalign .5 text_align .5
            hbox:
                xalign .5
                spacing 24
                textbutton "取消" style "pause_btn" text_style "pause_btn_text" xsize 180 action no_action
                textbutton "确认" style "pause_btn" text_style "pause_btn_text" xsize 180 action yes_action
    key "game_menu" action no_action

screen credit():
    text "部分 AI 生成" size 17 color "#413126" outlines [(2, "#fff6e9c0", 0, 0)] pos (18, 13)

screen main_menu():
    tag menu
    $ unread = unread_med_yy()
    on "show" action Function(apply_yyaudio)
    add cover_bg_yy("art/bg/cover.png")
    use credit
    text "余 忆" size 104 pos (137, 74) color "#49362a"
    text "六楼  ·  二单元  ·  602" size 23 pos (144, 224)
    text "三年没回家，门上的钥匙与她想亲口说的话" size 20 pos (144, 260) color "#6b5344"
    vbox:
        pos (144, 308)
        spacing 10
        style_prefix "yy"
        textbutton "开始游戏" style "yy_button" text_style "main_med_button_text" xsize 268 yminimum 48 action Start()
        textbutton "继续游戏" style "yy_button" text_style "main_med_button_text" xsize 268 yminimum 48 sensitive replay() is not None action Start("again")
        textbutton ("医学知识  ·" if unread > 0 else "医学知识") style "yy_button" text_style "main_med_button_text" xsize 268 yminimum 48 action Function(open_med_yy)
        textbutton "回忆档案" style "yy_button" text_style "main_med_button_text" xsize 268 yminimum 48 action Show("archives_yy")
        textbutton "设置与说明" style "yy_button" text_style "main_med_button_text" xsize 268 yminimum 48 action Show("pause_yy", home=True)
        textbutton "退出" style "yy_button" text_style "main_med_button_text" xsize 268 yminimum 48 action Quit(confirm=False)

screen letter_yy():
    modal True
    zorder 120
    on "show" action SetVariable("yy_auto_play", False)
    $ lc = yc.LETTER_CONTENT
    add Solid("#241911a8")
    if yy_letter_phase == "sealed":
        frame:
            align (.5, .47)
            xsize 490
            ysize 290
            padding (28, 24)
            background Solid("#e6cba8")
            button:
                xfill True
                yfill True
                background None
                action [Play("sound", "sfx/paper.mp3"), SetVariable("yy_letter_phase", "paper")]
            frame:
                align (1.0, 0.0)
                xsize 64
                ysize 70
                background Solid("#f9f1e4")
                text "旧邮票" style "med_text" size 14 align (.5, .5) color "#7c5b43"
            vbox:
                pos (12, 82)
                spacing 14
                text lc["envelope_to"] size 32 color "#4b382b"
                text lc["envelope_addr"] style "med_text" size 16 color "#6e6258"
        frame:
            align (.5, .81)
            padding (18, 8)
            background Solid("#fff6ea")
            text "轻触信封封口，展开妈妈写的信" style "med_text" size 19
        if not yy_letter_story:
            textbutton "返回" style "med_button" text_style "med_button_text" align (.5, .91) xsize 180 action Hide("letter_yy")
    else:
        frame:
            at paper_unfold_anim
            align (.5, .5)
            xsize 820
            ysize 646
            padding (38, 26)
            background Solid("#fffbf2")
            vbox:
                spacing 10
                xfill True
                hbox:
                    spacing 12
                    text "{s}小满{/s}" size 20 color "#9b8877"
                    text "{s}周小满{/s}" size 20 color "#9b8877"
                    text lc["salutation"] size 24 color "#3c2d23"
                viewport:
                    xfill True
                    ysize 476
                    scrollbars "vertical"
                    mousewheel True
                    draggable True
                    vbox:
                        spacing 12
                        xfill True
                        for para in lc["paragraphs"]:
                            text ("　　" + para) size (23 if persistent.large_text else 20) line_spacing 6
                        hbox:
                            xalign .94
                            spacing 6
                            text lc["sign_mom"] size 23
                            text "●" style "med_text" size 12 color "#264e86" yalign .85
                            text ("　" + lc["sign_name"]) size 23
                if yy_letter_story:
                    textbutton "把信轻轻铺平（继续剧情）" style "med_button" text_style "med_button_text" xsize 340 xalign .5 action [Play("sound", "sfx/paper.mp3"), Hide("letter_yy"), Return("@finish_letter")]
                else:
                    textbutton "折好收起" style "med_button" text_style "med_button_text" xsize 260 xalign .5 action [Play("sound", "sfx/paper.mp3"), Hide("letter_yy")]

screen archives_yy(cur_state=None):
    modal True
    zorder 112
    on "show" action SetVariable("yy_auto_play", False)
    $ prof = get_profile_yy()
    $ unlocked = set(prof.get("archives", []))
    $ coll = set(prof.get("collection", []))
    $ st_use = cur_state or replay()
    add Solid("#2c211988")
    frame:
        align (.5, .5)
        xsize 960
        ysize 640
        padding (28, 20)
        background Solid("#fff7ee")
        vbox:
            spacing 10
            xfill True
            hbox:
                xfill True
                spacing 10
                text ("回忆档案（已发现结局 " + str(len(coll)) + "/4）") style "med_text" size 23 yalign .5
                textbutton ("结局收藏 " + str(len(coll)) + "/4") style "med_button" text_style "med_button_text" action SetVariable("yy_arc_tab", "endings")
                textbutton "抉择回溯" style "med_button" text_style "med_button_text" action SetVariable("yy_arc_tab", "flow")
                textbutton "旧物与信件" style "med_button" text_style "med_button_text" action SetVariable("yy_arc_tab", "items")
                textbutton "返回" style "med_button" text_style "med_button_text" xalign 1.0 action Hide("archives_yy")
            viewport:
                xsize 896
                ysize 530
                scrollbars "vertical"
                mousewheel True
                draggable True
                vbox:
                    spacing 12
                    xsize 878
                    if yy_arc_tab == "endings":
                        for em in yc.ENDINGS_META:
                            $ opened = em["id"] in coll
                            frame:
                                xfill True
                                padding (14, 10)
                                background Solid("#fffdf9")
                                vbox:
                                    spacing 6
                                    text (("结局 " + em["id"] + " · 《" + em["title"] + "》") if opened else "未解锁结局（？？？）") style "med_text" size 19 color "#8c4b32"
                                    if opened:
                                        add Transform(em["bg"], xysize=(384, 216))
                                        text em["epilogue"] style "med_text" size 16
                                    else:
                                        text ("探索提示：" + em["clue"]) style "med_text" size 16 color "#7a5640"
                    elif yy_arc_tab == "flow":
                        $ mm = yc.assess(st_use.get("flags", {}) if st_use else {})
                        frame:
                            xfill True
                            padding (14, 10)
                            background Solid("#fbf2e7")
                            vbox:
                                spacing 4
                                text ("小满的焦躁 " + str(mm["tension"]) + "/5   独自承担 " + str(mm["burden"]) + "/4   停下倾听 " + str(mm["listen"]) + "/4（源自组员 A 姚诗语构想，仅用于故事分支）") style "med_text" size 16
                                if not st_use:
                                    text "尚未开始本轮游玩，下面预览 9 个关键抉择节点；推进剧情经过后会自动点亮。" style "med_text" size 15 color "#7a5640"
                        $ cp_d = (st_use.get("cp") or {}) if st_use else {}
                        for ck, ch, title in yc.CHECKPOINT_ORDER:
                            $ has = ck in cp_d
                            textbutton (ch + " · " + title + ("（点击回溯重选）" if has else "（尚未到达）")) style "med_button" text_style "med_button_text" xfill True sensitive has action (Function(yy_title_restore, yc.jump_checkpoint(novel, st_use, ck)) if cur_state is None and has else [Hide("archives_yy"), Return("@jump:" + ck)])
                    else:
                        for item in yc.ARCHIVES_META:
                            $ is_un = item["id"] in unlocked
                            frame:
                                xfill True
                                padding (16, 12)
                                background Solid("#fffdf9")
                                vbox:
                                    spacing 6
                                    text (("【已收录】" if is_un else "【尚未在剧情中遇到】") + item["title"] + "（" + item["when"] + "）") style "med_text" size 19 color "#8c4b32"
                                    text (item["summary"] if is_un else "推进对应章节或支线后自动收录。") style "med_text" size 17
                                    if is_un and item["kind"] == "letter":
                                        textbutton "重温开信动画与手写信纸原件" style "med_button" text_style "med_button_text" action [Hide("archives_yy"), Function(open_letter_yy, False)]
                                    if is_un and item["kind"] == "audio":
                                        textbutton "试听渡轮汽笛声" style "med_button" text_style "med_button_text" action Play("sound", "sfx/ferry.mp3")
    key "game_menu" action Hide("archives_yy")

screen saves_yy(cur_state=None):
    modal True
    zorder 114
    on "show" action SetVariable("yy_auto_play", False)
    $ sl = get_slots_yy()
    add Solid("#2c211988")
    frame:
        align (.5, .5)
        xsize 820
        ysize 560
        padding (28, 22)
        background Solid("#fff7ee")
        vbox:
            spacing 12
            xfill True
            hbox:
                xfill True
                text "存档与读档（结局收藏独立永久保留）" style "med_text" size 22 yalign .5
                textbutton "返回" style "med_button" text_style "med_button_text" xalign 1.0 action Hide("saves_yy")
            for idx in range(3):
                $ ent = sl[idx]
                frame:
                    xfill True
                    padding (14, 10)
                    background Solid("#fffdf9")
                    hbox:
                        xfill True
                        spacing 12
                        text ("手动存档 " + str(idx + 1) + (" · 已保存" if ent else " · 空存档位")) style "med_text" size 18 yalign .5 xsize 360
                        if cur_state:
                            if ent:
                                textbutton "覆盖保存" style "med_button" text_style "med_button_text" action Confirm("确认覆盖手动存档 " + str(idx + 1) + " 吗？原有记录将被替换。", yes=Function(save_slot_yy, idx, cur_state))
                            else:
                                textbutton "保存" style "med_button" text_style "med_button_text" action Function(save_slot_yy, idx, cur_state)
                        textbutton "读取" style "med_button" text_style "med_button_text" sensitive (ent is not None) action (Function(yy_title_restore, load_slot_yy(idx)) if cur_state is None else [Hide("saves_yy"), Return("@load:" + str(idx))])
                        if ent:
                            textbutton "删除" style "med_button" text_style "med_button_text" action Confirm("确认删除手动存档 " + str(idx + 1) + " 吗？删除后无法恢复。", yes=Function(save_slot_yy, idx, None))
            textbutton "清空所有进度（存档与结局收藏）" style "med_button" text_style "med_button_text" xalign .5 action Confirm("确认清空所有存档、手记和结局收藏吗？此操作无法撤销。", yes=[Function(erase_all_yy), Hide("saves_yy"), MainMenu(confirm=False)])
    key "game_menu" action Hide("saves_yy")

screen med_yy():
    modal True
    zorder 115
    on "show" action SetVariable("yy_auto_play", False)
    $ prof = get_profile_yy()
    $ unlocked = prof.get("unlocked_cards", [])
    $ read_set = set(prof.get("read_cards", []))
    $ cur_card = next((c for c in med_kb["cards"] if c["id"] == yy_sel_card), med_kb["cards"][0])
    add Solid("#2c211990")
    frame:
        align (.5, .5)
        xsize 1140
        ysize 664
        padding (22, 16)
        background Solid("#fff7ee")
        vbox:
            spacing 10
            xfill True
            hbox:
                xfill True
                spacing 12
                text ("医学知识与照护助手（" + str(len(unlocked)) + "/" + str(len(med_kb["cards"])) + " 已解锁）") style "med_text" size 22 yalign .5
                textbutton "知识卡片与问答" style "med_button" text_style "med_button_text" action SetVariable("yy_med_tab", "cards")
                textbutton ("接口设置（在线已启用）" if (yy_api_mem["online"] and yy_api_mem["api_key"]) else "接口设置（离线模式）") style "med_button" text_style "med_button_text" action SetVariable("yy_med_tab", "cfg")
                textbutton "返回游戏" style "med_button" text_style "med_button_text" xalign 1.0 action Hide("med_yy")
            if yy_med_tab == "cfg":
                frame:
                    xfill True
                    ysize 575
                    padding (22, 18)
                    background Solid("#fffdf9")
                    vbox:
                        spacing 12
                        text "1. 离线模式（默认推荐）：100% 使用本地内置权威医学知识库（WHO / NIA / CDC / Alzheimer's Association / NICE NG97），无需联网。" style "med_text" size 17
                        text "2. 在线模式（可选）：仅使用你自行填写的个人兼容 API。提问时自动先检索本地医学库作为上下文护栏；断网自动回退离线知识库。" style "med_text" size 17
                        hbox:
                            spacing 12
                            text "运行模式：" style "med_text" yalign .5
                            textbutton ("在线 AI 模式（点击切回离线）" if yy_api_mem["online"] else "离线知识库模式（点击开启在线）") style "med_button" text_style "med_button_text" action [SetDict(yy_api_mem, "online", not yy_api_mem["online"]), Function(save_api_yy)]
                        hbox:
                            spacing 10
                            text "快捷预设：" style "med_text" yalign .5 xsize 100
                            textbutton "DeepSeek" style "med_button" text_style "med_button_text" action Function(apply_api_preset_yy, "https://api.deepseek.com/v1/chat/completions", "deepseek-chat")
                            textbutton "通义千问" style "med_button" text_style "med_button_text" action Function(apply_api_preset_yy, "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions", "qwen-plus")
                            textbutton "智谱 GLM" style "med_button" text_style "med_button_text" action Function(apply_api_preset_yy, "https://open.bigmodel.cn/api/paas/v4/chat/completions", "glm-4-flash")
                            textbutton "Kimi" style "med_button" text_style "med_button_text" action Function(apply_api_preset_yy, "https://api.moonshot.cn/v1/chat/completions", "moonshot-v1-8k")
                        hbox:
                            spacing 10
                            text "接口地址：" style "med_text" yalign .5 xsize 100
                            frame:
                                xsize 690
                                padding (10, 6)
                                background Solid("#f5ebe0")
                                input value DictInputValue(yy_api_mem, "api_url") style "med_text" length 120
                            textbutton "粘贴" style "med_button" text_style "med_button_text" xsize 90 action Function(paste_clip_to_api_yy, "api_url")
                        hbox:
                            spacing 10
                            text "模型名称：" style "med_text" yalign .5 xsize 100
                            frame:
                                xsize 420
                                padding (10, 6)
                                background Solid("#f5ebe0")
                                input value DictInputValue(yy_api_mem, "model") style "med_text" length 60
                        hbox:
                            spacing 10
                            text "API Key：" style "med_text" yalign .5 xsize 100
                            frame:
                                xsize 690
                                padding (10, 6)
                                background Solid("#f5ebe0")
                                input value DictInputValue(yy_api_mem, "api_key") mask "*" style "med_text" length 140
                            textbutton "粘贴" style "med_button" text_style "med_button_text" xsize 90 action Function(paste_clip_to_api_yy, "api_key")
                        hbox:
                            spacing 14
                            textbutton ("已勾选：仅在本机记住配置" if yy_api_mem["remember"] else "默认：仅本次运行有效") style "med_button" text_style "med_button_text" action [SetDict(yy_api_mem, "remember", not yy_api_mem["remember"]), Function(save_api_yy)]
                            textbutton "保存设置" style "med_button" text_style "med_button_text" action Function(save_api_yy)
                            textbutton "一键清除本机 Key" style "med_button" text_style "med_button_text" action Function(clear_api_yy)
            else:
                hbox:
                    spacing 14
                    ysize 580
                    frame:
                        xsize 250
                        yfill True
                        padding (8, 8)
                        background Solid("#fbf0e3")
                        viewport:
                            xsize 234
                            ysize 560
                            scrollbars "vertical"
                            mousewheel True
                            vbox:
                                spacing 6
                                xsize 218
                                for c in med_kb["cards"]:
                                    $ is_un = c["id"] in unlocked
                                    $ dot = "● " if (is_un and c["id"] not in read_set) else ""
                                    $ lbl = dot + c["id"] + " · " + (c["title"] if is_un else "待解锁（可查阅）")
                                    textbutton lbl style "med_button" text_style "med_button_text" xfill True action Function(select_med_card_yy, c["id"])
                    viewport:
                        xsize 830
                        ysize 576
                        scrollbars "vertical"
                        mousewheel True
                        draggable True
                        vbox:
                            spacing 10
                            xsize 812
                            frame:
                                xfill True
                                padding (12, 8)
                                background Solid("#fdf0ea")
                                text med_kb["meta"]["disclaimer"] style "med_text" size 15 color "#7c422c"
                            frame:
                                xfill True
                                padding (14, 10)
                                background Solid("#fffdf9")
                                vbox:
                                    spacing 6
                                    text (cur_card["id"] + " · " + cur_card["title"]) style "med_text" size 21 color "#8c4b32"
                                    text ("【对应剧情】" + cur_card["story"]) style "med_text" size 16
                                    text ("【医学解释】" + cur_card["explanation"]) style "med_text" size 16
                                    for m in cur_card["manifestations"]:
                                        text ("• 表现：" + m) style "med_text" size 16
                                    for t in cur_card["care_tips"]:
                                        text ("• 照护：" + t) style "med_text" size 16
                                    for mis in cur_card["misconceptions"]:
                                        text ("• " + mis) style "med_text" size 16 color "#7a3b26"
                                    text ("参考来源：" + " ｜ ".join(cur_card["references"])) style "med_text" size 14 color "#6e5849"
                            frame:
                                xfill True
                                padding (14, 10)
                                background Solid("#fffdf9")
                                vbox:
                                    spacing 8
                                    text "医学科普问答（点击推荐问题或输入提问）：" style "med_text" size 18 color "#8c4b32"
                                    for qa_item in cur_card.get("qa", []):
                                        textbutton qa_item["q"] style "med_button" text_style "med_button_text" xfill True action Function(ask_med_yy, qa_item["q"])
                                    hbox:
                                        spacing 10
                                        frame:
                                            xsize 660
                                            padding (10, 7)
                                            background Solid("#f5ebe0")
                                            input value VariableInputValue("yy_query_input") style "med_text" length 80
                                        textbutton "提问" style "med_button" text_style "med_button_text" xsize 110 action Function(ask_med_yy)
                                    for uq, ares in yy_chat_log[-6:]:
                                        frame:
                                            xfill True
                                            padding (10, 8)
                                            background Solid("#f5e9da")
                                            vbox:
                                                spacing 4
                                                text ("问：" + uq) style "med_text" size 16 color "#5d3b28"
                                                text ares["answer"] style "med_text" size 16
    key "game_menu" action Hide("med_yy")

screen history_yy(entries):
    modal True
    zorder 105
    on "show" action SetVariable("yy_auto_play", False)
    $ lsz = 26 if persistent.large_text else 23
    add Solid("#34251d77")
    frame:
        align (.5, .5)
        xsize 920
        ysize 610
        padding (34, 24)
        background Solid("#fff4e9")
        vbox:
            spacing 10
            xfill True
            text "最近对白" size 34 xalign .5
            viewport:
                xfill True
                ysize 460
                scrollbars "vertical"
                mousewheel True
                draggable True
                yinitial 1.0
                vbox:
                    spacing 10
                    xfill True
                    if not entries:
                        text "暂无已读对白。" size lsz color "#7a6556"
                    else:
                        for item in entries[-12:]:
                            vbox:
                                spacing 2
                                if item.get("role"):
                                    text item["role"] size 20 color "#90563c" bold True
                                text item.get("text", "") size lsz
            textbutton "返回" style "yy_button" text_style "yy_button_text" xsize 320 xalign .5 action Hide("history_yy")
    key "game_menu" action Hide("history_yy")

screen pause_yy(home=False, skip_to="", entries=()):
    modal True
    zorder 99
    on "show" action SetVariable("yy_auto_play", False)
    $ bv = 0 if persistent.quiet else int(persistent.bgm_vol or 0)
    $ sv = 0 if persistent.quiet else int(persistent.sfx_vol or 0)
    $ unread = unread_med_yy()
    add Solid("#34251d66")
    frame:
        align (.5, .5)
        xsize 780
        padding (30, 18)
        background Solid("#fff4e9")
        vbox:
            spacing 8
            xfill True
            style_prefix "pause_btn"
            text "设置与说明" style "med_text" size 30 xalign .5
            text "组长/程序：占德龄 ｜ 原创剧本：姚诗语 ｜ 美术：杜紫云（部分 AI 辅助，故事虚构，不能用于诊断）" style "med_text" size 15 xalign .5
            hbox:
                xalign .5
                spacing 12
                text "配乐音量" style "med_text" size 20 yalign .5 xsize 110
                textbutton "－" xsize 62 action Function(adj_yybgm, -10)
                text ("[bv]%" if bv > 0 else "关") style "med_text" size 20 yalign .5 xsize 86 text_align .5 xalign .5
                textbutton "＋" xsize 62 action Function(adj_yybgm, 10)
                textbutton ("全部静音：开" if persistent.quiet else "全部静音：关") xsize 215 action Function(toggle_yysound)
            hbox:
                xalign .5
                spacing 12
                text "动作声音" style "med_text" size 20 yalign .5 xsize 110
                textbutton "－" xsize 62 action Function(adj_yysfx, -10)
                text ("[sv]%" if sv > 0 else "关") style "med_text" size 20 yalign .5 xsize 86 text_align .5 xalign .5
                textbutton "＋" xsize 62 action Function(adj_yysfx, 10)
                textbutton ("对白字号：大字" if persistent.large_text else "对白字号：标准") xsize 215 action Function(toggle_yyfont)
            hbox:
                xalign .5
                spacing 12
                textbutton ("探索提示：一直打开" if persistent.always_hint else "探索提示：按需查看") xsize 332 action Function(toggle_yyhint)
                textbutton "切换全屏" xsize 215 action Preference("display", "toggle")
            hbox:
                xalign .5
                spacing 12
                textbutton ("医学知识  ·" if unread > 0 else "医学知识与 AI 助手") xsize 273 action [Hide("pause_yy"), Function(open_med_yy)]
                textbutton "存档与读档" xsize 274 action [Hide("pause_yy"), Show("saves_yy", cur_state=None if home else yy_state)]
            hbox:
                xalign .5
                spacing 12
                textbutton "回忆档案（结局收藏）" xsize 273 action [Hide("pause_yy"), SetVariable("yy_arc_tab", "endings"), Show("archives_yy", cur_state=None if home else yy_state)]
                textbutton "抉择回溯" xsize 274 action [Hide("pause_yy"), SetVariable("yy_arc_tab", "flow"), Show("archives_yy", cur_state=None if home else yy_state)]
            if not home:
                hbox:
                    xalign .5
                    spacing 12
                    textbutton "最近对白" xsize (273 if skip_to else 559) action Show("history_yy", entries=entries)
                    if skip_to:
                        textbutton "略过这段" xsize 274 action [Hide("pause_yy"), Return("skip")]
                hbox:
                    xalign .5
                    spacing 12
                    textbutton "从头开始" xsize 273 action [Hide("pause_yy"), Jump("start")]
                    textbutton "回到标题" xsize 274 action [Hide("pause_yy"), MainMenu(confirm=False)]
            textbutton "返回游戏" xsize 559 xalign .5 action Hide("pause_yy")
    key "game_menu" action Hide("pause_yy")

screen stage_yy(v, entries=(), at_id=""):
    modal True
    $ q = v["line"]
    $ c = [o for o in v["options"] if not o["x"]]
    $ mixed = any(o["x"] for o in v["options"])
    $ dsize = 31 if persistent.large_text else 28
    $ hsize = 25 if persistent.large_text else 22
    $ unread = unread_med_yy()
    add cover_bg_yy(v["bg"])
    for k, x, y, w in v["layer"]:
        add overlay_yy(k, w) anchor (.5, .5) pos (int(x * 12.8), int(y * 7.2))
    if q:
        button:
            xfill True
            yfill True
            background None
            action Return("next")
        key "K_SPACE" action Return("next")
        key "K_RETURN" action Return("next")
        key "K_m" action Show("med_yy")
        key "K_h" action Show("archives_yy", cur_state=yy_state)
        key "K_s" action Show("saves_yy", cur_state=yy_state)
        key "K_l" action Show("history_yy", entries=entries)
        if yc.can_fast(novel, yy_state):
            key "K_a" action Return("@auto")
            key "K_f" action Return("@fast")
        add Transform("art/ui/dialogue.png", xysize=(1056, 142)) pos (112, 558)
        if q["face"]:
            add Transform("art/faces/" + q["face"] + ".png", xysize=(154, 154)) pos (130, 537)
        $ left = 299 if q["face"] else 155
        if q["role"]:
            text q["role"] pos (left, 568) size (25 if persistent.large_text else 23) color "#90563c" bold True
        text q["text"] pos (left, 604 if q["role"] else 585) xmaximum (1100 - left) size dsize line_spacing 1
        text "▼" size 25 pos (1110, 642)
        if yc.can_fast(novel, yy_state):
            hbox:
                pos (930, 520)
                spacing 8
                textbutton ("自动中" if yy_auto_play else "自动") style "med_button" text_style "med_button_text" yminimum 30 action Return("@auto")
                textbutton "快进" style "med_button" text_style "med_button_text" yminimum 30 action Return("@fast")
                textbutton "存读档" style "med_button" text_style "med_button_text" yminimum 30 action Show("saves_yy", cur_state=yy_state)
            if yy_auto_play:
                timer 2.0 modal True action Return("next")
    else:
        if v["end"]:
            add Solid("#fff2e6c9")
            text v["hint"] size 58 align (.5, .28)
            text "余 忆    ·    完" size 24 align (.5, .42)
            vbox:
                align (.5, .74)
                spacing 12
                style_prefix "yy"
                textbutton "回看关键选择" style "med_button" text_style "med_button_text" xsize 395 yminimum 48 action [SetVariable("yy_arc_tab", "flow"), Show("archives_yy", cur_state=yy_state)]
                textbutton "回忆档案（结局收藏）" style "med_button" text_style "med_button_text" xsize 395 yminimum 48 action [SetVariable("yy_arc_tab", "endings"), Show("archives_yy", cur_state=yy_state)]
                textbutton "查看医学知识" style "med_button" text_style "med_button_text" xsize 395 yminimum 48 action Function(open_med_yy)
                textbutton "回到标题" xsize 395 yminimum 48 action MainMenu(confirm=False)
        else:
            if v.get("banner"):
                frame:
                    xalign .47
                    ypos 13
                    xmaximum 820
                    background Solid("#fff5ebee")
                    padding (18, 8)
                    text v["banner"] size hsize xalign .5
            for o in v["options"]:
                if o["x"]:
                    if at_id == "A" and o["id"] == "read":
                        textbutton "展开信纸" style "yy_button" text_style "yy_button_text" pos position_yy(o) anchor (.5, .5) xysize (160, 102) action Function(open_letter_yy, True)
                    elif o["icon"] == "hidden":
                        button:
                            pos position_yy(o)
                            anchor (.5, .5)
                            xysize size_yy(o)
                            background None
                            action Return(o["id"])
                    else:
                        imagebutton:
                            pos position_yy(o)
                            anchor (.5, .5)
                            idle Transform("art/ui/" + o["icon"] + ".png", xysize=(67, 67))
                            hover Transform("art/ui/" + o["icon"] + ".png", xysize=(75, 75))
                            action Return(o["id"])
            if c:
                vbox:
                    xalign .5
                    yalign (.95 if mixed else .62)
                    spacing 14
                    style_prefix "yy"
                    for o in c:
                        textbutton o["label"] xsize (395 if mixed else 558) yminimum 54 action Return(o["id"])
    use credit
    if not q and not v["end"]:
        textbutton "提示" style "small_button" text_style "small_button_text" pos (978, 12) action Return("@help")
    textbutton "医学知识" style "small_button" text_style "small_button_text" pos (1056, 12) action Function(open_med_yy)
    if unread > 0:
        text "●" style "med_text" size 11 color "#965b44" pos (1145, 15)
    textbutton "菜单" style "small_button" text_style "small_button_text" pos (1174, 12) action Show("pause_yy", skip_to=v["skip"], entries=entries)
    if yy_toast and time.monotonic() < yy_toast_ts:
        button:
            xalign 0.982
            ypos 62
            background Solid("#fff6ebef")
            padding (14, 6)
            action Function(open_med_yy)
            text yy_toast style "med_text" size 15 color "#5c4536"
    key "game_menu" action Show("pause_yy", skip_to=v["skip"], entries=entries)

# ---------- 游戏主循环（所有点击返回值 _return 都在此统一交给 yuyi_core 状态机处理） ----------
label start:
    $ yy_auto_play = False
    $ yy_toast = ""
    $ apply_yyaudio()
    $ yy_state = yc.start()
    $ yy_help = 0
    $ check_unlocks_yy(yy_state["at"])
    jump read_yy
label again:
    $ apply_yyaudio()
    $ yy_state = replay() or yc.start()
    $ yy_help = 0
    $ check_unlocks_yy(yy_state["at"])
    jump read_yy
label read_yy:
    while True:
        $ checkpoint(yy_state)
        $ yy_node = yc.view(novel, yy_state, always_hint=persistent.always_hint, help_step=yy_help)
        $ renpy.music.play("music/" + yy_node["music"] + ".mp3", loop=True, if_changed=True, fadein=.45, fadeout=.4)
        call screen stage_yy(yy_node, entries=yy_state.get("log", []), at_id=yy_state["at"])
        $ cmd_yy = _return
        if cmd_yy == "@help":
            $ yy_help += 1
        elif cmd_yy == "@auto":
            $ yy_auto_play = not yy_auto_play
        elif cmd_yy == "@fast":
            $ yy_auto_play = False
            $ p_tmp = get_profile_yy()
            $ yy_state, _cnt, _t = yc.fast_forward(novel, yy_state, p_tmp, kb=med_kb, mode="all")
            $ save_profile_yy(p_tmp)
            $ yy_help = 0
        elif isinstance(cmd_yy, str) and cmd_yy.startswith("@jump:"):
            $ yy_auto_play = False
            $ _restored = yc.jump_checkpoint(novel, yy_state, cmd_yy[6:])
            if _restored:
                $ yy_state = _restored
                $ yy_help = 0
        elif isinstance(cmd_yy, str) and cmd_yy.startswith("@load:"):
            $ yy_auto_play = False
            $ _loaded = load_slot_yy(int(cmd_yy[6:]))
            if _loaded:
                $ yy_state = _loaded
                $ yy_help = 0
        elif cmd_yy == "@finish_letter":
            $ yy_auto_play = False
            $ yy_state = yc.advance(novel, yy_state, "@finish_letter")
            $ check_unlocks_yy(yy_state["at"])
            $ yy_help = 0
        elif yy_node["line"] is None and cmd_yy != "skip" and (time.monotonic() - last_line_done_yy) < 0.22:
            pass
        else:
            $ yy_toast = ""
            if yy_node["line"] is not None and cmd_yy == "next" and yy_state["idx"] + 1 >= len(novel[yy_state["at"]]["lines"]):
                $ last_line_done_yy = time.monotonic()
            $ chosen_fx = find_action(yy_node, cmd_yy)
            $ p_adv = get_profile_yy()
            $ next_state = yc.advance(novel, yy_state, cmd_yy, profile=p_adv)
            $ save_profile_yy(p_adv)
            $ fx_yy = yc.step_sfx(novel, yy_state, next_state, chosen_fx)
            if fx_yy:
                $ renpy.sound.play("sfx/" + fx_yy + ".mp3")
            if next_state["at"] != yy_state["at"] or next_state["idx"] != yy_state["idx"]:
                $ yy_help = 0
            $ yy_state = next_state
            $ check_unlocks_yy(yy_state["at"])
            if not yc.can_fast(novel, yy_state):
                $ yy_auto_play = False
    return

label main_menu:
    call screen main_menu
    return
