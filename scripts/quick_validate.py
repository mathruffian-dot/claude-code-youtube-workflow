#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""repo 自我健檢 — 改造這個模板的人在「公開之前」跑的最後一道防線。

用法：
    python scripts/quick_validate.py              # 標準檢查
    python scripts/quick_validate.py --all        # 連 raw/ working/ output/ 一起掃
    python scripts/quick_validate.py --add-keyword 你的暱稱   # 產生自訂關鍵字的雜湊值

檢查項目：
    1. skills/youtube-video-workflow/SKILL.md 存在、有 YAML frontmatter、name/description 非空
    2. SKILL.md 內提到的每一支 scripts/*.py 都真的存在
    3. 全 repo 的 *.py 都能通過語法編譯
    4. config/ 底下四個 *.example.* 範本都在
    5. 全 repo 掃描殘留的個人資訊（敏感關鍵字、絕對路徑、API key、email）
    6. .gitignore 有擋掉 .env、人物照、影音檔

exit code：
    有任何 [ERR] 就回 1。第 5 項命中一律算 [ERR]——寧可誤擋，不要外流。

想讓某一行豁免掃描（例如文件裡就是要示範一個絕對路徑的長相），
在該行加上註解標記 redact-ok 即可。
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "youtube-video-workflow"
SKILL_MD = SKILL_DIR / "SKILL.md"


def _configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass


_configure_console()

LEVELS = ("OK", "INFO", "WARN", "ERR")
_counts: dict[str, int] = {level: 0 for level in LEVELS}


def display_width(text: str) -> int:
    """中文字在終端機佔兩格，分隔線才不會長短不一。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def section(title: str) -> None:
    print()
    print(f"-- {title} " + "-" * max(4, 58 - display_width(title)))


def report(level: str, message: str, *fixes: str) -> None:
    _counts[level] = _counts.get(level, 0) + 1
    print(f"  [{level}]{' ' * (6 - len(level))}{message}")
    for fix in fixes:
        print(f"          -> {fix}")


def rel(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


# ===========================================================================
# 敏感關鍵字清單（以 SHA-256 單向雜湊儲存）
# ---------------------------------------------------------------------------
# 為什麼是雜湊而不是明文？
#   這是一個「公開」的 repo。如果把要防堵的人名、校名、私人路徑直接寫成
#   字串清單，等於親手把它們發佈出去，而且掃描器還會掃到自己而永遠 fail。
#   改成單向雜湊之後：既能比對命中，公開出去的內容也還原不回原字串。
#
# 要加自己的關鍵字（例如你的本名、學校、頻道舊名）：
#   python scripts/quick_validate.py --add-keyword 王小明
#   把印出來的三行分別貼進 _KEYWORD_HASHES / _KEYWORD_PREFIXES / _KEYWORD_LENGTHS
# ===========================================================================
_KEYWORD_HASHES = frozenset({
    "125bcff041c5565bdacc4bbd5c823ecf18c53e1e9ed5e31cf5903104dcc577f2",
    "211bd184e38bbebdb1aa922d443dfc911a9f409a6a6692f2c31cb7369ba7050b",
    "27a334087ab52fb94a79eca862b1cb014eee1e11d4a2297b31a6ecaa6b616d63",
    "385e174a85f7cd978cd85805ec50bddaf69ffd63af646fb708ed9ebe5aac69c0",
    "426a7ac84b44fdec0e2f5682d263eaeb56d666bdd0b1a2d62a3ce7d84971832e",
    "4b3ad0f48e2d3af977df588c09092ecded9c5f37c857c63d7e37c262cab0f5cb",
    "4e2295dd929e424aa1afde7049924cb231f451c9884d7915ae33690b73b227ec",
    "7ec5d3ea5ca9cc610be8200b71a7c80a888eca59f164f6c0d16332665adf85d2",
    "8c28918f3345c4d97552cdadc64e61dd388ad6307c933fe4d2cff7ca7aab6a89",
    "9eda1b73123a003b4a662faf3e192cd988f34c8455c2463da5823b1a03c3e747",
    "e8e11da18b7512ff92a553fe0426750895d55ea79c9d0349c36f113734d1801f",
    "eb05086e0d621a9d45cba52cb13c97ddaca383e312ab193a58057bdfc94e0707",
    "f0205a7ebce93f55cd432649b43f31875aca181300422a6f5812a54c311f5b9d",
    "f685a5be2467eb8d1ca559c275647d2da23d767b597a298c0245472056b752c7",
    "fb9668f685f86deadc6e1177cd161bf0bc00e15b1043a0d4e4a0bbe5b75c093b",
})

# 首字雜湊的前 3 碼，純粹是效能用的預過濾（12 bits，足夠模糊、又能砍掉 99% 的比對）
_KEYWORD_PREFIXES = frozenset({
    "197", "372", "62a", "62c", "65c", "6a7", "a1f",
    "a4c", "af5", "b2f", "b70", "bf7", "d47",
})

# 關鍵字的字元長度集合（由短到長）
_KEYWORD_LENGTHS = (2, 3, 4, 5, 6, 7, 8, 11)

SKIP_MARK = "redact-ok"


@lru_cache(maxsize=8192)
def _prefix_of(char: str) -> str:
    return hashlib.sha256(char.encode("utf-8")).hexdigest()[:3]


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scan_keywords(line: str) -> list[tuple[int, int]]:
    """回傳命中的 (起始位置, 長度)；不回傳命中的字串本身。"""
    lowered = line.lower()
    total = len(lowered)
    hits: list[tuple[int, int]] = []
    for index, char in enumerate(lowered):
        if _prefix_of(char) not in _KEYWORD_PREFIXES:
            continue
        for length in _KEYWORD_LENGTHS:
            if index + length > total:
                break
            if _digest(lowered[index:index + length]) in _KEYWORD_HASHES:
                hits.append((index, length))
                break
    return hits


# ---------------------------------------------------------------------------
# 絕對路徑 / 金鑰 / email 的樣式
# 註：這些樣式都用字串拼接組出來，避免這支腳本自己踩到自己。
# ---------------------------------------------------------------------------
_USERS = "U" + "sers"
_HOME = "h" + "ome"

# 磁碟機代號開頭的絕對路徑。
# 放行系統／字型資料夾——那些是跨平台 fallback 與 ffmpeg 路徑跳脫的範例，不是個資。
# 單、雙反斜線兩種寫法（C:\Windows 與 docstring 裡的 C:\\Windows）都要放行。
DRIVE_PATH = re.compile(
    r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]{1,2}"
    r"(?![\\/]?(?i:Windows|Program Files(?: \(x86\))?|ProgramData|fonts|temp|tmp)\b)"
    r"[^\s\"'|)\]]{1,80}"
)
POSIX_HOME_PATH = re.compile(r"/(?:" + _USERS + "|" + _HOME + r")/[A-Za-z0-9._\-]{1,40}")
API_KEY_LIKE = re.compile(
    r"(?:sk-[A-Za-z0-9_\-]{20,}|gsk_[A-Za-z0-9_\-]{20,}"
    r"|AIza[A-Za-z0-9_\-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9\-]{10,})"
)
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

PLACEHOLDER_MARKS = ("<", ">", "{", "}", "%", "$", "你的", "YOUR", "your", "example")
EMAIL_ALLOW = ("example.", "your", "noreply", "domain.", "mail.com>")

SKIP_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".idea", ".vscode",
}
WORK_DIRS = {"raw", "working", "output"}

# 這些檔案「本來就該有作者的名字」，不算殘留個資，整檔跳過掃描。
# LICENSE 的版權行是法律上必要的署名；把它掃成錯誤會讓每個正確填了自己名字的人都卡住。
SKIP_FILES = {"LICENSE", "LICENSE.txt", "LICENSE.md", "NOTICE", "AUTHORS", "CONTRIBUTORS"}
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".psd",
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".wav", ".mp3", ".m4a", ".aac", ".flac",
    ".zip", ".gz", ".tar", ".7z", ".rar", ".pdf", ".ttf", ".ttc", ".otf",
    ".pyc", ".pyo", ".so", ".dll", ".exe", ".woff", ".woff2",
}
MAX_SCAN_BYTES = 2_000_000


def iter_text_files(include_workdirs: bool) -> list[Path]:
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        current = Path(dirpath)
        pruned = set(SKIP_DIRS)
        if not include_workdirs and current == REPO_ROOT:
            pruned |= WORK_DIRS
        dirnames[:] = [d for d in dirnames if d not in pruned]
        for filename in filenames:
            path = current / filename
            if filename in SKIP_FILES:
                continue
            if path.suffix.lower() in BINARY_SUFFIXES:
                continue
            try:
                if path.stat().st_size > MAX_SCAN_BYTES:
                    continue
            except OSError:
                continue
            files.append(path)
    return sorted(files)


def mask(text: str, keep: int = 4) -> str:
    if len(text) <= keep:
        return "*" * len(text)
    return text[:keep] + "*" * (len(text) - keep)


def excerpt(line: str, start: int, length: int, masked: bool) -> str:
    body = ("*" * length) if masked else line[start:start + length]
    left = line[max(0, start - 24):start].lstrip()
    right = line[start + length:start + length + 24].rstrip()
    return f"{left}[{body}]{right}"


# ===========================================================================
# 檢查 1：SKILL.md 與 frontmatter
# ===========================================================================
def parse_frontmatter(text: str) -> dict[str, str] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    fields: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return fields
        if line.startswith((" ", "\t")) or ":" not in line:
            continue
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip("\"'")
    return None  # 沒有收尾的 ---，視為沒有合法 frontmatter


def check_skill_md() -> str:
    if not SKILL_MD.is_file():
        report(
            "ERR",
            f"找不到 {rel(SKILL_MD)}",
            "這是整條工作流的總控說明書，agent 靠它決定每一步要做什麼",
        )
        return ""

    text = SKILL_MD.read_text(encoding="utf-8-sig", errors="replace")
    fields = parse_frontmatter(text)
    if fields is None:
        report(
            "ERR",
            f"{rel(SKILL_MD)} 沒有合法的 YAML frontmatter",
            "檔案第一行必須是 ---，並在後面用另一行 --- 收尾",
        )
        return ""

    name = fields.get("name", "").strip()
    description = fields.get("description", "").strip()

    if name:
        report("OK", f"SKILL.md frontmatter name：{name}")
    else:
        report("ERR", f"{rel(SKILL_MD)} 的 frontmatter 缺 name（或為空）")

    if description:
        report("OK", f"SKILL.md frontmatter description：{len(description)} 字")
    else:
        report(
            "ERR",
            f"{rel(SKILL_MD)} 的 frontmatter 缺 description（或為空）",
            "description 決定 agent 什麼時候會自動載入這個技能，不能省略",
        )

    if name and name != SKILL_DIR.name:
        report(
            "WARN",
            f"frontmatter name（{name}）與資料夾名（{SKILL_DIR.name}）不一致",
            "有些 agent 會用資料夾名叫技能，兩邊不一致容易叫不到",
        )
    return text


# ===========================================================================
# 檢查 2：SKILL.md 提到的腳本都存在
# ===========================================================================
SCRIPT_REF = re.compile(r"scripts[/\\]([A-Za-z0-9_.\-]+\.py)")


def check_referenced_scripts(skill_text: str) -> None:
    if not skill_text:
        report("INFO", "SKILL.md 讀不到，跳過腳本引用檢查")
        return

    referenced = sorted(set(SCRIPT_REF.findall(skill_text)))
    if not referenced:
        report("WARN", "SKILL.md 內沒有提到任何 scripts/*.py，請確認指令有寫完整路徑")
        return

    skill_scripts = SKILL_DIR / "scripts"
    repo_scripts = REPO_ROOT / "scripts"
    missing = [
        name for name in referenced
        if not (skill_scripts / name).is_file() and not (repo_scripts / name).is_file()
    ]

    if missing:
        for name in missing:
            report(
                "ERR",
                f"SKILL.md 提到 scripts/{name}，但檔案不存在",
                f"應該放在 {rel(skill_scripts)}/ 或 {rel(repo_scripts)}/",
            )
    else:
        report("OK", f"SKILL.md 提到的 {len(referenced)} 支腳本全部存在")

    if skill_scripts.is_dir():
        on_disk = {p.name for p in skill_scripts.glob("*.py")}
        unmentioned = sorted(on_disk - set(referenced) - {"__init__.py"})
        if unmentioned:
            report(
                "INFO",
                f"技能資料夾裡有 {len(unmentioned)} 支腳本沒被 SKILL.md 提到："
                + "、".join(unmentioned),
                "測試檔或工具腳本沒被提到是正常的；主流程腳本沒被提到就是文件漏寫",
            )


# ===========================================================================
# 檢查 3：所有 .py 都能編譯
# ===========================================================================
def check_python_syntax() -> None:
    failed = 0
    total = 0
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for filename in filenames:
            if not filename.endswith(".py"):
                continue
            path = Path(dirpath) / filename
            total += 1
            try:
                source = path.read_text(encoding="utf-8-sig")
                compile(source, str(path), "exec")
            except SyntaxError as exc:
                failed += 1
                report(
                    "ERR",
                    f"{rel(path)}:{exc.lineno} 語法錯誤：{exc.msg}",
                    "修好之後再跑一次；語法壞掉的腳本使用者一執行就爆",
                )
            except OSError as exc:
                failed += 1
                report("ERR", f"{rel(path)} 讀取失敗：{exc}")
    if not failed:
        report("OK", f"{total} 支 Python 腳本語法全部通過")


# ===========================================================================
# 檢查 4：config 範本
# ===========================================================================
CONFIG_EXAMPLES = (
    ("channel.example.json", "頻道設定範本（AGENT_TAG、頻道名、字卡文字…）"),
    ("vocab.example.json", "詞彙替換表範本（apply_vocab.py）"),
    ("dubious-terms.example.txt", "疑慮術語清單範本（find_dubious_terms.py）"),
    ("replacements.example.tsv", "人工更正表範本（finalize_subtitles.py）"),
)


def check_config_examples() -> None:
    config_dir = REPO_ROOT / "config"
    missing = [(name, purpose) for name, purpose in CONFIG_EXAMPLES
               if not (config_dir / name).is_file()]
    if not missing:
        report("OK", f"config/ 四個範本檔齊全（{len(CONFIG_EXAMPLES)} 個）")
        return
    for name, purpose in missing:
        report(
            "ERR",
            f"缺少 config/{name}（{purpose}）",
            "範本檔要進 repo，實際設定檔（去掉 .example）則交給使用者自己建",
        )


# ===========================================================================
# 檢查 5：個人資訊殘留掃描
# ===========================================================================
def scan_personal_info(include_workdirs: bool) -> None:
    files = iter_text_files(include_workdirs)
    findings: list[tuple[str, str]] = []  # (等級, 顯示文字)

    for path in files:
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        for lineno, line in enumerate(content.splitlines(), start=1):
            if not line.strip() or SKIP_MARK in line:
                continue
            location = f"{rel(path)}:{lineno}"

            for start, length in scan_keywords(line):
                findings.append((
                    "ERR",
                    f"{location} 命中敏感關鍵字　{excerpt(line, start, length, masked=True)}",
                ))

            for match in API_KEY_LIKE.finditer(line):
                findings.append((
                    "ERR",
                    f"{location} 疑似 API key：{mask(match.group(0))}",
                ))

            for pattern in (DRIVE_PATH, POSIX_HOME_PATH):
                for match in pattern.finditer(line):
                    hit = match.group(0)
                    if any(mark in hit for mark in PLACEHOLDER_MARKS):
                        continue
                    findings.append((
                        "ERR",
                        f"{location} 個人絕對路徑：{hit}",
                    ))

            for match in EMAIL.finditer(line):
                address = match.group(0)
                if any(allow in address.lower() for allow in EMAIL_ALLOW):
                    continue
                findings.append((
                    "WARN",
                    f"{location} 疑似真實 email：{mask(address, keep=2)}",
                ))

    scope = "含 raw/ working/ output/" if include_workdirs else "已略過 raw/ working/ output/"
    if not findings:
        report("OK", f"掃描 {len(files)} 個文字檔，沒有殘留個人資訊（{scope}）")
        return

    errors = [text for level, text in findings if level == "ERR"]
    warnings = [text for level, text in findings if level == "WARN"]

    for text in errors[:60]:
        report("ERR", text)
    if len(errors) > 60:
        report("ERR", f"（還有 {len(errors) - 60} 筆未列出）")
    if errors:
        print("          -> 這些必須清乾淨才能公開；改用中性佔位符，例如 <YOUR_CHANNEL>、<video-id>")
        print("          -> 文件裡刻意要示範的路徑，可在該行加註解標記 redact-ok 豁免")

    for text in warnings[:20]:
        report("WARN", text)
    if len(warnings) > 20:
        report("WARN", f"（還有 {len(warnings) - 20} 筆未列出）")


# ===========================================================================
# 檢查 6：.gitignore
# ===========================================================================
GITIGNORE_RULES = (
    (".env", (".env",), "API key 檔案，外流等於 key 外流"),
    ("人物基準照", ("persona",), "肖像權；人物照一律不進 repo"),
    ("影片檔", ("mp4",), "影片母帶會讓 repo 體積爆掉，也可能含個人內容"),
    ("其他影音", ("mov", "mkv", "wav", "mp3", "m4a"), "剪輯中間產物"),
)


def check_gitignore() -> None:
    path = REPO_ROOT / ".gitignore"
    if not path.is_file():
        report(
            "ERR",
            "找不到 .gitignore",
            "沒有它，人物照、API key、影片母帶都會被 git 追蹤",
        )
        return

    lines = [
        line.strip() for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        if line.strip() and not line.strip().startswith("#") and not line.strip().startswith("!")
    ]
    body = "\n".join(lines).lower()

    ok = True
    for label, tokens, why in GITIGNORE_RULES:
        if any(token.lower() in body for token in tokens):
            continue
        ok = False
        level = "WARN" if label == "其他影音" else "ERR"
        report(
            level,
            f".gitignore 沒有擋 {label}（{why}）",
            "建議規則：.env / assets/persona/*.png / *.mp4 *.mov *.wav *.mp3",
        )
    if ok:
        report("OK", ".gitignore 有擋 .env、人物照與影音檔")

    if "output/**" not in body and "output/" not in body:
        report(
            "WARN",
            ".gitignore 沒有擋 output/ -> 你的成品（逐字稿、封面）可能被一起公開",
            "建議寫 output/** 搭配 !output/.gitkeep",
        )


# ===========================================================================
def add_keyword(word: str) -> int:
    word = word.strip().lower()
    if not word:
        print("[ERR] 關鍵字不能是空的")
        return 1
    print("把下面三行分別補進 quick_validate.py 的對應常數（長度已存在就不用重複加）：")
    print()
    print(f"  _KEYWORD_HASHES   加入： \"{_digest(word)}\",")
    print(f"  _KEYWORD_PREFIXES 加入： \"{_prefix_of(word[0])}\",")
    print(f"  _KEYWORD_LENGTHS  需含： {len(word)}")
    print()
    print("（存的是單向雜湊，關鍵字本身不會留在 repo 裡）")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="repo 自我健檢：結構完整性 + 公開前的個人資訊掃描",
    )
    parser.add_argument(
        "--all", action="store_true",
        help="連 raw/ working/ output/ 一起掃（預設略過，那些是你的素材與成品）",
    )
    parser.add_argument(
        "--add-keyword", metavar="詞",
        help="產生自訂敏感關鍵字的雜湊值，方便加進清單",
    )
    args = parser.parse_args()

    if args.add_keyword:
        return add_keyword(args.add_keyword)

    print("=" * 62)
    print("  repo 自我健檢（quick_validate）")
    print(f"  repo 根目錄：{REPO_ROOT}")
    print("=" * 62)

    section("1. 技能說明書 SKILL.md")
    skill_text = check_skill_md()

    section("2. SKILL.md 引用的腳本")
    check_referenced_scripts(skill_text)

    section("3. Python 語法")
    check_python_syntax()

    section("4. config 範本檔")
    check_config_examples()

    section("5. 個人資訊殘留掃描（公開前的最後一道防線）")
    scan_personal_info(args.all)

    section("6. .gitignore")
    check_gitignore()

    print()
    print("=" * 62)
    print(
        f"  結果：通過 {_counts['OK']} 項"
        f"／提示 {_counts['INFO']} 項"
        f"／警告 {_counts['WARN']} 項"
        f"／錯誤 {_counts['ERR']} 項"
    )
    if _counts["ERR"]:
        print("  [ERR] 還不能公開，請先處理上面的錯誤")
        print("=" * 62)
        return 1
    if _counts["WARN"]:
        print("  [WARN] 沒有阻斷級錯誤，但上面的警告請自己確認一次再公開")
    else:
        print("  全部通過，可以公開了")
    print("=" * 62)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
