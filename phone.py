"""《余忆》局域网手机试玩服务（零第三方依赖，仅用 Python 标准库）。

用途：
  在电脑上运行本文件，让同一 Wi-Fi 下的手机浏览器直接打开并试玩《余忆》。
安全边界：
  只返回 `mobile/余忆-手机横屏版.html` 这一份离线游戏页，不暴露项目里的其他源码或文件。
  仅在可信局域网内使用，不要开放公网端口，演示结束后按 Ctrl+C 停止。
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
from pathlib import Path
import shutil
import socket
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
# 优先使用轻量网页入口 index.html（直接读取 ./game/ 下的最新素材，git clone 后立即可用）
WEB_INDEX = ROOT / "index.html"
# 备选：由 mobile/rebuild.py 打包生成的单文件离线 HTML
GAME = ROOT / "mobile" / "余忆-手机横屏版.html"
GAME_DIR = (ROOT / "game").resolve()


def default_html_path() -> Path:
    if WEB_INDEX.is_file():
        return WEB_INDEX
    return GAME


def make_handler(html_path: Path, quiet: bool = False):
    """构造共享的极简 HTTP 请求处理器（供 phone.py 与 main.py 桌面降级模式共用）。"""
    allow_game_assets = html_path.resolve() == WEB_INDEX.resolve()

    class GameHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            if not quiet:
                super().log_message(format, *args)

        def _send_file(self, path: Path, content_type: str):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(path.stat().st_size))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            with path.open("rb") as f:
                shutil.copyfileobj(f, self.wfile)

        def do_GET(self):
            req_path = unquote(urlsplit(self.path).path)
            if req_path in ("/", "/index.html"):
                if not html_path.is_file():
                    self.send_error(404)
                    return
                self._send_file(html_path, "text/html; charset=utf-8")
                return
            if allow_game_assets and req_path.startswith("/game/"):
                rel = req_path[len("/game/"):]
                target = (GAME_DIR / rel).resolve()
                try:
                    target.relative_to(GAME_DIR)
                except ValueError:
                    self.send_error(403)
                    return
                if not target.is_file():
                    self.send_error(404)
                    return
                ctype, _ = mimetypes.guess_type(str(target))
                self._send_file(target, ctype or "application/octet-stream")
                return
            self.send_error(404)

    return GameHandler


def create_server(host: str, port: int, html_path: Path = None, quiet: bool = False):
    """创建本地 HTTP 服务；若指定首选端口被占用，回退至系统分配端口。"""
    target_html = html_path if html_path is not None else default_html_path()
    handler = make_handler(target_html, quiet=quiet)
    try:
        return ThreadingHTTPServer((host, port), handler)
    except OSError:
        if port == 0:
            raise
        return ThreadingHTTPServer((host, 0), handler)


if __name__ == "__main__":
    # 0.0.0.0 表示监听本机所有网卡的 8026 端口，方便局域网手机访问
    with create_server("0.0.0.0", 8026, default_html_path(), quiet=False) as server:
        actual_port = server.server_address[1]
        print("电脑和手机连同一可信 Wi-Fi。用手机浏览器访问下面的局域网地址，停止请按 Ctrl+C。")
        for addr in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not addr.startswith("127."):
                print(f"http://{addr}:{actual_port}/")
        print(f"如未显示，使用电脑的无线网卡 IPv4 地址，端口 {actual_port}。")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
