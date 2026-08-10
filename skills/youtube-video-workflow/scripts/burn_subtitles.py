#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
burn_subtitles.py — 用 ffmpeg 把 SRT 燒進影片（硬字幕）

用法（位置參數順序與舊版完全相容）：
  python burn_subtitles.py <input_mp4> <input_srt> <output_mp4> [選項]

範例：
  python burn_subtitles.py \
    working/<video-id>/short-tmp/A/short_with_card.mp4 \
    working/<video-id>/short-tmp/A/short.srt \
    working/<video-id>/short-tmp/A/short_subtitled.mp4 \
    --font-name "Noto Sans CJK TC" --font-size 20

⚠️ 降級規則（務必遵守，這是本腳本最容易出事的地方）
  燒錄完成後**必須實際打開輸出影片看一眼**。
  若字幕顯示成豆腐字（□□□）或整排空白，代表系統找不到 --font-name 指定的字型；
  ffmpeg 在這種情況下**仍然會回傳 exit code 0（成功）**，不會有任何錯誤訊息。
  此時正確處理方式是：**改為交付外掛 SRT 字幕檔**，
  在交班紀錄註明「字型不可用、未燒錄」，**絕不可宣稱已完成燒錄**。

字型注意事項：
  --font-name 要填「系統裡實際存在的字型名稱」，不是字型檔名。
  例：Windows 用 "Microsoft JhengHei"（不是 msjh.ttc）、
      macOS 用 "PingFang TC"、Linux 用 "Noto Sans CJK TC"。
  想用不在系統字型庫的字型，把字型檔放進一個資料夾，用 --fonts-dir 指到它，
  再用 --font-name 填該字型的內部名稱。
  查名稱：Windows「設定 → 個人化 → 字型」；macOS「字體簿」；Linux `fc-list :lang=zh`。

依賴：ffmpeg（必須含 subtitles filter，即編譯時帶 --enable-libass）。
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_CRF = 20

# 各平台預設字型名稱（系統內建、通常一定存在）
PLATFORM_DEFAULT_FONT = {
    'win32': 'Microsoft JhengHei',
    'darwin': 'PingFang TC',
    'linux': 'Noto Sans CJK TC',
}


def _configure_console() -> None:
    """把 stdout/stderr 轉成 UTF-8，避免 Windows cp950 主控台印繁中或符號時直接炸掉。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass


def platform_key() -> str:
    """把 sys.platform 收斂成 PLATFORM_DEFAULT_FONT 的三個 key。"""
    if sys.platform.startswith('win'):
        return 'win32'
    if sys.platform == 'darwin':
        return 'darwin'
    return 'linux'


def default_font_name() -> str:
    return PLATFORM_DEFAULT_FONT[platform_key()]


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


def require_ffmpeg_subtitles() -> None:
    """ffmpeg 不存在或缺 subtitles filter 就直接中止，並說明怎麼修。"""
    if shutil.which('ffmpeg') is None:
        print("[ERR] 找不到 ffmpeg，請先安裝並加入 PATH。", file=sys.stderr)
        sys.exit(1)

    has = ffmpeg_has_filter('subtitles')
    if has is False:
        print(
            "[ERR] 你的 ffmpeg build 缺少 subtitles filter（沒有 libass），無法燒錄字幕。\n"
            "      請換成完整版 ffmpeg（編譯時需帶 --enable-libass）：\n"
            "        Windows : winget install Gyan.FFmpeg  或到 ffmpeg.org 下載 full build\n"
            "        macOS   : brew install ffmpeg\n"
            "        Linux   : sudo apt install ffmpeg（Debian/Ubuntu 官方套件已含）\n"
            "      驗證方式：ffmpeg -filters | grep subtitles\n"
            "      在修好之前，請改為交付外掛 SRT 字幕檔，不要宣稱已燒錄。",
            file=sys.stderr,
        )
        sys.exit(1)
    if has is None:
        print("[WARN] 無法列出 ffmpeg filters，略過 subtitles 檢查，直接嘗試執行。")


def escape_filter_value(value: str) -> str:
    """跳脫要塞進 ffmpeg filter 單引號內的一般字串（例如 force_style）。"""
    return str(value).replace('\\', r'\\').replace("'", r"'\''")


def escape_filter_path(path: str) -> str:
    """
    把檔案路徑轉成能安全塞進 ffmpeg filter 單引號內的字串。

    反斜線一律換成正斜線（避免被當跳脫字元），磁碟機代號的冒號要跳脫。
    例：C:\\fonts → C\\:/fonts
    """
    s = str(path).replace('\\', '/')
    s = s.replace(':', r'\:')
    s = s.replace("'", r"'\''")
    return s


def build_force_style(font_name: str | None, font_size: int, extra: str | None) -> str:
    """
    組出 libass 的 force_style 字串。

    font_size 為 ASS 座標單位（ffmpeg 由 SRT 轉 ASS 時的預設畫布是 384x288，
    再等比縮放到影片實際解析度），給 0 代表不指定、沿用 ffmpeg 預設。
    使用者的 --force-style 放在最後，同名項目以使用者的為準。
    """
    parts = []
    if font_name:
        parts.append(f"FontName={font_name}")
    if font_size > 0:
        parts.append(f"FontSize={font_size}")
    if extra:
        parts.append(extra.strip().strip(','))
    return ','.join(p for p in parts if p)


def burn(mp4_path, srt_path, out_path,
         font_name: str | None = None,
         font_size: int = 0,
         fonts_dir=None,
         force_style: str | None = None,
         crf: int = DEFAULT_CRF) -> int:
    """
    把 srt_path 燒進 mp4_path，輸出到 out_path，回傳 ffmpeg 的 exit code。

    內部會 chdir 到 SRT 所在目錄再跑 ffmpeg（規避 Windows 路徑跳脫問題），
    並以 try/finally 保證工作目錄一定還原——即使 ffmpeg 拋出例外也一樣。
    注意：因為會動到行程層級的 cwd，**不可在多執行緒環境中呼叫**。
    """
    mp4_path = Path(mp4_path).resolve()
    srt_path = Path(srt_path).resolve()
    out_path = Path(out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # subtitles filter 只吃相對檔名，所以先切到 SRT 所在目錄
    original_cwd = os.getcwd()
    work_dir = srt_path.parent

    filter_parts = [f"subtitles='{escape_filter_path(srt_path.name)}'"]
    if fonts_dir:
        filter_parts.append(f"fontsdir='{escape_filter_path(Path(fonts_dir).resolve())}'")
    style = build_force_style(font_name, font_size, force_style)
    if style:
        filter_parts.append(f"force_style='{escape_filter_value(style)}'")
    vf = ':'.join(filter_parts)

    cmd = [
        "ffmpeg", "-y",
        "-i", str(mp4_path),
        "-vf", vf,
        "-c:v", "libx264", "-crf", str(crf),
        "-c:a", "copy",
        str(out_path)
    ]

    try:
        os.chdir(work_dir)
        print(f"[INFO] 工作目錄: {work_dir}")
        print(f"[INFO] 執行指令: {' '.join(cmd)}")
        rc = subprocess.call(cmd)
    finally:
        # 不論成功、失敗或例外，工作目錄都要還原
        os.chdir(original_cwd)
    return rc


def main() -> int:
    _configure_console()
    ap = argparse.ArgumentParser(
        description='用 ffmpeg 把 SRT 燒進影片（硬字幕）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "【降級規則】燒完務必實際看一眼輸出畫面。若出現豆腐字（□□□），\n"
            "  代表系統沒有該字型——ffmpeg 這時仍會回傳 0，不會報錯。\n"
            "  請改為交付外掛 SRT 字幕檔，並註明未燒錄，不可宣稱已完成燒錄。"
        ),
    )
    ap.add_argument('input_mp4', help='輸入影片')
    ap.add_argument('srt', help='SRT 字幕檔')
    ap.add_argument('output_mp4', help='輸出影片')
    ap.add_argument('--font-name', default=None,
                    help='字幕字型「名稱」（不是檔名），需為系統中實際存在的字型；'
                         f'預設依平台自動選擇（本機預設：{default_font_name()}）。'
                         '傳空字串 "" 可停用，改由 ffmpeg 自行決定')
    ap.add_argument('--font-size', type=int, default=0,
                    help='字級（ASS 座標單位，畫布 384x288 等比縮放到影片解析度）；'
                         '0＝不指定、沿用 ffmpeg 預設，短片建議 20–24')
    ap.add_argument('--fonts-dir', default=None,
                    help='額外字型資料夾；字型沒安裝到系統時，把字型檔放這裡再搭配 --font-name 使用')
    ap.add_argument('--force-style', default=None,
                    help="附加的 libass force_style 設定，逗號分隔，"
                         "例：\"OutlineColour=&H80000000,BorderStyle=3,MarginV=40\"；"
                         "與 --font-name/--font-size 衝突時以本參數為準")
    ap.add_argument('--crf', type=int, default=DEFAULT_CRF,
                    help=f'libx264 品質參數，數字越小畫質越好、檔案越大（預設 {DEFAULT_CRF}）')
    args = ap.parse_args()

    in_mp4 = Path(args.input_mp4)
    in_srt = Path(args.srt)
    if not in_mp4.is_file():
        print(f"[ERR] 找不到輸入影片: {in_mp4}", file=sys.stderr)
        return 1
    if not in_srt.is_file():
        print(f"[ERR] 找不到字幕檔: {in_srt}", file=sys.stderr)
        return 1

    require_ffmpeg_subtitles()

    # 未指定時用平台預設；使用者明確傳空字串代表「不要指定字型」
    font_name = default_font_name() if args.font_name is None else args.font_name.strip()

    rc = burn(
        in_mp4, in_srt, args.output_mp4,
        font_name=font_name or None,
        font_size=args.font_size,
        fonts_dir=args.fonts_dir,
        force_style=args.force_style,
        crf=args.crf,
    )

    if rc == 0:
        print(f"[DONE] 已輸出: {Path(args.output_mp4).resolve()}")
        print("[CHECK] 請實際開啟影片確認字幕不是豆腐字（□□□）；"
              "若是豆腐字，請改交付外掛 SRT，不可宣稱已燒錄。")
    else:
        print(f"[ERR] 燒錄失敗, rc={rc}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
