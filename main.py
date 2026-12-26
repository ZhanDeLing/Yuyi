"""《余忆》桌面版通用启动入口（精简壳层，具体实现已解耦至 desktop/ 包）。

支持任意电脑 / 学校机房零报错运行：
1. 若本机 Python 已装 PyQt5，直接启动 desktop/stage_view.py 原生桌面窗口；
2. 若学校机房没装 PyQt5，自动无缝回退：用 Python 标准库启动本机离线游戏服务并打开浏览器。
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def _launch_browser_fallback():
    """零第三方依赖兜底模式：学校机房没装 PyQt5 时，复用 phone.py 的本地服务并用固定端口打开浏览器。"""
    import webbrowser
    import phone as phone_srv

    html = ROOT / 'index.html'
    if not html.is_file():
        html = ROOT / 'mobile' / '余忆-手机横屏版.html'
    if not html.is_file():
        print('正在从本地模板生成离线游戏页面，请稍候……', flush=True)
        import subprocess
        subprocess.run([sys.executable, str(ROOT / 'mobile' / 'rebuild.py')], check=True)

    preferred_port = 18026
    server = phone_srv.create_server('127.0.0.1', preferred_port, html_path=html, quiet=True)
    port = server.server_address[1]
    url = f'http://127.0.0.1:{port}/'
    print('==================================================', flush=True)
    print('  《余忆》已启动（零依赖本地浏览器桌面模式）', flush=True)
    print('==================================================', flush=True)
    if port != preferred_port:
        print(f'提示：固定端口 {preferred_port} 已被占用，已临时切换至端口 {port}（浏览器本地存档按端口隔离）。', flush=True)
    opened = webbrowser.open(url)
    if opened:
        print(f'已自动打开浏览器：{url}', flush=True)
        print('按 F11 可全屏；如未弹出请手动复制上方网址到浏览器。关闭本窗口即可退出游戏。', flush=True)
    else:
        print(f'未能自动拉起浏览器，请手动在浏览器地址栏打开：{url}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    try:
        from PyQt5.QtWidgets import QApplication
        from desktop.stage_view import Player
    except ImportError:
        _launch_browser_fallback()
        return 0

    app = QApplication(sys.argv)
    app.setApplicationName('Yuyi-v06')
    window = Player()
    window.show()
    return app.exec_()


if __name__ == '__main__':
    sys.exit(main())
