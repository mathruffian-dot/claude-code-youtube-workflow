"""OpenAI gpt-image-2 生圖／改圖工具，支援跨程序節流、重試與續做。

本檔在這條 YouTube 工作流裡的角色是「封面產生器」。典型用法是在 repo 根目錄執行，
把人物基準照當 --edit 輸入，直接把封面寫進該支影片的輸出資料夾。

用法範例（都請在 repo 根目錄執行）
----------------------------------
產出 output/<影片標題>/cover.png（1536x1024 橫式封面，延續人物基準照）：

    python skills/cover-image/draw.py "YouTube 封面 16:9，深色底加單一強調色。畫面右側放置輸入基準照中的人物，人物樣貌與服裝完全延續輸入圖不要更動。左半邊放兩行超粗黑體中文主標題與一行細字系列標籤。不要：純白底、寫實生活感、3D 浮雕字。" --edit "assets/persona/<YOUR_PERSONA>.png" --size 1536x1024 --quality low --name cover --exact-name --outdir "output/<影片標題>"

沒有人物基準照時，走純文字封面（不帶 --edit）：

    python skills/cover-image/draw.py "YouTube 封面 16:9，深色底加單一強調色，中央一台發光的終端機視窗，左上角細字系列標籤。無人物。" --size 1536x1024 --quality low --name cover --exact-name --outdir "output/<影片標題>"

一次生 4 張候選封面挑一張（要比較就不要加 --exact-name，否則會互相覆蓋）：

    python skills/cover-image/draw.py "<封面 prompt>" --n 4 --size 1536x1024 --name cover-candidate --outdir "output/<影片標題>"

上一輪只成功一半時續做（manifest 路徑由前一輪的 MANIFEST= 那行印出）：

    python skills/cover-image/draw.py --resume "output/<影片標題>/cover_20260101_120000_ab12cd34.json"

注意事項
--------
- 預設 --quality low。封面、教學插圖、社群圖用 low 就夠，且比 medium 便宜約 4 倍；
  要升 medium/high 請先停下來問使用者，不要自作主張。
- --size 只支援 1024x1024 / 1536x1024 / 1024x1536 / auto，沒有真正的 16:9。
  封面實務用 1536x1024（3:2）；若要嚴格 16:9，自行後製裁成 1280x720。
- --edit 一次只能吃一張輸入圖。做人物封面時每一次都要重新用「原始基準照」，
  絕不可拿上一張生成的封面當輸入 —— 模型會放大誤差，人物會逐代漂移，而且不會報錯。
- prompt 只描述位置與場景就好，不要重新描述五官／髮型／穿著；描述和基準照打架時
  模型會妥協，產生四不像。
- 隱私：使用 --edit 代表你的輸入圖片（含人物照）會上傳到 OpenAI。用真人照片前請自行評估。
- 本檔對「目前工作目錄」敏感：.env 讀的是 cwd 的 .env、--outdir 相對路徑也相對於 cwd、
  未指定 --outdir 時會依 cwd 有沒有 slides/ 決定預設輸出位置。請固定在 repo 根目錄執行，
  或一律給絕對路徑。
- 節流狀態寫在 ~/.cache/draw-skill/，同一台機器上所有並行的生圖程序共用同一份速率預算。
  不要為了規避 API 限制去刪這個目錄；程序被強制中斷時鎖目錄最多殘留 5 分鐘就會自動視為過期。
- API key 申請、存放位置與費用說明見 docs/API-KEYS.md。
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import random
import re
import shutil
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

MODEL = "gpt-image-2"
DEFAULT_SIZE = "1024x1024"
DEFAULT_QUALITY = "low"
DEFAULT_N = 1
DEFAULT_CONCURRENCY = 2
DEFAULT_IPM = 18
DEFAULT_MAX_RETRIES = 5
VALID_SIZES = ("1024x1024", "1536x1024", "1024x1536", "auto")
STATE_ROOT = Path.home() / ".cache" / "draw-skill"
RATE_STATE = STATE_ROOT / "rate-limit.json"
RATE_LOCK = STATE_ROOT / "rate-limit.lock"
KEY_DOC = "docs/API-KEYS.md"
_manifest_lock = threading.Lock()
_hint_lock = threading.Lock()
_printed_hints: set[str] = set()


def _configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def load_env_from_file(path: Path) -> None:
    if not path.exists():
        return
    with path.open(encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_env() -> None:
    load_env_from_file(Path.cwd() / ".env")
    load_env_from_file(Path.home() / ".openai.env")


def resolve_outdir(user_outdir: str | None) -> Path:
    if user_outdir:
        return Path(user_outdir).expanduser().resolve()
    cwd = Path.cwd()
    return (cwd / "slides" / "generated") if (cwd / "slides").exists() else (cwd / "generated")


def _safe_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip()).strip(".-")
    return cleaned or "image"


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    temp_path = path.with_suffix(path.suffix + f".{uuid.uuid4().hex}.tmp")
    temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(path)


def _acquire_rate_lock(timeout: float = 180.0, stale_after: float = 300.0) -> None:
    STATE_ROOT.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    while True:
        try:
            RATE_LOCK.mkdir()
            return
        except FileExistsError:
            try:
                age = time.time() - RATE_LOCK.stat().st_mtime
                if age > stale_after:
                    shutil.rmtree(RATE_LOCK, ignore_errors=True)
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() >= deadline:
                raise TimeoutError("等待共用生圖佇列逾時")
            time.sleep(0.1 + random.random() * 0.15)


def _release_rate_lock() -> None:
    try:
        RATE_LOCK.rmdir()
    except FileNotFoundError:
        pass


def wait_for_rate_slot(ipm: int) -> None:
    interval = 60.0 / ipm
    _acquire_rate_lock()
    try:
        last_started = 0.0
        if RATE_STATE.exists():
            try:
                last_started = float(json.loads(RATE_STATE.read_text(encoding="utf-8")).get("last_started", 0.0))
            except (ValueError, TypeError, json.JSONDecodeError, OSError):
                last_started = 0.0
        wait_seconds = max(0.0, interval - (time.time() - last_started))
        if wait_seconds:
            time.sleep(wait_seconds)
        _atomic_write_json(RATE_STATE, {"last_started": time.time(), "ipm": ipm})
    finally:
        _release_rate_lock()


def _http_status(exc: Exception) -> int | None:
    """從 OpenAI SDK 例外取出 HTTP 狀態碼；取不到回 None。"""
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        return status
    status = getattr(getattr(exc, "response", None), "status_code", None)
    return status if isinstance(status, int) else None


def _is_quota_exhausted(exc: Exception) -> bool:
    """判斷這個 429 是「餘額用完」而不是「請求太密集」。餘額用完重試再多次也不會過。"""
    text = str(exc).lower()
    return any(
        marker in text
        for marker in ("insufficient_quota", "exceeded your current quota", "billing_hard_limit")
    )


def explain_api_error(exc: Exception) -> str | None:
    """把 OpenAI 常見錯誤翻成可行動的中文說明；認不出來就回 None（交給原始訊息）。"""
    text = str(exc).lower()
    status = _http_status(exc)

    if isinstance(exc, ModuleNotFoundError) and "openai" in text:
        return (
            "[錯誤] 沒有安裝 openai 套件，無法呼叫生圖 API。\n"
            "  -> pip install openai        （或 pip install -r requirements.txt）"
        )

    if status == 401 or "invalid_api_key" in text or "incorrect api key" in text:
        return (
            "[401] OpenAI 拒絕這把 API key。\n"
            "  常見原因：key 複製時多了空白或換行、key 已在 console 撤銷、\n"
            "  或 shell 裡還留著舊的環境變數蓋過了 .env（環境變數優先序最高）。\n"
            f"  -> 重新產生 key 並依 {KEY_DOC} 的說明存放。"
        )

    if status == 403 or "must be verified" in text or "organization must be verified" in text:
        return (
            "[403] 這通常不是 key 打錯，而是「OpenAI 組織尚未完成 Individual 驗證」。\n"
            "  gpt-image-2 硬性要求組織通過驗證才能呼叫，未驗證一律回 403。\n"
            "  -> 到 platform.openai.com → Settings → Organization → General → Verify Organization\n"
            "     完成 Individual 驗證（需身分證件與臉部驗證），生效可能要等幾分鐘到數小時。\n"
            f"  -> 詳細步驟見 {KEY_DOC}。"
        )

    if _is_quota_exhausted(exc):
        return (
            "[429] 帳戶餘額不足（insufficient_quota），這不是流量限制，重試再多次也不會過。\n"
            "  OpenAI API 是預付制，餘額為 0 時所有請求都會失敗。\n"
            "  -> 到 platform.openai.com → Billing 加值後再重跑。"
        )

    if status == 429 or "rate limit" in text:
        return (
            "[429] 短時間內請求過多，已超過每分鐘上限。\n"
            "  本腳本內建節流（預設 18 IPM）並會尊重 Retry-After 自動退避；\n"
            "  同一台機器上多個生圖程序共用 ~/.cache/draw-skill/ 的速率預算。\n"
            "  -> 稍後重跑，或加 --ipm 調低速率。不要刪 ~/.cache/draw-skill/ 來規避限制。"
        )

    if "content_policy" in text or "safety system" in text or "content policy" in text:
        return (
            "[內容政策] 提示詞或輸入圖片被 OpenAI 的安全機制擋下，這不是流量或金鑰問題。\n"
            "  -> 改寫 prompt，或換一張輸入圖片；重試同一份內容不會成功。"
        )

    return None


def print_api_error_hint(exc: Exception) -> None:
    """印出中文說明。多張平行生圖時同一種錯誤只印一次，避免洗版。"""
    message = explain_api_error(exc)
    if not message:
        return
    key = message.splitlines()[0]
    with _hint_lock:
        if key in _printed_hints:
            return
        _printed_hints.add(key)
    print(message, file=sys.stderr)


def _retry_after_seconds(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    value = headers.get("retry-after") or headers.get("Retry-After")
    try:
        return max(0.0, float(value)) if value is not None else None
    except (TypeError, ValueError):
        return None


def _call_with_retry(operation: Callable[[], Any], ipm: int, max_retries: int, label: str) -> Any:
    from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError

    retryable = (RateLimitError, APIConnectionError, APITimeoutError, InternalServerError)
    for attempt in range(max_retries + 1):
        wait_for_rate_slot(ipm)
        try:
            return operation()
        except retryable as exc:
            if _is_quota_exhausted(exc):
                raise  # 餘額用完，重試只是白等
            if attempt >= max_retries:
                raise
            retry_after = _retry_after_seconds(exc)
            delay = retry_after if retry_after is not None else min(60.0, (2 ** attempt) + random.random())
            print(f"[{label}] 暫時性錯誤，{delay:.1f} 秒後重試（{attempt + 1}/{max_retries}）", file=sys.stderr)
            time.sleep(delay)
    raise RuntimeError("重試流程意外結束")


def _save_image(result: Any, name: str, outdir: Path, index: int, exact_name: bool = False) -> Path:
    item = result.data[0]
    if not getattr(item, "b64_json", None):
        raise RuntimeError("API 成功回應但沒有圖片資料")
    if exact_name:
        # 直接產出 <name>.png，省掉「生完再手動改名成 cover.png、再刪時間戳版」的例行步驟。
        out_path = outdir / f"{name}.png"
        if out_path.exists():
            print(f"[覆蓋] 已存在同名檔案，將被覆寫：{out_path}", file=sys.stderr)
    else:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        unique = uuid.uuid4().hex[:8]
        out_path = outdir / f"{name}_{stamp}_{index:02d}_{unique}.png"
    out_path.write_bytes(base64.b64decode(item.b64_json))
    return out_path.resolve()


def _new_manifest(args: argparse.Namespace, prompt: str, outdir: Path) -> tuple[Path, dict[str, Any]]:
    run_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
    manifest_path = outdir / f"{_safe_name(args.name)}_{run_id}.json"
    manifest = {
        "version": 1,
        "status": "running",
        "model": MODEL,
        "prompt": prompt,
        "mode": "edit" if args.edit else "generate",
        "edit": str(Path(args.edit).expanduser().resolve()) if args.edit else None,
        "mask": str(Path(args.mask).expanduser().resolve()) if args.mask else None,
        "size": args.size,
        "quality": args.quality,
        "requested": args.n,
        "completed": 0,
        "files": [],
        "errors": [],
        "name": _safe_name(args.name),
        "exact_name": bool(args.exact_name),
        "outdir": str(outdir),
        "concurrency": args.concurrency,
        "ipm": args.ipm,
        "max_retries": args.max_retries,
        "created_at": datetime.now().astimezone().isoformat(),
        "updated_at": datetime.now().astimezone().isoformat(),
    }
    _atomic_write_json(manifest_path, manifest)
    return manifest_path.resolve(), manifest


def _load_resume(path: Path) -> tuple[Path, dict[str, Any]]:
    manifest_path = path.expanduser().resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    required = ("prompt", "requested", "completed", "outdir", "name", "size", "quality")
    missing = [key for key in required if key not in manifest]
    if missing:
        raise ValueError(f"manifest 缺少欄位：{', '.join(missing)}")
    return manifest_path, manifest


def _update_manifest(path: Path, manifest: dict[str, Any]) -> None:
    manifest["updated_at"] = datetime.now().astimezone().isoformat()
    _atomic_write_json(path, manifest)


def _make_operation(client: Any, manifest: dict[str, Any]) -> Callable[[], Any]:
    if manifest.get("mode") != "edit":
        return lambda: client.images.generate(
            model=MODEL,
            prompt=manifest["prompt"],
            size=manifest["size"],
            quality=manifest["quality"],
            n=1,
        )

    image_path = Path(manifest["edit"])
    mask_path = Path(manifest["mask"]) if manifest.get("mask") else None

    def edit_operation() -> Any:
        with ExitStack() as stack:
            kwargs: dict[str, Any] = {
                "model": MODEL,
                "image": stack.enter_context(image_path.open("rb")),
                "prompt": manifest["prompt"],
                "size": manifest["size"],
                "quality": manifest["quality"],
                "n": 1,
            }
            if mask_path:
                kwargs["mask"] = stack.enter_context(mask_path.open("rb"))
            return client.images.edit(**kwargs)

    return edit_operation


def run_job(manifest_path: Path, manifest: dict[str, Any]) -> list[Path]:
    from openai import OpenAI

    remaining = int(manifest["requested"]) - int(manifest["completed"])
    if remaining <= 0:
        manifest["status"] = "completed"
        _update_manifest(manifest_path, manifest)
        print(f"工作已完成：{manifest_path}")
        return [Path(path) for path in manifest.get("files", [])]

    edit_path = Path(manifest["edit"]) if manifest.get("edit") else None
    mask_path = Path(manifest["mask"]) if manifest.get("mask") else None
    if edit_path and not edit_path.exists():
        raise FileNotFoundError(f"找不到來源圖片：{edit_path}")
    if mask_path and not mask_path.exists():
        raise FileNotFoundError(f"找不到遮罩圖片：{mask_path}")

    outdir = Path(manifest["outdir"])
    outdir.mkdir(parents=True, exist_ok=True)
    client = OpenAI()
    operation = _make_operation(client, manifest)
    start_index = int(manifest["completed"]) + 1
    indexes = range(start_index, int(manifest["requested"]) + 1)
    saved_this_run: list[Path] = []

    def worker(index: int) -> tuple[int, Path]:
        result = _call_with_retry(
            operation,
            int(manifest.get("ipm", DEFAULT_IPM)),
            int(manifest.get("max_retries", DEFAULT_MAX_RETRIES)),
            f"圖片 {index}",
        )
        return index, _save_image(result, manifest["name"], outdir, index, bool(manifest.get("exact_name")))

    with ThreadPoolExecutor(max_workers=int(manifest.get("concurrency", DEFAULT_CONCURRENCY))) as executor:
        futures = {executor.submit(worker, index): index for index in indexes}
        for future in as_completed(futures):
            index = futures[future]
            try:
                _, out_path = future.result()
                with _manifest_lock:
                    manifest["files"].append(str(out_path))
                    manifest["completed"] = len(manifest["files"])
                    _update_manifest(manifest_path, manifest)
                saved_this_run.append(out_path)
                print(f"[OK {manifest['completed']}/{manifest['requested']}] {out_path}")
            except Exception as exc:  # 保留其他工作成果，最後以非零狀態結束
                with _manifest_lock:
                    manifest["errors"].append({"index": index, "type": type(exc).__name__, "message": str(exc)})
                    _update_manifest(manifest_path, manifest)
                print(f"[FAIL 圖片 {index}] {type(exc).__name__}: {exc}", file=sys.stderr)
                print_api_error_hint(exc)

    manifest["status"] = "completed" if int(manifest["completed"]) >= int(manifest["requested"]) else "partial"
    _update_manifest(manifest_path, manifest)
    print(f"MANIFEST={manifest_path}")
    if manifest["status"] != "completed":
        print(f"續做：python \"{Path(__file__).resolve()}\" --resume \"{manifest_path}\"", file=sys.stderr)
        raise RuntimeError(f"只完成 {manifest['completed']}/{manifest['requested']} 張")
    return saved_this_run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="OpenAI gpt-image-2 生圖／改圖（具備排隊節流、自動重試與續做）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "常用範例（在 repo 根目錄執行）：\n"
            "  # 依人物基準照產出封面，直接命名為 cover.png\n"
            "  python skills/cover-image/draw.py \"<封面 prompt>\" --edit \"assets/persona/<YOUR_PERSONA>.png\" \\\n"
            "      --size 1536x1024 --quality low --name cover --exact-name --outdir \"output/<影片標題>\"\n"
            "\n"
            "  # 一次生 4 張候選（不要加 --exact-name，否則會互相覆蓋）\n"
            "  python skills/cover-image/draw.py \"<封面 prompt>\" --n 4 --size 1536x1024 --name cover-candidate\n"
            "\n"
            "重點提醒：\n"
            "  * --size 沒有真正的 16:9，封面實務用 1536x1024（3:2）。\n"
            "  * --edit 一次只吃一張輸入圖；每次都要用原始基準照，不可拿上一張生成圖當輸入。\n"
            "  * 預設 --quality low；要升 medium/high 請先問使用者。\n"
            "  * 節流狀態在 ~/.cache/draw-skill/，多程序共用，不要刪它來規避 API 限制。\n"
        ),
    )
    parser.add_argument("prompt", nargs="*", help="要畫什麼／如何修改")
    parser.add_argument("--edit", metavar="IMAGE_PATH", help="改圖模式：來源圖片")
    parser.add_argument("--mask", metavar="MASK_PATH", help="遮罩圖片，需搭配 --edit")
    parser.add_argument("--size", default=DEFAULT_SIZE, choices=VALID_SIZES)
    parser.add_argument("--quality", default=DEFAULT_QUALITY, choices=("low", "medium", "high", "auto"))
    parser.add_argument("--n", type=int, default=DEFAULT_N, choices=range(1, 9), metavar="1-8")
    parser.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY, choices=range(1, 4), metavar="1-3")
    parser.add_argument("--ipm", type=int, default=int(os.getenv("DRAW_IPM", DEFAULT_IPM)), choices=range(1, 21), metavar="1-20")
    parser.add_argument("--max-retries", type=int, default=DEFAULT_MAX_RETRIES, choices=range(0, 9), metavar="0-8")
    parser.add_argument("--name", default="image", help="輸出檔名前綴")
    parser.add_argument(
        "--exact-name",
        action="store_true",
        help="輸出檔名不加時間戳，直接存成 <name>.png；同名檔會被覆寫。只能搭配 --n 1。"
        "產封面時用 --name cover --exact-name 就直接得到 cover.png，省掉事後改名與刪時間戳版",
    )
    parser.add_argument("--outdir", help="輸出目錄（相對路徑相對於目前工作目錄，建議給絕對路徑）")
    parser.add_argument("--resume", metavar="MANIFEST_PATH", help="繼續未完成工作")
    return parser


def main() -> int:
    _configure_console()
    load_env()
    args = build_parser().parse_args()
    if not os.getenv("OPENAI_API_KEY"):
        print(
            "錯誤：找不到 OPENAI_API_KEY。讀取順序為 環境變數 → 目前工作目錄的 .env → ~/.openai.env\n"
            "  注意 .env 讀的是「目前工作目錄」，不是 repo 根目錄；請在 repo 根目錄執行。\n"
            "  注意 ~/.openai.env 要寫成 OPENAI_API_KEY=sk-... 的 KEY=VALUE 格式，不是純 key。\n"
            f"  申請與存放方式見 {KEY_DOC}",
            file=sys.stderr,
        )
        return 1

    try:
        if args.resume:
            manifest_path, manifest = _load_resume(Path(args.resume))
            manifest["status"] = "running"
            manifest["errors"] = []
            _update_manifest(manifest_path, manifest)
        else:
            if not args.prompt:
                raise ValueError("請提供提示詞，或使用 --resume MANIFEST_PATH")
            if args.mask and not args.edit:
                raise ValueError("--mask 必須搭配 --edit")
            if args.exact_name and args.n != 1:
                raise ValueError(
                    "--exact-name 只能搭配 --n 1，否則多張圖會全部寫到同一個檔名互相覆蓋。"
                    "要一次生多張候選請拿掉 --exact-name，讓檔名帶時間戳"
                )
            outdir = resolve_outdir(args.outdir)
            outdir.mkdir(parents=True, exist_ok=True)
            manifest_path, manifest = _new_manifest(args, " ".join(args.prompt), outdir)

        action = "改圖中" if manifest.get("mode") == "edit" else "生圖中"
        print(
            f"{action}…（{MODEL}, {manifest['size']}, {manifest['quality']}, "
            f"{manifest['completed']}/{manifest['requested']}, concurrency={manifest.get('concurrency', DEFAULT_CONCURRENCY)}, "
            f"ipm={manifest.get('ipm', DEFAULT_IPM)}）",
            file=sys.stderr,
        )
        run_job(manifest_path, manifest)
        return 0
    except KeyboardInterrupt:
        print("已中止；已完成圖片與 manifest 會保留。", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"錯誤：{type(exc).__name__}: {exc}", file=sys.stderr)
        print_api_error_hint(exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
