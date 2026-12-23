"""《余忆》配乐与音效一键预处理与三端同步工具。

使用步骤（入门零门槛）：
1. 把想替换的新配乐（支持 .mp3/.wav/.m4a/.ogg/.flac）改名为对应文件名（如 supper.mp3 或 supper.wav），
   放进 `新音频替换区/music/`；
2. 把想替换的新音效（如点击声 tap.mp3、门铃 bell.mp3、翻纸 paper.mp3）放进 `新音频替换区/sfx/`；
3. 双击根目录 `双击更新配乐与音效.bat`（或终端运行 `python tools/replace_audio.py`）。

脚本会自动完成：
- 自动备份原音频到 `新音频替换区/_原音频备份/`（随时可还原）；
- 若本机有 ffmpeg，自动转成 96kbps 轻量 MP3 并统一响度（配乐 -18 LUFS / 音效 -14 LUFS），防止忽大忽小或体积暴涨；
- 若本机没装 ffmpeg，对 .mp3 文件直接替换；
- 自动重新打包手机/网页离线版（mobile/rebuild.py）并运行 tests/routes.py 验证资源完整。
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "game"
IN_DIR = ROOT / "新音频替换区"
IN_MUSIC = IN_DIR / "music"
IN_SFX = IN_DIR / "sfx"
BAK_DIR = IN_DIR / "_原音频备份"

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".wma"}


def find_ffmpeg():
    """自动寻找本机可用的 ffmpeg 可执行文件。"""
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in [
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
        r"D:\ffmpeg\bin\ffmpeg.exe",
        r"D:\余忆\0.7版\宣传片工作区\ffmpeg.exe",
    ]:
        if Path(cand).is_file():
            return cand
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def convert_or_copy(src: Path, dst: Path, kind: str, ffmpeg_bin):
    """转码并统一音量（有 ffmpeg 时），否则直接复制 .mp3。"""
    if ffmpeg_bin:
        # 配乐 -18 LUFS（温和不盖住阅读情绪），音效 -14 LUFS（清晰不刺耳）
        target_i = "-18" if kind == "music" else "-14"
        cmd = [
            ffmpeg_bin, "-y", "-i", str(src),
            "-vn",
            "-af", f"loudnorm=I={target_i}:TP=-1.5:LRA=11",
            "-codec:a", "libmp3lame",
            "-b:a", "96k",
            "-ar", "44100",
            str(dst),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            return True, f"已转码并统一音量 ({target_i} LUFS, 96kbps)"
        # 若 loudnorm 失败，退化为普通转码
        cmd_plain = [ffmpeg_bin, "-y", "-i", str(src), "-vn", "-codec:a", "libmp3lame", "-b:a", "96k", str(dst)]
        res2 = subprocess.run(cmd_plain, capture_output=True, text=True)
        if res2.returncode == 0:
            return True, "已转码为轻量 MP3 (96kbps)"
        return False, f"ffmpeg 转码失败：{res2.stderr.strip()[:120]}"

    if src.suffix.lower() == ".mp3":
        shutil.copy2(src, dst)
        return True, "已直接替换 MP3（未检测到 ffmpeg，未做音量统一）"
    return False, f"未检测到 ffmpeg，无法转换 {src.suffix} 格式；请先转为 .mp3 或安装 ffmpeg。"


def process_folder(in_sub: Path, target_sub: Path, kind: str, ffmpeg_bin):
    valid_stems = {p.stem for p in target_sub.glob("*.mp3")}
    replaced = 0
    for f in sorted(in_sub.iterdir()):
        if not f.is_file() or f.suffix.lower() not in AUDIO_EXTS:
            continue
        if f.stem not in valid_stems:
            print(f"  [跳过] {kind}/{f.name}：不是游戏内置文件名（请核对《配乐与音效替换指南.md》）")
            continue
        dst = target_sub / f"{f.stem}.mp3"
        bak = BAK_DIR / kind / f"{f.stem}.mp3"
        if dst.is_file() and not bak.is_file():
            bak.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bak)
        ok, msg = convert_or_copy(f, dst, kind, ffmpeg_bin)
        tag = "成功" if ok else "失败"
        print(f"  [{tag}] {kind}/{f.stem}.mp3 <- {f.name} | {msg}")
        if ok:
            replaced += 1
    return replaced


def main():
    IN_MUSIC.mkdir(parents=True, exist_ok=True)
    IN_SFX.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = find_ffmpeg()
    print("=== 《余忆》配乐与音效一键更新工具 ===")
    print("ffmpeg 检测：", ffmpeg_bin or "未找到（仅支持直接替换 .mp3，不做音量均衡）")
    print(f"请将新配乐放入：{IN_MUSIC}")
    print(f"请将新音效放入：{IN_SFX}\n")

    n_music = process_folder(IN_MUSIC, GAME / "music", "music", ffmpeg_bin)
    n_sfx = process_folder(IN_SFX, GAME / "sfx", "sfx", ffmpeg_bin)

    if n_music == 0 and n_sfx == 0:
        print("未在「新音频替换区」中发现需要替换的新音频文件。")
        print("如需只刷新网页离线版，也会继续为你同步一次……\n")
    else:
        print(f"\n共替换 {n_music} 首配乐、{n_sfx} 个音效（原文件已自动备份至 {BAK_DIR}）。\n")

    print("1/2 正在同步重新打包手机/网页离线版 HTML……")
    subprocess.run([sys.executable, str(ROOT / "mobile" / "rebuild.py")], check=True)
    print("2/2 正在运行自动化资源校验（tests/routes.py）……")
    subprocess.run([sys.executable, str(ROOT / "tests" / "routes.py")], check=True)
    print("\n全部完成！现在 Ren'Py、PyCharm (main.py) 和手机离线 HTML 已全部同步为最新音频。")


if __name__ == "__main__":
    main()
