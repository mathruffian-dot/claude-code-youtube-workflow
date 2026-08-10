#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""環境自檢 — clone 完這個 repo 之後，請先跑這一支。

用法：
    python scripts/check-env.py

輸出說明：
    [OK]    這一項沒問題
    [INFO]  沒設定，但有合理的預設行為，不影響執行
    [WARN]  少了它，某些「步驟」會不能跑，但整條流程仍可開始
    [ERR]   少了它，整條流程跑不起來

exit code：
    只有出現 [ERR] 才會回傳 1；[WARN] 一律不擋
    （因為剪片不需要 API key、只做字幕不需要 ffmpeg 的 drawtext…等等）

安全性：
    本腳本只回報 API key「有沒有設定、從哪裡讀到」，
    絕對不會印出 key 的內容，也不會印出任何前綴或後綴。
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path


def _configure_console() -> None:
    """讓中文在 Windows cp950 主控台／被導向到檔案時都不會炸掉。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass


_configure_console()

# 這支腳本住在 <repo>/scripts/ 底下，往上一層就是 repo 根目錄
REPO_ROOT = Path(__file__).resolve().parent.parent

LEVELS = ("OK", "INFO", "WARN", "ERR")
_counts: dict[str, int] = {level: 0 for level in LEVELS}


# ---------------------------------------------------------------------------
# 輸出小工具
# ---------------------------------------------------------------------------
def display_width(text: str) -> int:
    """中文字在終端機佔兩格，分隔線才不會長短不一。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def section(title: str) -> None:
    print()
    print(f"-- {title} " + "-" * max(4, 58 - display_width(title)))


def report(level: str, message: str, *fixes: str) -> None:
    """印一行檢查結果，後面可跟數行「怎麼修」。"""
    _counts[level] = _counts.get(level, 0) + 1
    print(f"  [{level}]{' ' * (6 - len(level))}{message}")
    for fix in fixes:
        print(f"          -> {fix}")


def _file_has_content(path: Path) -> bool:
    """檔案存在且內容非空白（不讀出內容、不回傳內容）。"""
    try:
        if not path.is_file():
            return False
        return bool(path.read_text(encoding="utf-8", errors="ignore").strip())
    except OSError:
        return False


# ---------------------------------------------------------------------------
# 1. 基礎執行環境
# ---------------------------------------------------------------------------
def check_python() -> None:
    version = ".".join(str(n) for n in sys.version_info[:3])
    if sys.version_info >= (3, 10):
        report("OK", f"Python {version}（{sys.executable}）")
        return
    report(
        "ERR",
        f"Python {version} 太舊，本工作流需要 3.10 以上",
        "部分腳本用了 3.10 才有的型別語法（X | None），3.9 會直接 SyntaxError",
        "到 https://www.python.org/downloads/ 安裝新版，或用 pyenv / conda 切換",
    )


FFMPEG_INSTALL_HINTS = (
    "Windows：winget install Gyan.FFmpeg（或到 https://www.gyan.dev/ffmpeg/builds/ 下載 full build）",
    "macOS：brew install ffmpeg",
    "Linux：sudo apt install ffmpeg（或用發行版對應的套件管理器）",
    "裝完請重開終端機，確認 PATH 有更新",
)


def check_executable(name: str, purpose: str) -> str | None:
    path = shutil.which(name)
    if path:
        report("OK", f"{name}：{path}")
        return path
    report("ERR", f"PATH 中找不到 {name}（{purpose}）", *FFMPEG_INSTALL_HINTS)
    return None


# ---------------------------------------------------------------------------
# 2. ffmpeg 功能（filter 與中文字型）
# ---------------------------------------------------------------------------
def ffmpeg_filters_text() -> str | None:
    """取得 `ffmpeg -filters` 的輸出；拿不到就回 None。"""
    if not shutil.which("ffmpeg"):
        return None
    try:
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except Exception:
        return None
    return (result.stdout or "") + (result.stderr or "")


def check_filter(filters: str | None, name: str, need_lib: str, breaks: str) -> None:
    if filters is None:
        report("WARN", f"無法檢查 {name} filter（ffmpeg 不存在或無法執行）")
        return
    if re.search(rf"\b{re.escape(name)}\b", filters):
        report("OK", f"ffmpeg 有 {name} filter（{need_lib}）")
        return
    report(
        "WARN",
        f"ffmpeg 沒有 {name} filter（缺 {need_lib}）-> {breaks}",
        "多半是用了精簡版／static build；換成官方 full build 即可",
        *FFMPEG_INSTALL_HINTS[:3],
    )


# 常見的中文字型位置（依平台排列）。找到任何一個就算過關。
CJK_FONT_CANDIDATES = (
    # Windows
    "C:/Windows/Fonts/msjh.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/mingliu.ttc",
    # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    # Linux
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
)

# 掃描字型資料夾時，檔名含這些關鍵字就當作有中文字（小寫比對）
CJK_FONT_KEYWORDS = (
    "cjk", "msjh", "msyh", "simhei", "simsun", "mingliu", "kaiu",
    "pingfang", "heiti", "songti", "notosanstc", "notosanssc",
    "notosansjp", "notosanskr", "sourcehansans", "wqy", "taipeisans",
)

FONT_DIRS = (
    "C:/Windows/Fonts",
    "/System/Library/Fonts",
    "/Library/Fonts",
    "/usr/share/fonts",
    "/usr/local/share/fonts",
    "~/Library/Fonts",
    "~/.fonts",
    "~/.local/share/fonts",
)


def find_cjk_font() -> tuple[str, str] | None:
    """回傳 (字型路徑, 來源說明)；找不到回 None。"""
    env_font = os.environ.get("END_CARD_FONT", "").strip()
    if env_font and Path(env_font).is_file():
        return env_font, "環境變數 END_CARD_FONT"

    for candidate in CJK_FONT_CANDIDATES:
        path = Path(candidate)
        if path.is_file():
            return str(path), "常見字型路徑"

    scanned = 0
    for raw_dir in FONT_DIRS:
        directory = Path(raw_dir).expanduser()
        if not directory.is_dir():
            continue
        try:
            for entry in directory.rglob("*"):
                scanned += 1
                if scanned > 20000:  # 保險絲：字型資料夾異常龐大時不要卡住
                    return None
                if entry.suffix.lower() not in (".ttf", ".ttc", ".otf", ".otc"):
                    continue
                name = entry.name.lower()
                if any(keyword in name for keyword in CJK_FONT_KEYWORDS):
                    return str(entry), "字型資料夾掃描"
        except OSError:
            continue
    return None


def check_cjk_font() -> None:
    found = find_cjk_font()
    if found:
        path, source = found
        report("OK", f"中文字型：{path}（{source}）")
        return
    report(
        "WARN",
        "找不到中文字型 -> 短片結尾字卡會變成豆腐字（□□□），燒字幕也可能缺字",
        "Windows 內建微軟正黑體通常就有，若沒有請安裝思源黑體 / Noto Sans CJK",
        "macOS：內建 PingFang；Linux：sudo apt install fonts-noto-cjk",
        "裝好後可用環境變數指定：export END_CARD_FONT=/path/to/font.ttc",
    )


# ---------------------------------------------------------------------------
# 3. Python 套件
# ---------------------------------------------------------------------------
def check_auto_editor() -> None:
    try:
        result = subprocess.run(
            [sys.executable, "-m", "auto_editor", "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
    except Exception as exc:
        report(
            "ERR",
            f"auto-editor 無法啟動：{exc}",
            f"請執行：{Path(sys.executable).name} -m pip install auto-editor",
        )
        return

    output = (result.stdout or "") + (result.stderr or "")
    if "No module named" in output:
        report(
            "ERR",
            "找不到 auto-editor（智能剪口播 Step 2 會無法執行）",
            f"請執行：{Path(sys.executable).name} -m pip install auto-editor",
            "注意要裝在「你現在跑這支腳本的同一個 Python 環境」裡",
        )
        return

    first_line = next((line.strip() for line in output.splitlines() if line.strip()), "")
    if not first_line:
        report(
            "ERR",
            "auto-editor 沒有回傳版本資訊，可能安裝不完整",
            f"請重裝：{Path(sys.executable).name} -m pip install --force-reinstall auto-editor",
        )
        return

    # auto-editor 的 --version 回傳 exit code 255 是正常的，不要當成失敗
    note = "（--version 回 exit code 255 屬正常現象）" if result.returncode == 255 else ""
    report("OK", f"auto-editor：{first_line}{note}")


# ---------------------------------------------------------------------------
# 4. API keys（只印有沒有，永遠不印內容）
# ---------------------------------------------------------------------------
def check_groq_key() -> None:
    if os.environ.get("GROQ_API_KEY", "").strip():
        report("OK", "GROQ_API_KEY：已設定（來源：環境變數）")
        return

    key_file = Path.home() / ".groq_api_key"
    if _file_has_content(key_file):
        report("OK", f"GROQ_API_KEY：已設定（來源：{key_file}）")
        return

    report(
        "WARN",
        "找不到 Groq API key -> 語音轉字幕（Step 3）會停住，剪片與後續文案不受影響",
        "免費申請：https://console.groq.com -> API Keys -> Create API Key",
        "設環境變數 GROQ_API_KEY，或把 key 存成家目錄的 ~/.groq_api_key",
        "注意 ~/.groq_api_key 整份就是 key 本身，不要寫成 KEY=VALUE 格式",
        "詳細步驟見 docs/API-KEYS.md",
    )


# --- 僅 Claude 版需要（ChatGPT/Codex 版可整段刪除）---------------------------
# 以下兩項只有走 skills/cover-image/draw.py（OpenAI gpt-image-2）生封面時才需要。
# 姊妹 repo（ChatGPT App / Codex 版）用 agent 內建生圖，請把這兩個函式與
# main() 裡對應的兩行呼叫一起刪掉。
def _env_file_has_key(path: Path, key: str) -> bool:
    """判斷 KEY=VALUE 格式的檔案裡有沒有這個 key（不回傳值）。"""
    try:
        if not path.is_file():
            return False
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            if name.strip() == key and value.strip().strip("\"'"):
                return True
    except OSError:
        return False
    return False


def check_openai_key() -> None:
    if os.environ.get("OPENAI_API_KEY", "").strip():
        report("OK", "OPENAI_API_KEY：已設定（來源：環境變數）")
        return

    cwd_env = Path.cwd() / ".env"
    if _env_file_has_key(cwd_env, "OPENAI_API_KEY"):
        report("OK", f"OPENAI_API_KEY：已設定（來源：{cwd_env}）")
        return

    home_env = Path.home() / ".openai.env"
    if _env_file_has_key(home_env, "OPENAI_API_KEY"):
        report("OK", f"OPENAI_API_KEY：已設定（來源：{home_env}）")
        return

    report(
        "WARN",
        "找不到 OpenAI API key -> 只有「生封面」這一步會停住，其餘流程照跑",
        "申請：https://platform.openai.com -> API keys",
        "gpt-image-2 需要先完成 Individual 組織驗證，否則會回 403",
        "可設環境變數 OPENAI_API_KEY、複製 .env.example 成 .env、或建家目錄 ~/.openai.env",
        "注意 .env 讀的是「你執行指令時的工作目錄」，請在 repo 根目錄執行",
        "詳細步驟見 docs/API-KEYS.md",
    )


def check_openai_package() -> None:
    if importlib.util.find_spec("openai") is not None:
        report("OK", "Python 套件 openai：已安裝（draw.py 生封面需要）")
        return
    report(
        "WARN",
        "找不到 Python 套件 openai -> skills/cover-image/draw.py 會無法執行",
        f"請執行：{Path(sys.executable).name} -m pip install openai",
        "或直接 pip install -r requirements.txt",
    )
# --- 僅 Claude 版需要（結束）------------------------------------------------


# ---------------------------------------------------------------------------
# 5. 專案設定檔與素材
# ---------------------------------------------------------------------------
CONFIG_FILES = (
    ("channel.json", "頻道設定（AGENT_TAG、頻道名、字卡文字…）", "未提供時使用內建預設值"),
    ("vocab.json", "apply_vocab.py 的詞彙替換表", "檔案不存在＝完全不做替換"),
    ("dubious-terms.txt", "find_dubious_terms.py 的疑慮術語清單", "檔案不存在＝用空表，不會標出疑慮詞"),
    ("replacements.tsv", "finalize_subtitles.py 的內建替換表", "檔案不存在＝只套用 --replace 傳進來的規則"),
)


def check_config_files() -> None:
    config_dir = REPO_ROOT / "config"
    for filename, purpose, fallback in CONFIG_FILES:
        target = config_dir / filename
        if target.is_file():
            report("OK", f"config/{filename}：已建立（{purpose}）")
            continue

        example = config_dir / f"{Path(filename).stem}.example{Path(filename).suffix}"
        hints = [f"預設行為：{fallback}（不會報錯）"]
        if example.is_file():
            hints.append(f"要自訂就複製範本：config/{example.name} -> config/{filename}")
        report("INFO", f"config/{filename}：未建立（{purpose}）", *hints)


PERSONA_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")


def check_persona() -> None:
    persona_dir = REPO_ROOT / "assets" / "persona"
    if persona_dir.is_dir():
        images = sorted(
            p for p in persona_dir.iterdir()
            if p.is_file() and p.suffix.lower() in PERSONA_SUFFIXES
        )
    else:
        images = []

    if images:
        names = "、".join(p.name for p in images[:3])
        more = f" 等 {len(images)} 張" if len(images) > 3 else ""
        report("OK", f"assets/persona/ 有人物基準照：{names}{more}")
        return

    report(
        "WARN",
        "assets/persona/ 裡沒有人物基準照 -> 第一次生封面會失敗",
        "人物照刻意不進 repo（肖像權 + .gitignore 已擋），你必須自備一張",
        "規格：半身、去背 PNG、寬度 >= 600px、打光均勻、穿著固定，只放一張",
        "不想放真人照就改走「無真人封面」：生封面時拿掉 --edit 參數，改純文字/示意圖構圖",
    )


# ---------------------------------------------------------------------------
def main() -> int:
    print("=" * 62)
    print("  YouTube 自動化工作流 — 環境自檢（check-env）")
    print(f"  repo 根目錄：{REPO_ROOT}")
    print(f"  目前工作目錄：{Path.cwd()}")
    print("=" * 62)

    section("1. 基礎執行環境")
    check_python()
    check_executable("ffmpeg", "剪輯、轉檔、燒字幕都靠它")
    check_executable("ffprobe", "讀影片長度／解析度／幀率")

    section("2. ffmpeg 進階功能")
    filters = ffmpeg_filters_text()
    check_filter(filters, "drawtext", "libfreetype", "短片流程 S5 的結尾字卡會不能用")
    check_filter(filters, "subtitles", "libass", "燒字幕（短片流程 S6）會不能用")
    check_cjk_font()

    section("3. Python 套件")
    check_auto_editor()
    # --- 僅 Claude 版需要（ChatGPT/Codex 版可整段刪除）---
    check_openai_package()
    # --- 僅 Claude 版需要（結束）---

    section("4. API Key（只檢查有無，不會印出內容）")
    check_groq_key()
    # --- 僅 Claude 版需要（ChatGPT/Codex 版可整段刪除）---
    check_openai_key()
    # --- 僅 Claude 版需要（結束）---

    section("5. 專案設定與素材")
    check_config_files()
    check_persona()

    print()
    print("=" * 62)
    print(
        f"  結果：通過 {_counts['OK']} 項"
        f"／提示 {_counts['INFO']} 項"
        f"／警告 {_counts['WARN']} 項"
        f"／錯誤 {_counts['ERR']} 項"
    )
    if _counts["ERR"]:
        print("  [ERR] 有必要項目沒過，請先照上面的 -> 修好再開工")
        print("=" * 62)
        return 1
    if _counts["WARN"]:
        print("  [WARN] 必要項目都過了，可以開工；有警告的步驟跑到時會卡住")
    else:
        print("  一切就緒，可以把素材丟進 raw/<video-id>/ 開始跑了")
    print("=" * 62)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
