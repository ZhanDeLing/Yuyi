# Yuyi RenPy Archives & Multi-Slot Saves Screens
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

