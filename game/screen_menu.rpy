# Yuyi RenPy Menu, Confirm, History & Pause Screens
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

