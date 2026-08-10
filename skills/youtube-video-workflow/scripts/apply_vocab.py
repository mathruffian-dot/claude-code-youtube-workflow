#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""對 SRT 做機械式詞彙替換（只動文字行，時間碼與段號原封不動）。

跨段偵測（重點）：
  Whisper 斷句後，一個詞可能被切在相鄰兩段的邊界，例如
    段 12 結尾「…我們打開 Cloud」+ 段 13 開頭「Code 來示範」
  若逐段 text.replace，「Cloud Code」永遠湊不齊、替換失效。
  本腳本先把所有段落的文字「虛擬接合」成一條長字串（記錄每個字屬於哪一段），
  在長字串上做替換，命中跨段詞時把替換結果**按原長度比例就近分配**回原本的段落，
  確保：段數不變、時間碼不變、段號不變（validate_srt.py 仍通過）。

替換清單**外移到設定檔**，本腳本不內建任何詞條。設定檔尋找順序：
  1. `--vocab <path>` 參數
  2. 環境變數 `YTWF_VOCAB`
  3. 由「目前工作目錄」往上找 `config/vocab.json`
  4. 由「本腳本所在位置」往上找 `config/vocab.json`
  5. 以上都沒有 → 用空表（等於不替換），印一行提示後正常結束（exit code 0）

設定檔格式為 **array of pairs**（不是 object）：

    [
      ["Cloud Code", "Claude Code"],
      ["Cloud", "Claude"]
    ]

**順序即優先序**：由上往下依序套用，所以長詞必須排在短詞前面。
若把 ["Cloud","Claude"] 排到 ["Cloud Code","Claude Code"] 之前，
後者就永遠不會命中（前者已先把 Cloud 換掉）。詳見 `config/README.md`。

用法：
  python apply_vocab.py <in.srt> --out <out.srt> [--vocab <vocab.json>]
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

# 設定檔預設相對路徑（相對於 repo 根）與環境變數名稱
CONFIG_RELPATH = Path("config") / "vocab.json"
ENV_VAR = "YTWF_VOCAB"


class VocabConfigError(Exception):
    """詞彙表設定檔存在但內容不合法。"""


# ---------------------------------------------------------------------------
# 設定檔載入
# ---------------------------------------------------------------------------


def _candidate_paths():
    """依優先序產生可能的 config/vocab.json 位置（不判斷是否存在）。

    先看目前工作目錄往上（＝使用者的專案），再看腳本位置往上（＝skill 自帶的
    repo）。兩者通常是同一個資料夾；當 skill 被複製到全域 skills 目錄、
    而工作目錄是另一個專案時，專案端的設定會優先勝出。
    """
    bases = []
    try:
        bases.append(Path.cwd().resolve())
    except OSError:
        pass
    bases.append(Path(__file__).resolve().parent)

    seen = set()
    for base in bases:
        for parent in [base, *base.parents]:
            candidate = parent / CONFIG_RELPATH
            key = str(candidate).lower()
            if key in seen:
                continue
            seen.add(key)
            yield candidate


def find_vocab_file(explicit=None):
    """回傳 (設定檔路徑 或 None, 來源說明字串)。找不到不算錯誤。"""
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return path, "--vocab 參數"
        return None, f"--vocab 參數指定的 {path} 不存在"

    env_value = os.environ.get(ENV_VAR, "").strip()
    if env_value:
        path = Path(env_value)
        if path.is_file():
            return path, f"環境變數 {ENV_VAR}"
        return None, f"環境變數 {ENV_VAR} 指向的 {path} 不存在"

    for candidate in _candidate_paths():
        if candidate.is_file():
            return candidate, "自動搜尋"
    return None, "未找到 config/vocab.json"


def parse_vocab(raw, origin="vocab.json"):
    """把 JSON 物件轉成 [(old, new), ...]，格式不合法時丟 VocabConfigError。"""
    if isinstance(raw, dict):
        raise VocabConfigError(
            f"{origin}：格式必須是 array of pairs（如 [[\"舊字\",\"新字\"], ...]），"
            "不可使用 JSON object。因為「順序即優先序」，長詞必須排在短詞前面，"
            "object 的鍵順序在多數工具中不保證保留。"
        )
    if not isinstance(raw, list):
        raise VocabConfigError(
            f"{origin}：最外層必須是陣列，實際讀到 {type(raw).__name__}。"
        )

    pairs = []
    for i, item in enumerate(raw):
        where = f"{origin} 第 {i + 1} 筆"
        if not isinstance(item, (list, tuple)):
            raise VocabConfigError(
                f"{where}：每一筆必須是 [\"舊字\", \"新字\"] 兩元素陣列，"
                f"實際讀到 {type(item).__name__}。"
            )
        if len(item) != 2:
            raise VocabConfigError(
                f"{where}：每一筆必須剛好兩個元素（舊字、新字），實際有 {len(item)} 個。"
            )
        old, new = item
        if not isinstance(old, str) or not isinstance(new, str):
            raise VocabConfigError(f"{where}：舊字與新字都必須是字串。")
        if not old:
            raise VocabConfigError(f"{where}：舊字不可為空字串。")
        pairs.append((old, new))
    return pairs


def load_vocab(path):
    """讀取並解析設定檔；JSON 壞掉或格式錯誤時丟 VocabConfigError。"""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise VocabConfigError(f"無法讀取詞彙表 {path}：{exc}") from exc
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise VocabConfigError(
            f"詞彙表 {path} 不是合法的 JSON：{exc.msg}"
            f"（第 {exc.lineno} 行第 {exc.colno} 欄）。"
            "常見原因：多了結尾逗號、用了單引號、或在 JSON 裡寫註解（JSON 不支援註解）。"
        ) from exc
    return parse_vocab(raw, origin=str(path))


def load_pairs(explicit=None, verbose=True):
    """依尋找順序取得替換清單；找不到設定檔就回傳空表（不算錯誤）。"""
    path, source = find_vocab_file(explicit)
    if path is None:
        if verbose:
            print("[INFO] 未載入詞彙表，略過機械替換")
            print(f"       （{source}；可用 --vocab 指定，或建立 config/vocab.json）")
        return []
    pairs = load_vocab(path)
    if verbose:
        print(f"[INFO] 詞彙表 {path}（{source}）：{len(pairs)} 條規則")
    return pairs


# ---------------------------------------------------------------------------
# 跨段替換引擎
# ---------------------------------------------------------------------------
# 設計：把所有段落的文字接成一條長字串 joined，另存一個等長的 owner 陣列，
# owner[i] 代表 joined[i] 這個字原本屬於第幾段（text-block 的序號，0-based）。
# 在 joined 上做替換；命中時用 _distribute 把替換字串按「各段原本貢獻的字數比例」
# 就近分配回去，藉此保持段數與順序。最後再依 owner 把字拆回各段。


def _group(span):
    """把連續的 owner 序列壓成 [(owner, 字數), ...]（owner 為非遞減，必為連續區段）。"""
    groups = []
    for o in span:
        if groups and groups[-1][0] == o:
            groups[-1][1] += 1
        else:
            groups.append([o, 1])
    return [(o, c) for o, c in groups]


def _distribute(new_text, groups):
    """把 new_text 依 groups 的原字數比例切回各段，回傳 [(owner, 子字串), ...]。

    - 單一來源段（最常見、未跨段）：整段 new_text 都歸該段，行為等同舊版。
    - 跨段：按比例 + 最大餘數法分配；只要 new_text 夠長，保證每個原貢獻段至少分到 1 字，
      避免把某一段清空（validate_srt 不允許空段）。
    """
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
    # 餘數依小數部分由大到小補給
    order = sorted(range(g), key=lambda i: quotas[i] - counts[i], reverse=True)
    for k in range(remainder):
        counts[order[k]] += 1
    # 字數足夠時，保證每段至少 1 字（向最多字的段借）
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


def _apply_pairs(joined, owner, pairs):
    """在 (joined, owner) 上依序套用字面替換對；回傳新的 (joined, owner)。"""
    for old, new in pairs:
        if not old:
            continue
        out_chars = []
        out_owner = []
        pos = 0
        idx = joined.find(old, pos)
        while idx != -1:
            # 未命中的區段原樣保留
            out_chars.append(joined[pos:idx])
            out_owner.extend(owner[pos:idx])
            # 命中：把 new 按來源段比例分配
            span = owner[idx:idx + len(old)]
            for o, sub in _distribute(new, _group(span)):
                out_chars.append(sub)
                out_owner.extend([o] * len(sub))
            pos = idx + len(old)
            idx = joined.find(old, pos)
        out_chars.append(joined[pos:])
        out_owner.extend(owner[pos:])
        joined = "".join(out_chars)
        owner = out_owner
    return joined, owner


def apply_cross_segment(bodies, pairs):
    """對一串段落文字 bodies 做跨段詞彙替換，回傳長度相同的新 bodies。

    bodies：各段的文字（第 2 行起，已用 \\n 接好），順序即段落順序。
    保證回傳的清單長度與順序與輸入一致（段數不變）。
    """
    joined = "".join(bodies)
    owner = []
    for i, b in enumerate(bodies):
        owner.extend([i] * len(b))

    joined, owner = _apply_pairs(joined, owner, pairs)

    new_bodies = [[] for _ in bodies]
    for ch, o in zip(joined, owner):
        new_bodies[o].append(ch)
    result = ["".join(parts) for parts in new_bodies]
    # 保險：若某段被清空但原本有字，退回原文，避免產生空段
    for i, b in enumerate(bodies):
        if result[i] == "" and b != "":
            result[i] = b
    return result


def apply(text: str, pairs=None) -> str:
    """單段替換（保留給其他呼叫端使用；跨段請走 apply_cross_segment）。

    pairs 省略時會即時載入設定檔；批次呼叫請自行先 load_pairs() 再傳進來。
    """
    if pairs is None:
        pairs = load_pairs(verbose=False)
    for old, new in pairs:
        text = text.replace(old, new)
    return text


def process_srt(src: Path, dst: Path, pairs=None) -> None:
    if pairs is None:
        pairs = load_pairs()

    content = src.read_text(encoding="utf-8-sig")
    segs = re.split(r"(\r?\n\r?\n)", content)  # 保留分隔符

    # 蒐集所有「文字段」：記錄它在 segs 的位置、header（段號+時間碼）、body（文字）
    text_positions = []
    headers = []
    bodies = []
    for si, seg in enumerate(segs):
        if not seg.strip() or seg.isspace() or "-->" not in seg:
            continue
        lines = seg.splitlines(keepends=False)
        if len(lines) < 3:
            continue
        text_positions.append(si)
        headers.append("\n".join(lines[:2]))   # 第 0、1 行不動
        bodies.append("\n".join(lines[2:]))     # 第 2 行起才清字

    new_bodies = apply_cross_segment(bodies, pairs)
    n_replaced = sum(1 for a, b in zip(bodies, new_bodies) if a != b)

    # 寫回原位，分隔符與非文字段原封不動
    out = list(segs)
    for k, si in enumerate(text_positions):
        out[si] = headers[k] + "\n" + new_bodies[k]

    dst.write_text("".join(out), encoding="utf-8")
    print(f"[OK] 輸出 {dst}")
    print(f"     {n_replaced} 段有替換")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="對 SRT 做機械式詞彙替換（跨段偵測，段數／段號／時間碼不變）。",
    )
    ap.add_argument("src", type=Path, help="輸入 SRT")
    ap.add_argument("--out", type=Path, required=True, help="輸出 SRT")
    ap.add_argument(
        "--vocab",
        type=Path,
        default=None,
        help=(
            "詞彙表 JSON（array of pairs，順序即優先序）。"
            f"未指定時依序找：環境變數 {ENV_VAR} → 工作目錄往上的 config/vocab.json"
            " → 腳本位置往上的 config/vocab.json；都沒有就不替換。"
        ),
    )
    args = ap.parse_args()

    try:
        pairs = load_pairs(args.vocab)
    except VocabConfigError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    process_srt(args.src, args.out, pairs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
