#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
find_dubious_terms.py - 掃描 SRT 字幕中可能存在的專有名詞及音譯疑慮段落。

用途：Whisper 對「專有名詞、產品名、人名、英文術語」的辨識最不可靠。
本腳本把含有這些詞的段落全部撈出來，產生一份 Markdown 對照表，
讓人（不是 AI）逐段確認怎麼改 —— 這是整條字幕鏈的 STOP 關卡素材。

---------------------------------------------------------------------------
術語表來源（依序判斷，**先命中的來源會完全取代其餘來源，不是累加**）
---------------------------------------------------------------------------
  1. --terms "a,b,c"        逗號分隔的詞表
  2. --terms-file <path>    詞表檔（一行一詞）
  3. 環境變數 YTWF_DUBIOUS_TERMS
     值可以是「檔案路徑」或「逗號分隔詞表」；
     先當成路徑檢查，該檔案不存在時才改當逗號分隔詞表解析
  4. <專案根>/config/dubious-terms.txt
     依序找：目前工作目錄的 config/、本腳本往上各層目錄的 config/
  5. 以上都沒有 → **空表**：印一行 [INFO] 提示，照常輸出一份 0 筆的報表，
     絕不報錯、絕不中斷流程

詞表檔格式：
  一行一個詞；`#` 開頭的整行視為註解；空白行略過；前後空白自動去除。

比對方式：忽略大小寫的字面比對（無詞界限制），
  例如詞表放 `gem` 會連 `Gemini` 一起撈出來——這是刻意的，寧可多撈不可漏撈。

用法：
  python find_dubious_terms.py <in.srt> --out <report.md>
  python find_dubious_terms.py <in.srt> --out <report.md> --terms "claude,codex,mcp"
  python find_dubious_terms.py <in.srt> --out <report.md> --terms-file my-terms.txt
"""
import argparse
import os
import re
from pathlib import Path

# 設定檔名（放在 <專案根>/config/ 底下）
CONFIG_FILENAME = "dubious-terms.txt"
# 環境變數名稱
ENV_VAR = "YTWF_DUBIOUS_TERMS"


# ---------------------------------------------------------------------------
# 設定檔尋找與解析
# ---------------------------------------------------------------------------

def candidate_config_paths(filename: str) -> list[Path]:
    """回傳可能放設定檔的位置，依優先序排列（不保證存在）。

    同時支援多種安裝方式：
      - 專案內 skill（Claude Code）：<專案根>/skills/<skill>/scripts/
      - 專案內 skill（Codex）：<專案根>/.agents/skills/<skill>/scripts/  ← 比上面多一層
      - 全域 skill（~/.claude/skills/ 或 ~/.agents/skills/）：此時腳本不在專案內，
        改以「目前工作目錄」當專案根，所以 cwd 放在最前面。

    往上找的層數刻意留到 5 層，才能同時涵蓋 skills/ 與 .agents/skills/ 兩種深度；
    但仍設上限，避免誤抓到專案外層（例如雲端同步資料夾根目錄）的同名 config/。
    """
    cands: list[Path] = [Path.cwd() / "config" / filename]
    here = Path(__file__).resolve().parent
    # scripts → <skill> → skills → [.agents] → <專案根>
    for parent in [here, *here.parents][:5]:
        cands.append(parent / "config" / filename)

    seen: set[str] = set()
    uniq: list[Path] = []
    for p in cands:
        key = str(p).lower()
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def parse_terms_text(text: str) -> list[str]:
    """解析詞表檔內容：一行一詞、`#` 註解、空行略過。"""
    terms: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        terms.append(line)
    return terms


def load_terms_file(path: Path) -> list[str]:
    """讀取詞表檔；讀不到就回空表（不丟例外）。"""
    try:
        return parse_terms_text(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        print(f"[WARN] 詞表檔讀取失敗，改用空表：{path}（{exc}）")
        return []


def resolve_terms(cli_terms: str | None, cli_terms_file: Path | None) -> list[str]:
    """依文件說明的優先序決定最終詞表。找不到任何來源時回空表。"""
    # 1. --terms（完全取代其他來源）
    if cli_terms:
        return [t.strip() for t in cli_terms.split(",") if t.strip()]

    # 2. --terms-file
    if cli_terms_file:
        if cli_terms_file.exists():
            return load_terms_file(cli_terms_file)
        print(f"[WARN] --terms-file 指定的檔案不存在：{cli_terms_file}")
        return []

    # 3. 環境變數（路徑優先，其次當逗號分隔詞表）
    env_val = (os.environ.get(ENV_VAR) or "").strip()
    if env_val:
        env_path = Path(env_val).expanduser()
        if env_path.exists():
            print(f"[INFO] 使用環境變數 {ENV_VAR} 指定的詞表檔：{env_path}")
            return load_terms_file(env_path)
        return [t.strip() for t in env_val.split(",") if t.strip()]

    # 4. <專案根>/config/dubious-terms.txt
    for path in candidate_config_paths(CONFIG_FILENAME):
        if path.exists():
            print(f"[INFO] 使用設定檔詞表：{path}")
            return load_terms_file(path)

    # 5. 空表
    print(
        f"[INFO] 找不到術語表（--terms / --terms-file / {ENV_VAR} / config/{CONFIG_FILENAME}），"
        "本次不比對任何術語。"
    )
    print(f"[INFO] 需要的話請複製 config/{CONFIG_FILENAME.replace('.txt', '.example.txt')} "
          f"成 config/{CONFIG_FILENAME} 再填入你頻道的專有名詞。")
    return []


# ---------------------------------------------------------------------------
# 掃描主體
# ---------------------------------------------------------------------------

def scan_srt(srt_path: Path, out_path: Path, terms: list[str]) -> None:
    if not srt_path.exists():
        print(f"[ERR] 找不到輸入字幕檔：{srt_path}")
        return

    content = srt_path.read_text(encoding="utf-8-sig")
    blocks = re.split(r'\n\s*\n', content)

    found_blocks = []
    # 詞表為空時不建正則（空的 alternation 會變成零寬度匹配，把每一段都誤判成命中）
    if terms:
        # 建立正則表達式，忽略大小寫且符合任何一個關鍵字
        pattern_str = r'(' + '|'.join(re.escape(t) for t in terms) + r')'
        pattern = re.compile(pattern_str, re.IGNORECASE)

        for block in blocks:
            block = block.strip()
            if not block:
                continue
            lines = block.splitlines()
            if len(lines) >= 3:
                num = lines[0].strip()
                time_str = lines[1].strip()
                text = " ".join(lines[2:]).strip()

                matches = pattern.findall(text)
                if matches:
                    # 取得不重複的匹配項並保留原字大小寫
                    found_blocks.append({
                        "num": num,
                        "time": time_str,
                        "text": text,
                        "matches": list(set(matches))
                    })

    md_lines = []
    md_lines.append("# 術語與疑慮片段提取結果\n")
    md_lines.append(f"共找到 {len(found_blocks)} 個含有關鍵術語的段落。\n")
    if not terms:
        md_lines.append(
            "> 本次未載入任何術語表，因此沒有比對任何詞。"
            f"請建立 `config/{CONFIG_FILENAME}` 或改用 `--terms` / `--terms-file`。\n"
        )

    for b in found_blocks:
        highlighted_text = b["text"]
        # 長詞先替換避免被子字串重複影響
        sorted_matches = sorted(b["matches"], key=len, reverse=True)
        for match in sorted_matches:
            reg = re.compile(re.escape(match), re.IGNORECASE)
            highlighted_text = reg.sub(lambda m: f"**{m.group(0)}**", highlighted_text)

        md_lines.append(f"### 段落 {b['num']} ({b['time']})")
        md_lines.append(f"- **偵測術語**: {', '.join(b['matches'])}")
        md_lines.append(f"- **內容**: {highlighted_text}\n")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"[OK] 已輸出疑慮對照表：{out_path}")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="尋找 SRT 中的疑慮術語段落",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "術語表優先序（先命中者完全取代其餘來源，不是累加）：\n"
            "  --terms > --terms-file > 環境變數 YTWF_DUBIOUS_TERMS > "
            f"<專案根>/config/{CONFIG_FILENAME} > 空表\n"
            "全部找不到時只印 [INFO] 提示並輸出 0 筆報表，不會報錯。"
        ),
    )
    ap.add_argument("src", type=Path, help="輸入的 SRT 字幕路徑")
    ap.add_argument("--out", type=Path, required=True, help="輸出的 Markdown 檔案路徑")
    ap.add_argument(
        "--terms",
        default=None,
        help=(
            "自訂關鍵字，多個以逗號分隔。"
            "【注意】這是「完全取代」而非「附加」：一旦給了此參數，"
            f"--terms-file、{ENV_VAR} 與 config/{CONFIG_FILENAME} 全部作廢。"
        ),
    )
    ap.add_argument(
        "--terms-file",
        type=Path,
        default=None,
        help=(
            "術語表檔案路徑（一行一詞，`#` 開頭為註解，空行略過）。"
            "同樣是「完全取代」設定檔與環境變數，且優先序低於 --terms。"
        ),
    )
    args = ap.parse_args()

    terms = resolve_terms(args.terms, args.terms_file)

    scan_srt(args.src, args.out, terms)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
