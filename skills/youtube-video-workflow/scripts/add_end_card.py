#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
add_end_card.py — 在短片結尾接上一張純程式生成的結尾字卡（預設文案「完整影片請見說明欄」）

設計重點：
  * 畫布解析度／fps／pix_fmt／音訊取樣率／聲道數 全部從「輸入影片」讀取，
    不再寫死 1920x1080——1440p 螢幕錄影或已轉 9:16 的來源也能正確 concat。
  * 文案、字型、字級、底色、文字顏色、描邊全部可用參數覆寫，沒有任何品牌色寫死。
  * 找不到中文字型時「明確報錯」並告訴你怎麼指定，不會靜默生出豆腐字。

用法：
  python add_end_card.py \
    --input-mp4  working/<video-id>/short-tmp/A/short.mp4 \
    --output-mp4 working/<video-id>/short-tmp/A/short_with_card.mp4 \
    --duration 3.0 \
    --text "完整影片請見說明欄"

字型解析順序（先找到先用）：
  1. --font 指定的路徑
  2. 環境變數 YTWF_FONT（相容別名：END_CARD_FONT）
  3. config/channel.json 的 FONT_PATH（讀不到就靜默略過）
  4. 各平台內建 fallback 清單（Windows／macOS／Linux 常見中文字型）
  全部找不到 → 中止並提示如何用 --font 指定，不靜默失敗。

依賴：
  * ffmpeg（必須含 drawtext filter，即編譯時帶 --enable-libfreetype）
  * ffprobe
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# 預設值
# ---------------------------------------------------------------------------
DEFAULT_TEXT = "完整影片請見說明欄"
DEFAULT_DURATION = 3.0
DEFAULT_BG_COLOR = "0x000000"      # 純黑底（中性預設，可用 --bg-color 換成品牌色）
DEFAULT_TEXT_COLOR = "0xFFFFFF"    # 白字
DEFAULT_BORDER_COLOR = "0x000000"
DEFAULT_BORDER_WIDTH = 0           # 0 = 不描邊

# libx264 能安全吃下的常見像素格式；來源若不在清單內就退回 yuv420p
SAFE_PIX_FMTS = {
    'yuv420p', 'yuvj420p', 'yuv422p', 'yuvj422p',
    'yuv444p', 'yuvj444p', 'yuv420p10le', 'nv12', 'nv21',
}

# 各平台常見的中文字型 fallback 清單（由上而下嘗試）
FONT_FALLBACKS = {
    'win32': [
        r"C:/Windows/Fonts/msjh.ttc",      # 微軟正黑體
        r"C:/Windows/Fonts/msjhbd.ttc",    # 微軟正黑體 Bold
        r"C:/Windows/Fonts/msyh.ttc",      # 微軟雅黑
        r"C:/Windows/Fonts/msyhbd.ttc",
        r"C:/Windows/Fonts/simhei.ttf",    # 黑體
        r"C:/Windows/Fonts/mingliu.ttc",   # 細明體
    ],
    'darwin': [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
    ],
    'linux': [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansTC-Regular.otf",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/arphic/uming.ttc",
    ],
}


# ---------------------------------------------------------------------------
# 小工具
# ---------------------------------------------------------------------------
def _configure_console() -> None:
    """把 stdout/stderr 轉成 UTF-8，避免 Windows cp950 主控台印繁中或符號時直接炸掉。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass


def platform_key() -> str:
    """把 sys.platform 收斂成 FONT_FALLBACKS 的三個 key。"""
    if sys.platform.startswith('win'):
        return 'win32'
    if sys.platform == 'darwin':
        return 'darwin'
    return 'linux'


def load_channel_config() -> dict:
    """
    讀 config/channel.json（先找目前工作目錄，再找 repo 根目錄）。

    設計原則：**讀不到就靜默略過**，回傳空 dict，絕不因為缺設定檔而中止。
    """
    # 不寫死往上第幾層：skill 裝在 <root>/skills/<skill>/scripts/（Claude Code）
    # 與 <root>/.agents/skills/<skill>/scripts/（Codex）深度差一層，
    # 逐層往上找才能兩種都涵蓋。上限 5 層，避免誤抓專案外層的同名 config/。
    here = Path(__file__).resolve().parent
    candidates = [Path.cwd() / 'config' / 'channel.json']
    candidates += [p / 'config' / 'channel.json' for p in [here, *here.parents][:5]]
    for path in candidates:
        try:
            if path.is_file():
                data = json.loads(path.read_text(encoding='utf-8'))
                if isinstance(data, dict):
                    return data
        except Exception:
            continue  # 格式壞掉也一樣靜默略過
    return {}


def ffmpeg_has_filter(name: str):
    """
    檢查 ffmpeg 是否內建指定 filter。

    回傳 True／False；若連 ffmpeg 都叫不動則回傳 None（代表無法判斷）。
    """
    try:
        proc = subprocess.run(
            ['ffmpeg', '-hide_banner', '-filters'],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
            timeout=60,
        )
    except Exception:
        return None
    if proc.returncode != 0 and not proc.stdout:
        return None
    for line in (proc.stdout or '').splitlines():
        parts = line.split()
        # 每行格式：「<flags> <filter 名稱> <輸入->輸出> <說明>」
        if len(parts) >= 2 and parts[1] == name:
            return True
    return False


def require_ffmpeg_drawtext() -> None:
    """ffmpeg 不存在或缺 drawtext 就直接中止，並說明怎麼修。"""
    if shutil.which('ffmpeg') is None:
        print("[ERR] 找不到 ffmpeg，請先安裝並加入 PATH。", file=sys.stderr)
        sys.exit(1)
    if shutil.which('ffprobe') is None:
        print("[ERR] 找不到 ffprobe（通常與 ffmpeg 同包），請確認安裝完整。", file=sys.stderr)
        sys.exit(1)

    has = ffmpeg_has_filter('drawtext')
    if has is False:
        print(
            "[ERR] 你的 ffmpeg build 缺少 drawtext filter（沒有 libfreetype），無法生成文字字卡。\n"
            "      請換成完整版 ffmpeg（編譯時需帶 --enable-libfreetype）：\n"
            "        Windows : winget install Gyan.FFmpeg  或到 ffmpeg.org 下載 full build\n"
            "        macOS   : brew install ffmpeg\n"
            "        Linux   : sudo apt install ffmpeg（Debian/Ubuntu 官方套件已含）\n"
            "      驗證方式：ffmpeg -filters | grep drawtext",
            file=sys.stderr,
        )
        sys.exit(1)
    if has is None:
        print("[WARN] 無法列出 ffmpeg filters，略過 drawtext 檢查，直接嘗試執行。")


def escape_filter_path(path: str) -> str:
    """
    把檔案路徑轉成能安全塞進 ffmpeg filter 單引號內的字串。

    重點：反斜線一律換成正斜線（避免被當跳脫字元），磁碟機代號的冒號要跳脫。
    例：C:\\Windows\\Fonts\\msjh.ttc → C\\:/Windows/Fonts/msjh.ttc
    """
    s = str(path).replace('\\', '/')
    s = s.replace(':', r'\:')
    s = s.replace("'", r"'\''")
    return s


def escape_drawtext_text(text: str) -> str:
    """
    跳脫 drawtext 的 text 值（外層會用單引號包住）。

    順序不可調換：先處理反斜線，再處理 % 與單引號。
    """
    s = text.replace('\\', r'\\')
    s = s.replace('%', r'\%')
    s = s.replace(':', r'\:')
    s = s.replace("'", r"'\''")
    return s


def normalize_color(value: str) -> str:
    """把 #RRGGBB 轉成 ffmpeg 慣用的 0xRRGGBB；其餘（如 black、0x…）原樣回傳。"""
    v = (value or '').strip()
    if v.startswith('#'):
        return '0x' + v[1:]
    return v


def resolve_font(cli_font: str | None, config: dict) -> str:
    """
    依「--font → 環境變數 → config → 平台 fallback」順序找出可用字型檔。

    全部落空即中止並印出明確指引（不靜默失敗、不生豆腐字）。
    """
    # 1. 命令列參數（使用者明講的，找不到就直接報錯，不要偷偷換別的）
    if cli_font:
        p = Path(os.path.expanduser(cli_font))
        if p.is_file():
            return str(p)
        print(f"[ERR] --font 指定的字型檔不存在：{cli_font}", file=sys.stderr)
        sys.exit(1)

    # 2. 環境變數（YTWF_FONT 優先，END_CARD_FONT 為相容別名）
    for env_name in ('YTWF_FONT', 'END_CARD_FONT'):
        env_val = os.environ.get(env_name)
        if env_val:
            p = Path(os.path.expanduser(env_val))
            if p.is_file():
                print(f"[INFO] 使用環境變數 {env_name} 指定的字型")
                return str(p)
            print(f"[WARN] 環境變數 {env_name} 指向的檔案不存在，忽略：{env_val}")

    # 3. config/channel.json 的 FONT_PATH（讀不到就靜默略過）
    cfg_font = config.get('FONT_PATH')
    if isinstance(cfg_font, str) and cfg_font.strip():
        p = Path(os.path.expanduser(cfg_font.strip()))
        if p.is_file():
            print("[INFO] 使用 config/channel.json 的 FONT_PATH 指定的字型")
            return str(p)

    # 4. 平台 fallback 清單
    key = platform_key()
    for candidate in FONT_FALLBACKS.get(key, []):
        if Path(candidate).is_file():
            return candidate

    # 全部落空 → 明確報錯
    tried = '\n        '.join(FONT_FALLBACKS.get(key, []))
    print(
        "[ERR] 找不到任何可用的中文字型，無法生成結尾字卡。\n"
        "      請用下列任一方式指定字型檔（要指到「檔案路徑」，不是字型名稱）：\n"
        '        1) 命令列：--font "/path/to/YourFont.ttc"\n'
        '        2) 環境變數：YTWF_FONT="/path/to/YourFont.ttc"\n'
        '        3) 設定檔：config/channel.json 內加 "FONT_PATH": "/path/to/YourFont.ttc"\n'
        f"      本平台（{key}）已嘗試過的路徑：\n        {tried}",
        file=sys.stderr,
    )
    sys.exit(1)


def get_stream_info(mp4_path: Path):
    """用 ffprobe 讀出視訊／音訊串流資訊；讀不到就中止。"""
    cmd = [
        'ffprobe', '-v', 'error',
        '-show_entries',
        'stream=codec_type,width,height,sample_rate,channels,r_frame_rate,pix_fmt',
        '-of', 'json', str(mp4_path)
    ]
    try:
        out = subprocess.check_output(cmd, text=True, encoding='utf-8', errors='replace')
        data = json.loads(out)
        v_info = {}
        a_info = {}
        for stream in data.get('streams', []):
            if stream.get('codec_type') == 'video' and not v_info:
                v_info = stream
            elif stream.get('codec_type') == 'audio' and not a_info:
                a_info = stream
        return v_info, a_info
    except Exception as e:
        print(f"[ERR] ffprobe 讀取失敗: {e}", file=sys.stderr)
        sys.exit(1)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main():
    _configure_console()
    ap = argparse.ArgumentParser(
        description=f'在短片結尾接上一張純程式生成的結尾字卡（預設文案「{DEFAULT_TEXT}」）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "字型解析順序：--font > 環境變數 YTWF_FONT（別名 END_CARD_FONT）"
            " > config/channel.json 的 FONT_PATH > 平台內建 fallback 清單。\n"
            "字卡畫布解析度／fps／pix_fmt／音訊參數一律沿用輸入影片，確保 concat 不會失敗。"
        ),
    )
    ap.add_argument('--input-mp4', type=Path, required=True, help='輸入短片（會被接上字卡）')
    ap.add_argument('--output-mp4', type=Path, required=True, help='輸出影片路徑')
    ap.add_argument('--duration', type=float, default=DEFAULT_DURATION,
                    help=f'字卡停留秒數（預設 {DEFAULT_DURATION}）')
    ap.add_argument('--text', default=None,
                    help=f'字卡文案（預設「{DEFAULT_TEXT}」，'
                         f'也可在 config/channel.json 用 END_CARD_TEXT 設定）')
    ap.add_argument('--font', default=None,
                    help='字型「檔案路徑」（不是字型名稱）；未指定時依解析順序自動尋找')
    ap.add_argument('--font-size', type=int, default=0,
                    help='字級（px）；0 或不給＝依影片高度自動換算（約 height/15，1080p 約 72）')
    ap.add_argument('--bg-color', default=DEFAULT_BG_COLOR,
                    help=f'字卡底色，支援 0xRRGGBB／#RRGGBB／ffmpeg 色名（預設 {DEFAULT_BG_COLOR}）')
    ap.add_argument('--text-color', default=DEFAULT_TEXT_COLOR,
                    help=f'文字顏色（預設 {DEFAULT_TEXT_COLOR}）')
    ap.add_argument('--border-color', default=DEFAULT_BORDER_COLOR,
                    help=f'文字描邊顏色（預設 {DEFAULT_BORDER_COLOR}）')
    ap.add_argument('--border-width', type=int, default=DEFAULT_BORDER_WIDTH,
                    help=f'文字描邊寬度，0＝不描邊（預設 {DEFAULT_BORDER_WIDTH}）')
    args = ap.parse_args()

    if not args.input_mp4.exists():
        print(f"[ERR] 找不到輸入影片: {args.input_mp4}", file=sys.stderr)
        sys.exit(1)
    if args.duration <= 0:
        print(f"[ERR] --duration 必須大於 0（收到 {args.duration}）", file=sys.stderr)
        sys.exit(1)

    require_ffmpeg_drawtext()

    config = load_channel_config()

    # 文案：--text > config 的 END_CARD_TEXT > 內建預設
    text = args.text
    if text is None:
        cfg_text = config.get('END_CARD_TEXT')
        text = cfg_text.strip() if isinstance(cfg_text, str) and cfg_text.strip() else DEFAULT_TEXT

    font_path = resolve_font(args.font, config)

    print(f"[INFO] 正在讀取影片資訊: {args.input_mp4}")
    v_info, a_info = get_stream_info(args.input_mp4)
    if not v_info:
        print(f"[ERR] 輸入檔沒有視訊串流: {args.input_mp4}", file=sys.stderr)
        sys.exit(1)

    # 解析度：從來源讀，不再寫死 1920x1080（concat 要求兩段解析度一致）
    width = v_info.get('width')
    height = v_info.get('height')
    if not width or not height:
        print("[ERR] 無法從輸入影片讀出解析度，請確認檔案沒有損毀。", file=sys.stderr)
        sys.exit(1)

    fps = v_info.get('r_frame_rate') or '30'
    if fps in ('0/0', 'N/A', '0'):
        print("[WARN] 來源 fps 讀取異常，改用 30。")
        fps = '30'

    pix_fmt = v_info.get('pix_fmt') or 'yuv420p'
    if pix_fmt not in SAFE_PIX_FMTS:
        print(f"[WARN] 來源 pix_fmt「{pix_fmt}」不在安全清單內，字卡改用 yuv420p。")
        pix_fmt = 'yuv420p'

    has_audio = bool(a_info)
    sample_rate = a_info.get('sample_rate', '44100')
    channels = a_info.get('channels', 2)
    layout = 'stereo' if int(channels or 2) == 2 else 'mono'

    font_size = args.font_size if args.font_size > 0 else max(24, round(int(height) / 15))

    print(f"[INFO] 字卡規格：{width}x{height} @ {fps}fps / {pix_fmt} / 字級 {font_size}px")
    print(f"[INFO] 字卡文案：{text}")
    print(f"[INFO] 使用字型：{font_path}")
    if not has_audio:
        print("[WARN] 來源沒有音訊串流，字卡與輸出一律不含音軌。")

    tmp_dir = args.input_mp4.parent / 'end-card-tmp'
    tmp_dir.mkdir(parents=True, exist_ok=True)
    card_mp4 = tmp_dir / 'card.mp4'
    args.output_mp4.parent.mkdir(parents=True, exist_ok=True)

    # ffmpeg drawtext：文字置中
    drawtext_parts = [
        f"drawtext=fontfile='{escape_filter_path(font_path)}'",
        f"text='{escape_drawtext_text(text)}'",
        f"fontsize={font_size}",
        f"fontcolor={normalize_color(args.text_color)}",
        "x=(w-text_w)/2",
        "y=(h-text_h)/2",
    ]
    if args.border_width > 0:
        drawtext_parts.insert(4, f"bordercolor={normalize_color(args.border_color)}")
        drawtext_parts.insert(5, f"borderw={args.border_width}")
    drawtext_filter = ':'.join(drawtext_parts)

    print(f"[INFO] 正在生成結尾字卡影片 (時長: {args.duration}s)...")
    cmd_gen_card = ['ffmpeg', '-y',
                    '-f', 'lavfi', '-i',
                    f"color=c={normalize_color(args.bg_color)}:s={width}x{height}:d={args.duration}:r={fps}"]
    if has_audio:
        cmd_gen_card += ['-f', 'lavfi', '-i', f"anullsrc=r={sample_rate}:cl={layout}"]
    cmd_gen_card += ['-vf', drawtext_filter,
                     '-c:v', 'libx264', '-pix_fmt', pix_fmt]
    if has_audio:
        cmd_gen_card += ['-c:a', 'aac', '-b:a', '192k']
    else:
        cmd_gen_card += ['-an']
    cmd_gen_card += ['-shortest', str(card_mp4)]

    rc = subprocess.call(cmd_gen_card)
    if rc != 0:
        print(f"[ERR] 生成字卡失敗, rc={rc}", file=sys.stderr)
        print("      常見原因：ffmpeg 缺 drawtext filter、字型檔損毀、或顏色字串寫錯。", file=sys.stderr)
        sys.exit(rc)

    print("[INFO] 正在拼接影片與字卡...")
    # 兩段以完全相同的參數重新編碼再 concat，避免播放器相容性問題。
    # setsar=1 是為了統一取樣比例——concat filter 要求解析度與 SAR 都一致。
    if has_audio:
        concat_filter = (
            "[0:v]setsar=1[v0];[1:v]setsar=1[v1];"
            "[v0][0:a][v1][1:a]concat=n=2:v=1:a=1[v][a]"
        )
        maps = ['-map', '[v]', '-map', '[a]']
    else:
        concat_filter = (
            "[0:v]setsar=1[v0];[1:v]setsar=1[v1];"
            "[v0][v1]concat=n=2:v=1:a=0[v]"
        )
        maps = ['-map', '[v]']

    cmd_concat = ['ffmpeg', '-y',
                  '-i', str(args.input_mp4),
                  '-i', str(card_mp4),
                  '-filter_complex', concat_filter]
    cmd_concat += maps
    cmd_concat += ['-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', pix_fmt]
    if has_audio:
        cmd_concat += ['-c:a', 'aac', '-b:a', '192k']
    else:
        cmd_concat += ['-an']
    cmd_concat += ['-movflags', '+faststart', str(args.output_mp4)]

    rc = subprocess.call(cmd_concat)
    if rc != 0:
        print(f"[ERR] 拼接失敗, rc={rc}", file=sys.stderr)
        sys.exit(rc)

    # 清除暫存目錄
    try:
        card_mp4.unlink()
        tmp_dir.rmdir()
    except Exception as e:
        print(f"[WARN] 清除暫存檔失敗: {e}")

    print("[DONE] 成功將字卡添加至短片結尾！")
    print(f"  - 輸出檔案: {args.output_mp4}")


if __name__ == '__main__':
    main()
