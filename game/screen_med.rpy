# Yuyi RenPy Medical KB & AI Assistant Screen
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

