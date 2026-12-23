# Yuyi RenPy Main Story Loop Entry
# ============================================================================
# 《余忆》Ren'Py 8.6.2 主演出入口（正式桌面版）
# 结构导航：
#   1. 顶部 define/default：游戏名、1280x720 画布尺寸、持久设置与音量默认值
#   2. init python：加载 book.json 与 medical_kb.json，衔接 yuyi_core / yuyi_med
#   3. style & transform：全局奶油暖棕样式与信纸展开动画
#   4. screen 界面层：标题页 / 信封信纸 / 回忆档案 / 医学助手 / 最近对白 / 暂停设置 / 主舞台
#   5. label start / read_yy：游戏主循环（存盘 -> 计算视图 -> 切配乐 -> 等点击 -> 推进状态）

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
