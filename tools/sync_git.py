"""《余忆》一键同步到 Gitee 与 GitHub（避免 Windows cmd.exe 中文批处理编码错位）。"""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(cmd):
    print(">", " ".join(cmd))
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


def main():
    print("=== 1/4 重新生成 GitHub Pages 轻量在线入口 index.html ===")
    run([sys.executable, str(ROOT / "mobile" / "build_pages.py")])

    print("\n=== 2/4 提交本地最新改动 ===")
    run(["git", "add", "."])
    subprocess.run(["git", "commit", "-m", "Sync Yuyi V0.8.8 updates"], cwd=str(ROOT))

    print("\n=== 3/4 推送到 Gitee（国内直连） ===")
    rc_gitee = run(["git", "push", "-u", "gitee", "main"])
    print("Gitee 推送结果：", "成功！" if rc_gitee == 0 else f"失败（退出码 {rc_gitee}）")

    print("\n=== 4/4 推送到 GitHub ===")
    # 避开 Windows Git 登录器不支持的 socks5h:// 代理，先试常见 HTTP 代理 10809，再试直连
    rc_gh = run(["git", "-c", "http.https://github.com.proxy=http://127.0.0.1:10809", "push", "-u", "origin", "main"])
    if rc_gh != 0:
        print("10809 端口未连通，正在尝试直连推送 GitHub...")
        rc_gh = run(["git", "-c", "http.https://github.com.proxy=", "push", "-u", "origin", "main"])
    print("GitHub 推送结果：", "成功！" if rc_gh == 0 else f"失败（退出码 {rc_gh}）")


if __name__ == "__main__":
    main()
