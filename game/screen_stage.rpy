# Yuyi RenPy Stage & 3D Letter Ceremony Screens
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
