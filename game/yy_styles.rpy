# Yuyi RenPy Styles & Transforms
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
