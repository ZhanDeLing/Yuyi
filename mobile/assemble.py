"""《余忆》网页/手机版模块拼装器。

工作原理：
  日常开发在 mobile/src/ 下分文件维护（layout.html、style.css、state.js、med.js、overlays.js、stage.js）；
  打包时由本脚本按顺序无损拼装成完整的 mobile/template.html，供 build_pages.py 与 rebuild.py 注入数据。
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / 'src'
JS_ORDER = ['state.js', 'med.js', 'overlays.js', 'stage.js']


def assemble_template(write_cache: bool = True) -> str:
    """将 mobile/src/ 下的样式与 JS 模块拼装为完整模板字符串。"""
    if not (SRC / 'layout.html').is_file():
        return (HERE / 'template.html').read_text(encoding='utf8')
    layout = (SRC / 'layout.html').read_text(encoding='utf8')
    style = (SRC / 'style.css').read_text(encoding='utf8').strip()
    app_js = '\n'.join((SRC / name).read_text(encoding='utf8').rstrip() for name in JS_ORDER)
    assembled = layout.replace('{{STYLE_CSS}}', style).replace('{{APP_JS}}', app_js)
    if write_cache:
        (HERE / 'template.html').write_text(assembled, encoding='utf8')
    return assembled


if __name__ == '__main__':
    txt = assemble_template(write_cache=True)
    print(f'ASSEMBLED: {HERE / "template.html"} ({len(txt)} chars)')
