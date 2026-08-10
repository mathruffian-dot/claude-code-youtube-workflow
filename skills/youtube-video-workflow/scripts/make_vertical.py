#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_vertical.py - 16:9 短片轉 9:16 直式（YouTube Shorts 用）。

做法（模糊背景填充，內容不裁切）：
  1. 同一畫面複製兩路：一路放大裁滿目標尺寸再高斯模糊當背景，
     一路等比縮到目標寬度置中當前景。
  2. 內容完整保留（螢幕示範不能裁掉 UI），上下由模糊背景補滿。
  3. 輸入建議用「已燒字幕版」，字幕直接跟著前景走，不用重燒。

用法：
  python make_vertical.py 輸入.mp4 --out 輸出_直式9x16.mp4

輸出尺寸預設 1080x1920；要產其他直式規格用 --width / --height。
"""
import argparse
import subprocess
import sys
from pathlib import Path


def build_filter(width: int, height: int) -> str:
    """組出模糊背景填充的 filter_complex（本體與預設 1080x1920 版完全相同）。"""
    return (
        "[0:v]split=2[a][b];"
        f"[a]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},gblur=sigma=25[bg];"
        f"[b]scale={width}:-2[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]"
    )


def probe_resolution(path: Path) -> tuple[int, int] | None:
    """讀出第一條視訊串流的寬高並轉成整數。

    刻意不做字串比對：ffprobe 的輸出可能帶多餘空白、換行，
    或因來源含多條串流而多印幾行，嚴格比對 "1080,1920" 會誤判成失敗。
    """
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, errors="replace",
    )
    for line in probe.stdout.splitlines():
        fields = [f.strip() for f in line.split(",") if f.strip()]
        if len(fields) < 2:
            continue
        try:
            return int(fields[0]), int(fields[1])
        except ValueError:
            continue
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="16:9 短片轉 9:16 直式（模糊背景填充）")
    ap.add_argument("input", type=Path, help="輸入 mp4（建議用已燒字幕版）")
    ap.add_argument("--out", type=Path, required=True, help="輸出 mp4")
    ap.add_argument("--crf", type=int, default=20, help="x264 品質，預設 20（數字愈小畫質愈好）")
    ap.add_argument("--audio-bitrate", default="192k",
                    help="音訊位元率，預設 192k（與管線前段的 clip_cut／add_end_card 一致）")
    ap.add_argument("--width", type=int, default=1080,
                    help="輸出寬度，預設 1080。改這兩個參數可產其他直式規格，"
                         "例如 --width 720 --height 1280")
    ap.add_argument("--height", type=int, default=1920,
                    help="輸出高度，預設 1920")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="印出完整 ffmpeg 指令與完整 stderr（除錯用）")
    args = ap.parse_args()

    if not args.input.exists():
        sys.exit(f"[ERR] 找不到輸入檔：{args.input}")
    if args.width <= 0 or args.height <= 0:
        sys.exit("[ERR] --width / --height 必須是正整數")
    if args.width % 2 or args.height % 2:
        sys.exit("[ERR] --width / --height 必須是偶數（H.264 編碼限制）")
    args.out.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg", "-y", "-i", str(args.input),
        "-filter_complex", build_filter(args.width, args.height),
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-crf", str(args.crf), "-preset", "medium",
        "-c:a", "aac", "-b:a", args.audio_bitrate,
        str(args.out),
    ]
    if args.verbose:
        print(f"[CMD] {' '.join(cmd)}")
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        stderr = r.stderr or ""
        if args.verbose:
            print(stderr)
        else:
            print(stderr[-2000:])
            if len(stderr) > 2000:
                print("[INFO] 以上只是 ffmpeg 訊息的末段；完整訊息請加 -v 重跑。")
        sys.exit(f"[ERR] ffmpeg 轉檔失敗：{args.out}")

    res = probe_resolution(args.out)
    if res is None:
        sys.exit(f"[ERR] 無法讀出輸出解析度，請確認檔案是否正常：{args.out}")
    if res != (args.width, args.height):
        sys.exit(f"[ERR] 輸出解析度異常：{res[0]}x{res[1]}"
                 f"（應為 {args.width}x{args.height}）")
    print(f"[OK] 直式輸出 {args.out}（{args.width}x{args.height}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
