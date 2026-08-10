#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
finalize_subtitles.py - 通用字幕精修套用腳本。

把「人工確認過的更正」套回字幕，只動文字行；段數、段號、時間碼一律不變
（所以跑完仍可通過 validate_srt.py 的硬關卡）。

===========================================================================
⚠️ 兩種 --replace 規則行為不同，這是本腳本最容易踩的坑
===========================================================================

  A. 全域規則  --replace "舊字->新字"
     - 編成 re.compile(re.escape(舊字), re.IGNORECASE)
     - **忽略大小寫**、**沒有詞界限制**（不會只比對整個單字）
     - 會掃過整份字幕的每一段
     - 陷阱範例：--replace "Gem->Gems" 會把 `Gemini` 改成 `Gemsini`

  B. 段號規則  --replace "390:AGE->Agent"
     - 只作用在第 390 段，其餘段落完全不動
     - **大小寫敏感**的 str.replace（`age` 不會被動到）
     - **先於全域規則執行**
     - 只要那個字有可能誤傷別處，一律改用這種寫法

===========================================================================
內建替換表（設定檔外移）
===========================================================================
在全域規則跑完之後，還會套用一份「內建替換表」，來源依序：
  1. --replacements-file <path>
  2. 環境變數 YTWF_REPLACEMENTS
     值可以是「檔案路徑」或「逗號分隔的 舊字->新字 規則」；
     先當成路徑檢查，該檔案不存在時才改當規則字串解析
  3. <專案根>/config/replacements.tsv
     依序找：目前工作目錄的 config/、本腳本往上各層目錄的 config/
  4. 以上都沒有 → **空表**：印一行 [INFO] 提示，照常完成，絕不報錯

TSV 格式：每行 `舊字<TAB>新字`；`#` 開頭的整行視為註解；空白行略過。
內建表是**大小寫敏感的字面替換**（與上面 A 的全域規則不同），
所以大小寫變體要各寫一行。

===========================================================================
跨段偵測
===========================================================================
  Whisper 斷句後，一個詞可能被切在相鄰兩段的邊界（例如 段A 結尾「痊」+ 段B 開頭「癒」）。
  全域規則與內建替換表會在「虛擬接合」後的長字串上偵測，
  命中跨段詞時把結果按原長度比例就近分配回兩段，
  保持段數不變、時間碼不變、段號不變（validate_srt.py 仍通過）。
  針對特定段落的規則（如 "390:AGE->Agent"）本就只作用於單段，維持原本逐段套用。
"""
import argparse
import os
import re
from pathlib import Path

# 內建替換表的設定檔名（放在 <專案根>/config/ 底下）
CONFIG_FILENAME = "replacements.tsv"
# 環境變數名稱
ENV_VAR = "YTWF_REPLACEMENTS"


# ---------------------------------------------------------------------------
# 內建替換表：設定檔尋找與解析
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


def parse_replacements_tsv(text: str) -> list[tuple[str, str]]:
    """解析 TSV：每行 `舊字<TAB>新字`，`#` 註解、空行略過。"""
    pairs: list[tuple[str, str]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        raw = line.rstrip("\n\r")
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if "\t" not in raw:
            print(f"[WARN] 第 {lineno} 行缺少 TAB 分隔，已略過：{raw.strip()}")
            continue
        old, new = raw.split("\t", 1)
        old = old.strip()
        new = new.split("\t")[0].strip()  # 容忍尾端多餘欄位
        if not old:
            print(f"[WARN] 第 {lineno} 行的「舊字」為空，已略過。")
            continue
        pairs.append((old, new))
    return pairs


def load_replacements_file(path: Path) -> list[tuple[str, str]]:
    """讀取 TSV 替換表；讀不到就回空表（不丟例外）。"""
    try:
        return parse_replacements_tsv(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        print(f"[WARN] 替換表讀取失敗，改用空表：{path}（{exc}）")
        return []


def parse_inline_rules(spec: str) -> list[tuple[str, str]]:
    """把 "舊->新,舊2->新2" 這種字串解析成替換對（給環境變數用）。"""
    pairs: list[tuple[str, str]] = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "->" not in chunk:
            print(f"[WARN] 忽略無效替換規則格式（應為 '舊字->新字'）：{chunk}")
            continue
        old, new = chunk.split("->", 1)
        old = old.strip()
        if old:
            pairs.append((old, new.strip()))
    return pairs


def resolve_builtin_replacements(cli_file: Path | None) -> list[tuple[str, str]]:
    """依文件說明的優先序決定內建替換表。找不到任何來源時回空表。"""
    # 1. --replacements-file
    if cli_file:
        if cli_file.exists():
            return load_replacements_file(cli_file)
        print(f"[WARN] --replacements-file 指定的檔案不存在：{cli_file}")
        return []

    # 2. 環境變數（路徑優先，其次當 inline 規則字串）
    env_val = (os.environ.get(ENV_VAR) or "").strip()
    if env_val:
        env_path = Path(env_val).expanduser()
        if env_path.exists():
            print(f"[INFO] 使用環境變數 {ENV_VAR} 指定的替換表：{env_path}")
            return load_replacements_file(env_path)
        return parse_inline_rules(env_val)

    # 3. <專案根>/config/replacements.tsv
    for path in candidate_config_paths(CONFIG_FILENAME):
        if path.exists():
            print(f"[INFO] 使用設定檔替換表：{path}")
            return load_replacements_file(path)

    # 4. 空表
    print(
        f"[INFO] 找不到內建替換表（--replacements-file / {ENV_VAR} / config/{CONFIG_FILENAME}），"
        "本次只套用 --replace 指定的規則。"
    )
    return []


# ---------------------------------------------------------------------------
# 跨段替換引擎（與 apply_vocab.py 同款，額外支援 regex op）
# ---------------------------------------------------------------------------

def _group(span):
    """連續 owner 序列壓成 [(owner, 字數), ...]。"""
    groups = []
    for o in span:
        if groups and groups[-1][0] == o:
            groups[-1][1] += 1
        else:
            groups.append([o, 1])
    return [(o, c) for o, c in groups]


def _distribute(new_text, groups):
    """把 new_text 依 groups 原字數比例切回各段，回傳 [(owner, 子字串), ...]。"""
    g = len(groups)
    n = len(new_text)
    if g == 1:
        return [(groups[0][0], new_text)]
    if n == 0:
        return [(o, "") for o, _ in groups]

    total = sum(c for _, c in groups)
    quotas = [n * c / total for _, c in groups]
    counts = [int(q) for q in quotas]
    remainder = n - sum(counts)
    order = sorted(range(g), key=lambda i: quotas[i] - counts[i], reverse=True)
    for k in range(remainder):
        counts[order[k]] += 1
    if n >= g:
        for i in range(g):
            if counts[i] == 0:
                j = max(range(g), key=lambda k: counts[k])
                counts[j] -= 1
                counts[i] += 1

    res = []
    p = 0
    for (o, _), c in zip(groups, counts):
        res.append((o, new_text[p:p + c]))
        p += c
    return res


def _apply_literal(joined, owner, old, new):
    out_chars, out_owner = [], []
    pos = 0
    idx = joined.find(old, pos)
    while idx != -1:
        out_chars.append(joined[pos:idx])
        out_owner.extend(owner[pos:idx])
        span = owner[idx:idx + len(old)]
        for o, sub in _distribute(new, _group(span)):
            out_chars.append(sub)
            out_owner.extend([o] * len(sub))
        pos = idx + len(old)
        idx = joined.find(old, pos)
    out_chars.append(joined[pos:])
    out_owner.extend(owner[pos:])
    return "".join(out_chars), out_owner


def _apply_regex(joined, owner, pattern, new):
    out_chars, out_owner = [], []
    pos = 0
    for m in pattern.finditer(joined):
        s, e = m.start(), m.end()
        if e == s:  # 跳過零寬度匹配，避免無限/空替換
            continue
        out_chars.append(joined[pos:s])
        out_owner.extend(owner[pos:s])
        span = owner[s:e]
        for o, sub in _distribute(new, _group(span)):
            out_chars.append(sub)
            out_owner.extend([o] * len(sub))
        pos = e
    out_chars.append(joined[pos:])
    out_owner.extend(owner[pos:])
    return "".join(out_chars), out_owner


def apply_cross_segment(bodies, ops):
    """對 bodies 依序套用 ops，回傳長度與順序相同的新 bodies。

    ops：[("literal", old, new) | ("regex", compiled_pattern, new), ...]
    """
    joined = "".join(bodies)
    owner = []
    for i, b in enumerate(bodies):
        owner.extend([i] * len(b))

    for kind, pat, new in ops:
        if kind == "literal":
            if not pat:
                continue
            joined, owner = _apply_literal(joined, owner, pat, new)
        else:
            joined, owner = _apply_regex(joined, owner, pat, new)

    new_bodies = [[] for _ in bodies]
    for ch, o in zip(joined, owner):
        new_bodies[o].append(ch)
    result = ["".join(parts) for parts in new_bodies]
    for i, b in enumerate(bodies):
        if result[i] == "" and b != "":
            result[i] = b
    return result


def apply_per_segment_rules(text: str, custom_replaces: list, seg_num: str) -> str:
    """套用針對特定段號的規則（如 "390:AGE->Agent"），只作用於單段。

    注意：這裡是**大小寫敏感**的 str.replace，與全域規則的 IGNORECASE 不同。
    """
    for old, new in custom_replaces:
        if ":" in old:
            target_seg, actual_old = old.split(":", 1)
            if target_seg.strip() == seg_num:
                text = text.replace(actual_old, new)
    return text


def build_global_ops(custom_replaces: list, builtin_replaces: list | None = None) -> list:
    """把全域規則整理成跨段引擎用的 ops，順序：自訂優先、內建表在後。

    - custom_replaces 中不含 ":" 的規則 → regex op（re.escape + IGNORECASE、無詞界）
    - builtin_replaces（設定檔來的）      → literal op（大小寫敏感的字面比對）
    - builtin_replaces 傳 None 代表「空表」，**不會自動去讀設定檔**；
      讀設定檔是 CLI（main()）的責任，函式庫呼叫端請自行傳入，行為才可預期。
    """
    ops = []
    for old, new in custom_replaces:
        if ":" in old:
            continue  # 段號規則不在此處理
        ops.append(("regex", re.compile(re.escape(old), re.IGNORECASE), new))
    for old, new in (builtin_replaces or []):
        ops.append(("literal", old, new))
    return ops


def apply_replacements(text: str, custom_replaces: list, seg_num: str,
                       builtin_replaces: list | None = None) -> str:
    """單段套用（保留給其他呼叫端 / 相容用途）：段號規則 + 全域規則。

    注意：跨段偵測請走 process_srt → apply_cross_segment；此函式僅作用於單段。
    """
    text = apply_per_segment_rules(text, custom_replaces, seg_num)
    for kind, pat, new in build_global_ops(custom_replaces, builtin_replaces):
        if kind == "literal":
            text = text.replace(pat, new)
        else:
            text = pat.sub(new, text)
    return text


def process_srt(src_path: Path, dst_path: Path, custom_replaces: list,
                builtin_replaces: list | None = None) -> None:
    """套用替換並輸出精修後 SRT。

    builtin_replaces 傳 None 代表空表（不自動讀設定檔），見 build_global_ops 說明。
    """
    if not src_path.exists():
        print(f"[ERR] 找不到輸入字幕檔：{src_path}")
        return

    content = src_path.read_text(encoding="utf-8")
    segs = re.split(r'(\r?\n\r?\n)', content)

    text_positions = []
    headers = []
    seg_nums = []
    bodies = []
    for si, seg in enumerate(segs):
        if not seg.strip() or seg.isspace() or "-->" not in seg:
            continue
        lines = seg.splitlines(keepends=False)
        if len(lines) < 3:
            continue
        text_positions.append(si)
        headers.append("\n".join(lines[:2]))
        seg_nums.append(lines[0].strip())
        bodies.append("\n".join(lines[2:]))

    # 1. 段號專屬規則先逐段套用（單段，無跨段問題）
    bodies_step1 = [
        apply_per_segment_rules(b, custom_replaces, seg_nums[k])
        for k, b in enumerate(bodies)
    ]
    # 2. 全域規則 + 內建替換表走跨段引擎
    new_bodies = apply_cross_segment(
        bodies_step1, build_global_ops(custom_replaces, builtin_replaces)
    )

    n_replaced = sum(1 for a, b in zip(bodies, new_bodies) if a != b)

    out = list(segs)
    for k, si in enumerate(text_positions):
        out[si] = headers[k] + "\n" + new_bodies[k]

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    dst_path.write_text("".join(out), encoding="utf-8")
    print(f"[OK] 已輸出精修字幕：{dst_path}")
    print(f"     共 {n_replaced} 段字幕被修改。")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="字幕套用修正與精修",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "【兩種 --replace 規則行為不同，這是最容易踩的坑】\n"
            "  全域規則 '舊->新'：忽略大小寫、無詞界限制、掃過全部段落。\n"
            "                     例：'Gem->Gems' 會把 Gemini 改成 Gemsini。\n"
            "  段號規則 '390:舊->新'：只動第 390 段、大小寫敏感、先於全域規則執行。\n"
            "                     只要那個字可能誤傷別處，一律改用這種寫法。\n"
            "\n"
            "【內建替換表優先序】\n"
            f"  --replacements-file > 環境變數 {ENV_VAR} > <專案根>/config/{CONFIG_FILENAME} > 空表\n"
            "  TSV 每行 `舊字<TAB>新字`，`#` 註解、空行略過；大小寫敏感的字面替換。\n"
            "  全部找不到時只印 [INFO] 提示，不會報錯。"
        ),
    )
    ap.add_argument("src", type=Path, help="輸入的 SRT 字幕路徑 (如 .vocab.srt)")
    ap.add_argument("--out", type=Path, required=True, help="輸出的精修後 SRT 路徑")
    ap.add_argument(
        "--replace",
        action="append",
        default=[],
        help=(
            "替換規則，格式為 '舊字->新字'（可多次指定）。"
            "【全域規則】忽略大小寫、無詞界限制，'Gem->Gems' 會把 Gemini 變成 Gemsini。"
            "【段號規則】寫成 '390:AGE->Agent' 則只動第 390 段，且大小寫敏感、先於全域規則執行；"
            "會誤傷的字請一律用段號規則。"
        ),
    )
    ap.add_argument(
        "--replacements-file",
        type=Path,
        default=None,
        help=(
            "內建替換表路徑（TSV：每行 `舊字<TAB>新字`，`#` 註解、空行略過）。"
            f"不給則依序找環境變數 {ENV_VAR}、<專案根>/config/{CONFIG_FILENAME}，"
            "都沒有就用空表（不報錯）。此表是大小寫敏感的字面替換，套用順序在全域規則之後。"
        ),
    )
    args = ap.parse_args()

    custom_replaces = []
    for r in args.replace:
        if "->" in r:
            old, new = r.split("->", 1)
            custom_replaces.append((old.strip(), new.strip()))
        else:
            print(f"[WARN] 忽略無效替換規則格式（應為 '舊字->新字'）：{r}")

    builtin_replaces = resolve_builtin_replacements(args.replacements_file)

    process_srt(args.src, args.out, custom_replaces, builtin_replaces)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
