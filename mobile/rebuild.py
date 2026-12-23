"""《余忆》手机离线单文件打包器。

工作原理（什么是 Base64 内嵌单文件）：
  网页发到手机离线打开时，浏览器找不到外部的图片和 MP3 路径。
  本脚本把 template.html 模板、book.json 剧情、medical_kb.json 医学知识库、
  song.otf 字体以及全部插画/音乐/音效转成 Base64 字符串塞进同一个 HTML 里，
  生成后手机断网也能直接玩。

常用运行方式：
  - 普通更新（改了文字、代码、医学库后用这个，体积约 28MB）：
      python mobile/rebuild.py
  - 高清重打（替换了 game/art 里的同名 PNG 原图后用这个，体积较大）：
      python mobile/rebuild.py --original
"""
import base64
import json
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
game = here.parent / 'game'
sys.path.insert(0, str(here))
sys.path.insert(0, str(game / 'python-packages'))
from assemble import assemble_template
import yuyi_core as core

book = json.loads((game / 'book.json').read_text(encoding='utf8'))
med_kb = json.loads((game / 'medical_kb.json').read_text(encoding='utf8'))
meta_bundle = {
    'endings': core.ENDINGS_META,
    'checkpoints': [list(x) for x in core.CHECKPOINT_ORDER],
    'choice_echo': core.CHOICE_ECHO,
    'archives': core.ARCHIVES_META,
    'no_fast': sorted(core.NO_FAST_NODES),
}
page = here / '余忆-手机横屏版.html'
assets = {}


def url(path: Path, mime: str) -> str:
    """将本地二进制文件（图片/音频/字体）编码为浏览器可直接识别的 Data URL。"""
    return 'data:' + mime + ';base64,' + base64.b64encode(path.read_bytes()).decode()


# 1. 若已有旧版单文件且未传 --original：
#    - 音频（.mp3）每次打包都从磁盘重新读取；
#    - 图片仅复用未修改的缓存；凡是在上次打包后替换过的新图片（mtime 更新），自动重新打包进去！
if page.is_file() and '--original' not in sys.argv:
    html_mtime = page.stat().st_mtime
    raw_txt = page.read_text(encoding='utf8')
    if ',files=' in raw_txt:
        old = raw_txt.split(',files=', 1)[1]
        cached = json.JSONDecoder().raw_decode(old)[0]
        assets = {
            k: v for k, v in cached.items()
            if not k.endswith('.mp3')
            and (game / k).is_file()
            and (game / k).stat().st_mtime <= html_mtime
        }

# 2. 扫描 book.json 中实际用到的所有背景、音乐、音效、图标、头像和叠加道具
paths = {'art/bg/cover.png', 'art/ui/inspect.png', 'sfx/bowls.mp3', 'sfx/paper.mp3', 'sfx/ferry.mp3'}
for scene in book.values():
    paths.update([scene['bg'], 'music/' + scene['music'] + '.mp3'])
    if scene.get('sfx'):
        paths.add('sfx/' + scene['sfx'] + '.mp3')
    for o in scene['options']:
        paths.add('sfx/' + o['sfx'] + '.mp3')
        if o['icon'] != 'hidden':
            paths.add('art/ui/' + o['icon'] + '.png')
    for q in scene['lines']:
        if q['face']:
            paths.add('art/faces/' + q['face'] + '.png')
    for k, *_ in scene['layer']:
        paths.add('art/' + k + '.png')

# 3. 补齐尚未缓存的新增资源
for key in paths - assets.keys():
    assets[key] = url(game / key, 'audio/mpeg' if key.endswith('.mp3') else 'image/png')

# 4. 从 mobile/src/ 拼装最新模板，再注入字体、剧情 JSON、医学知识库 JSON 和媒体字典
template = assemble_template(write_cache=True)
text = (
    template
    .replace('FONT_URL', url(game / 'song.otf', 'font/otf'))
    .replace('BOOK_JSON', json.dumps(book, ensure_ascii=False))
    .replace('MED_KB_JSON', json.dumps(med_kb, ensure_ascii=False))
    .replace('META_JSON', json.dumps(meta_bundle, ensure_ascii=False))
    .replace('MEDIA_JSON', json.dumps({k: assets[k] for k in sorted(paths)}))
)
page.write_text(text, encoding='utf8')
print(page)
