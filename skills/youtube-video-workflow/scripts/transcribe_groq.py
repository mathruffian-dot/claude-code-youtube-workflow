#!/usr/bin/env python3
"""透過 Groq Whisper API 做語音轉文字（STT），產出 word-level 時間碼 JSON。

用法：
  python transcribe_groq.py <audio_or_video> [--out raw.json]
                            [--model whisper-large-v3-turbo]
                            [--language zh]
                            [--prompt "..." | --prompt-file terms.txt]

典型位置（照工作流跑時）：
  python transcribe_groq.py "working/<video-id>/<video-id>.cut.mp4" \
      --out "working/<video-id>/_subtitles/raw.json"

輸出：Groq 的 verbose_json 原文，含 `segments`（句級）與 `words`（詞級）時間碼。
下一棒是 `resegment.py`，它吃的就是這份 JSON 的 `words`。

設計說明（刻意為之，改動前請先讀）：
  * **不依賴 `groq` 或 `requests` 套件**。本腳本用標準庫 `urllib` 手刻
    multipart/form-data 上傳，好處是「把整個 repo 複製到任何一台只有 Python
    的電腦就能跑」，不必先 pip install 一堆東西。若你想換成 SDK，請自行評估
    可攜性代價。
  * 影片檔（mp4/mov…）**可以直接餵**，不必先用 ffmpeg 抽音訊；只有在檔案超過
    大小上限時才會自動壓成暫存 mp3 上傳。
  * API key 只會出現在 HTTP 標頭裡，**任何情況下都不會被印到主控台或錯誤訊息**。

隱私提醒：使用本腳本代表**完整音訊內容會上傳到 Groq 的雲端服務**。若素材涉及
個資、未公開資料或敏感議題，請先自行評估是否可上傳。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import urllib.request
import urllib.error

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_CONSOLE_URL = "https://console.groq.com"
SIZE_LIMIT_MB = 24.0  # Groq 上限 25MB，留 1MB 緩衝
KEY_FILE = Path.home() / ".groq_api_key"

# 中性預設 prompt。要餵自己的專有名詞（人名、頻道名、產品名），
# 請用 --prompt 直接給，或把清單寫成文字檔用 --prompt-file 讀進來。
DEFAULT_PROMPT = "以下為繁體中文口語內容。"


def compress_audio(src: Path, temp_dir: Path | None = None) -> Path:
    """用 ffmpeg 壓成 16kHz mono 32kbps，存到暫存檔回傳 Path。

    temp_dir 預設是系統暫存目錄。**在受限沙箱下（例如只允許寫 workspace 內），
    系統暫存可能在可寫範圍之外**，這時要用 --temp-dir 指到專案內，
    例如 working/<video-id>/_tmp。
    """
    if not shutil.which("ffmpeg"):
        sys.exit("[ERR] 檔案太大需要 ffmpeg 壓縮，但找不到 ffmpeg")
    base = Path(temp_dir) if temp_dir else Path(tempfile.gettempdir())
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        sys.exit(
            f"[ERR] 無法建立暫存目錄 {base}：{e}\n"
            "      若你在受限沙箱下執行，請用 --temp-dir 指到可寫的專案目錄，\n"
            "      例如 --temp-dir \"working/<video-id>/_tmp\""
        )
    tmp = base / f"ytwf-transcribe-{os.getpid()}.mp3"
    cmd = [
        "ffmpeg", "-i", str(src),
        "-ac", "1", "-ar", "16000", "-b:a", "32k",
        "-y", str(tmp),
    ]
    print("[INFO] 壓縮中（16kHz mono 32kbps）...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"[ERR] ffmpeg 壓縮失敗：\n{result.stderr[-500:]}")
    new_mb = tmp.stat().st_size / 1024 / 1024
    print(f"[INFO] 壓縮完成：{new_mb:.1f} MB")
    return tmp


def _key_from_dotenv() -> str:
    """從目前工作目錄的 .env 撈 GROQ_API_KEY（KEY=VALUE 格式）。找不到回空字串。

    注意讀的是**目前工作目錄**的 .env，不是 repo 根目錄的。
    從別的資料夾執行時會讀不到——這種情況請改用環境變數或 ~/.groq_api_key。
    """
    dotenv = Path.cwd() / ".env"
    if not dotenv.is_file():
        return ""
    try:
        for line in dotenv.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            if k.strip() == "GROQ_API_KEY":
                return v.strip().strip("\"'")
    except OSError:
        pass
    return ""


def load_api_key() -> str:
    """依序尋找 Groq API Key：環境變數 → 目前工作目錄的 .env → 家目錄純 key 檔。

    兩種檔案格式**不一樣**，這是最常見的搞混點：
      - `.env`             → `GROQ_API_KEY=xxx`（KEY=VALUE）
      - `~/.groq_api_key`  → 整個檔案就是那串 key（純 key，沒有等號）

    找不到就印出申請指引後 exit 1；**永遠不會把 key 內容印出來**。
    """
    env_key = os.environ.get("GROQ_API_KEY")
    if env_key and env_key.strip():
        return env_key.strip()

    dotenv_key = _key_from_dotenv()
    if dotenv_key:
        return dotenv_key

    if KEY_FILE.exists():
        try:
            file_key = KEY_FILE.read_text(encoding="utf-8").strip()
        except OSError as e:
            sys.exit(f"[ERR] 讀取 {KEY_FILE} 失敗：{e}")
        if file_key:
            return file_key
        print(f"[WARN] {KEY_FILE} 存在但內容是空的", file=sys.stderr)

    print(
        "[ERR] 找不到 Groq API Key。請用下列任一種方式提供：\n"
        "\n"
        "  方式 A（環境變數，建議 CI／臨時使用）：\n"
        "    PowerShell : $env:GROQ_API_KEY = \"你的key\"\n"
        "    bash / zsh : export GROQ_API_KEY=\"你的key\"\n"
        "\n"
        "  方式 B（專案根目錄的 .env，KEY=VALUE 格式）：\n"
        "    GROQ_API_KEY=你的key\n"
        "    注意讀的是**目前工作目錄**的 .env，請在專案根目錄執行指令。\n"
        "\n"
        f"  方式 C（家目錄檔案，建議自己電腦長期使用）：把 key 存成 {KEY_FILE}\n"
        "    這是**純 key 檔**，整個檔案只放那串 key，\n"
        "    不要寫成 GROQ_API_KEY=xxx，也不要加引號。\n"
        "\n"
        f"  還沒有 key？到 {GROQ_CONSOLE_URL} 免費註冊後，\n"
        "  在 API Keys 頁面產生一組（免費額度即可跑完整條字幕流程）。\n"
        "\n"
        "  安全提醒：key 不要提交進 git，也不要貼進任何對話或 issue。",
        file=sys.stderr,
    )
    raise SystemExit(1)


def resolve_prompt(prompt: str | None, prompt_file: Path | None) -> str:
    """決定要送給 Groq 的 prompt。

    優先序：--prompt > --prompt-file > DEFAULT_PROMPT。
    --prompt-file 指到不存在／空的檔案時只警告並退回預設值，不中斷流程。
    """
    if prompt is not None:
        return prompt

    if prompt_file is not None:
        if not prompt_file.exists():
            print(
                f"[WARN] 找不到 prompt 檔 {prompt_file}，改用預設 prompt",
                file=sys.stderr,
            )
        else:
            try:
                text = prompt_file.read_text(encoding="utf-8").strip()
            except OSError as e:
                print(
                    f"[WARN] 讀取 prompt 檔 {prompt_file} 失敗（{e}），改用預設 prompt",
                    file=sys.stderr,
                )
                return DEFAULT_PROMPT
            if text:
                print(f"[INFO] 使用 prompt 檔：{prompt_file}（{len(text)} 字）")
                return text
            print(
                f"[WARN] prompt 檔 {prompt_file} 是空的，改用預設 prompt",
                file=sys.stderr,
            )

    return DEFAULT_PROMPT


def build_multipart(
    audio_path: Path, model: str, prompt: str, language: str
) -> tuple[bytes, str]:
    """手刻 multipart/form-data，避免依賴 requests 或 groq 套件。"""
    boundary = "----GroqBoundary7MA4YWxkTrZu0gW"
    crlf = b"\r\n"
    parts: list[bytes] = []

    def add_field(name: str, value: str) -> None:
        parts.append(f"--{boundary}".encode())
        parts.append(
            f'Content-Disposition: form-data; name="{name}"'.encode()
        )
        parts.append(b"")
        parts.append(value.encode("utf-8"))

    add_field("model", model)
    add_field("response_format", "verbose_json")
    add_field("timestamp_granularities[]", "word")
    add_field("timestamp_granularities[]", "segment")
    if language:
        add_field("language", language)
    if prompt:
        add_field("prompt", prompt)

    # Groq 認副檔名必須小寫；也避免非 ASCII 檔名引發編碼問題
    safe_name = "audio" + audio_path.suffix.lower()
    parts.append(f"--{boundary}".encode())
    parts.append(
        (
            f'Content-Disposition: form-data; name="file"; '
            f'filename="{safe_name}"'
        ).encode("utf-8")
    )
    parts.append(b"Content-Type: audio/mpeg")
    parts.append(b"")
    parts.append(audio_path.read_bytes())

    parts.append(f"--{boundary}--".encode())
    parts.append(b"")

    body = crlf.join(parts)
    content_type = f"multipart/form-data; boundary={boundary}"
    return body, content_type


def http_error_hint(code: int, size_mb: float) -> str:
    """把 Groq 常見的 HTTP 錯誤碼翻成「該怎麼辦」，避免使用者亂猜。"""
    if code in (502, 503, 504):
        return (
            f"這通常**不是伺服器壞掉**，而是上傳檔案太大（本次 {size_mb:.1f} MB）\n"
            "  被 Groq 前面的 Cloudflare 直接擋掉，於是回一個看起來像伺服器錯誤的 502。\n"
            f"  作法：先用 ffmpeg 壓小音訊，或把影片切段分批轉（單檔請壓到 {SIZE_LIMIT_MB:.0f} MB 以內）：\n"
            "    ffmpeg -i 來源.mp4 -vn -ac 1 -ar 16000 -b:a 32k 音訊.mp3"
        )
    if code == 401:
        return (
            "API Key 未通過驗證。三個最常見原因：\n"
            "  (1) key 字串尾端夾帶換行或空白 —— 尤其是用 echo 寫檔時多了 \\n；\n"
            f"      本腳本已自動 strip，但若你的 {KEY_FILE} 內含引號或 GROQ_API_KEY= 前綴仍會失敗（要純 key）。\n"
            "  (2) key 已在 console 被撤銷／重新產生，舊的那組失效了。\n"
            "  (3) 環境變數 GROQ_API_KEY 覆蓋了你剛更新的檔案（環境變數優先）。\n"
            f"  作法：到 {GROQ_CONSOLE_URL} 重新產生一組貼上再試。"
        )
    if code == 403:
        return "權限不足：這組 key 可能沒有 audio transcription 權限，或帳號被限制。"
    if code == 413:
        return (
            f"檔案超過 Groq 大小上限（本次 {size_mb:.1f} MB）。請壓縮或切段後重跑。"
        )
    if code == 429:
        return (
            "被限流了。可能是 (a) 短時間送太多次請求，或 (b) 當日／當月額度用完。\n"
            "  作法：等一兩分鐘再跑；長片建議一次跑一支不要平行送。\n"
            f"  額度用量可在 {GROQ_CONSOLE_URL} 的 Usage / Limits 頁查。"
        )
    if code == 400:
        return (
            "請求格式被拒。常見於 --model 名稱打錯，或 --language 不是合法的\n"
            "  ISO-639-1 語言代碼（中文是 zh，英文是 en）。"
        )
    if code >= 500:
        return "Groq 端暫時性錯誤，稍等幾分鐘重跑通常就會過。"
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(
        description="用 Groq Whisper 產生 word-level 時間碼 JSON（只用標準庫）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("audio", type=Path, help="音訊或影片檔（mp4 可直接餵，不必先抽音訊）")
    ap.add_argument("--out", type=Path, default=None,
                    help="輸出 JSON 路徑（預設：與輸入同名的 .groq.json）")
    ap.add_argument("--model", default="whisper-large-v3-turbo",
                    help="Groq 模型名稱（預設 whisper-large-v3-turbo）")
    ap.add_argument(
        "--language",
        default="zh",
        help=(
            "ISO-639-1 語言代碼，預設 zh（中文）。"
            "非中文內容請改成 en / ja / ko 等；"
            "同時注意下一棒 resegment.py 的斷句常數（每段秒數、字數上限、標點集、"
            "發語詞白名單）是為繁體中文口播調校的，換語言時要一併重調，"
            "否則字幕會過長或過碎。"
        ),
    )
    ap.add_argument(
        "--prompt",
        default=None,
        help=(
            "餵給 Whisper 的提示詞，用來提高專有名詞辨識率（人名、產品名、頻道名）。"
            f"未指定時用 --prompt-file，再沒有就用預設值：「{DEFAULT_PROMPT}」"
        ),
    )
    ap.add_argument(
        "--prompt-file",
        type=Path,
        default=None,
        help=(
            "從文字檔讀 prompt（方便長期維護自己的專有名詞清單）。"
            "優先序：--prompt > --prompt-file > 預設值。"
            "檔案不存在或內容為空時只警告並退回預設值，不中斷流程。"
        ),
    )
    ap.add_argument(
        "--temp-dir",
        type=Path,
        default=None,
        help=(
            "檔案超過 24MB 需要壓縮時，暫存檔要寫到哪裡。預設是系統暫存目錄。"
            "在受限沙箱下（例如代理人只被允許寫專案目錄內），系統暫存可能不可寫，"
            "這時請指到專案內，例如 working/<video-id>/_tmp。"
        ),
    )
    args = ap.parse_args()

    if not args.audio.exists():
        sys.exit(f"[ERR] 找不到音訊檔：{args.audio}")

    out = args.out or args.audio.with_suffix(".groq.json")
    prompt = resolve_prompt(args.prompt, args.prompt_file)
    api_key = load_api_key()  # 失敗會直接 exit 1，且不會外洩 key

    size_mb = args.audio.stat().st_size / 1024 / 1024
    print(f"[INFO] 檔案大小 {size_mb:.1f} MB，模型 {args.model}，語言 {args.language}")

    # 自動壓縮：超過 24 MB 改用低 bitrate 版本（避免 Groq 502/413）
    upload_path = args.audio
    tmp_compressed: Path | None = None
    if size_mb > SIZE_LIMIT_MB:
        tmp_compressed = compress_audio(args.audio, args.temp_dir)
        upload_path = tmp_compressed
        new_mb = tmp_compressed.stat().st_size / 1024 / 1024
        if new_mb > SIZE_LIMIT_MB:
            sys.exit(
                f"[ERR] 壓縮後仍 {new_mb:.1f} MB，超過 {SIZE_LIMIT_MB} MB 上限。"
                "請手動切段再分批處理。"
            )

    upload_mb = upload_path.stat().st_size / 1024 / 1024
    body, content_type = build_multipart(
        upload_path, args.model, prompt, args.language
    )
    req = urllib.request.Request(
        GROQ_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": content_type,
            "User-Agent": "ytwf-transcribe/1.0 (+python-urllib)",
            "Accept": "application/json",
        },
        method="POST",
    )

    print("[INFO] 上傳中...")
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        hint = http_error_hint(e.code, upload_mb)
        msg = f"[ERR] Groq API 錯誤 {e.code}：{err_body.strip()[:800]}"
        if hint:
            msg += f"\n\n[提示] {hint}"
        sys.exit(msg)
    except urllib.error.URLError as e:
        sys.exit(
            f"[ERR] 網路錯誤：{e}\n"
            "[提示] 檢查連線／Proxy／防火牆；公司網路常擋 api.groq.com。"
        )
    except json.JSONDecodeError as e:
        sys.exit(f"[ERR] Groq 回傳的不是合法 JSON：{e}")
    finally:
        # 清掉壓縮暫存檔（不論成功或失敗都清）
        if tmp_compressed is not None and tmp_compressed.exists():
            try:
                tmp_compressed.unlink()
            except OSError:
                pass

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    n_words = len(data.get("words", []))
    n_segs = len(data.get("segments", []))
    dur = data.get("duration", 0)
    print(f"[OK] 輸出 {out}（{n_words} 詞 / {n_segs} 段 / {dur:.1f}s）")
    if n_words == 0:
        print(
            "[WARN] 這份 JSON 沒有 word-level 時間碼，resegment.py 會退回用 segment 切段，"
            "字幕會比較粗糙。確認 --model 支援 word timestamps。",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
