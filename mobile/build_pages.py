"""为 GitHub Pages / Gitee Pages 生成轻量在线版入口 index.html（约 300KB，按需加载 game/ 下图片与音频）。

与 mobile/rebuild.py（28MB 离线单文件）的区别：
- 离线单文件把全部图片和 MP3 转成 Base64 塞进同一个 HTML，方便断网用；
- 本脚本生成的 index.html 直接通过相对路径 `./game/...` 按需加载素材，首屏极快，
  推到 GitHub 开启 GitHub Pages 后，苹果手机自带 Safari 1 秒即可流畅打开！
"""
import json
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
root = here.parent
game = root / "game"
sys.path.insert(0, str(here))
sys.path.insert(0, str(game / "python-packages"))
from assemble import assemble_template
import yuyi_core as core

book = json.loads((game / "book.json").read_text(encoding="utf8"))
med_kb = json.loads((game / "medical_kb.json").read_text(encoding="utf8"))
meta_bundle = {
    "endings": core.ENDINGS_META,
    "checkpoints": [list(x) for x in core.CHECKPOINT_ORDER],
    "choice_echo": core.CHOICE_ECHO,
    "archives": core.ARCHIVES_META,
    "no_fast": sorted(core.NO_FAST_NODES),
}

paths = {"art/bg/cover.png", "art/ui/inspect.png", "sfx/bowls.mp3", "sfx/paper.mp3", "sfx/ferry.mp3"}
for scene in book.values():
    paths.update([scene["bg"], "music/" + scene["music"] + ".mp3"])
    if scene.get("sfx"):
        paths.add("sfx/" + scene["sfx"] + ".mp3")
    for o in scene["options"]:
        paths.add("sfx/" + o["sfx"] + ".mp3")
        if o["icon"] != "hidden":
            paths.add("art/ui/" + o["icon"] + ".png")
    for q in scene["lines"]:
        if q["face"]:
            paths.add("art/faces/" + q["face"] + ".png")
    for k, *_ in scene["layer"]:
        paths.add("art/" + k + ".png")

media_urls = {k: "game/" + k for k in sorted(paths)}
template = assemble_template(write_cache=True)
text = (
    template
    .replace("FONT_URL", "game/song.otf")
    .replace("BOOK_JSON", json.dumps(book, ensure_ascii=False))
    .replace("MED_KB_JSON", json.dumps(med_kb, ensure_ascii=False))
    .replace("META_JSON", json.dumps(meta_bundle, ensure_ascii=False))
    .replace("MEDIA_JSON", json.dumps(media_urls, ensure_ascii=False))
)
out = root / "index.html"
out.write_text(text, encoding="utf8")
print(f"GENERATED: {out} ({out.stat().st_size / 1024:.1f} KB)")
