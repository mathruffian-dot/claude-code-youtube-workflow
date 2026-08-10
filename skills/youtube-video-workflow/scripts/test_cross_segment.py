#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跨段詞彙替換的單元測試。

涵蓋：
  - 段內替換（行為與逐段替換一致）
  - 跨兩段邊界的詞（核心修復：被 Whisper 切成兩半的詞）
  - 替換後段數不變、時間碼不變、段號不變（過 validate_srt）
  - 分隔符 / CRLF / 多行字幕不被破壞

設計原則：
  本測試**不依賴任何設定檔**（config/vocab.json、config/replacements.tsv 等
  都不在 repo 內，只有 *.example.* 範本）。所有替換規則都在測試裡直接傳入，
  所以不論使用者有沒有建立自己的設定檔，結果都一樣。

  受測模組一律從「本檔所在目錄」載入；缺檔時整組測試 skip 而不是 ImportError 炸掉。

執行：
  python test_cross_segment.py        # 或 python -m unittest test_cross_segment
"""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _try_load(name):
    """從同目錄載入 <name>.py；找不到或載入失敗時回 None（讓測試 skip 而非炸掉）。"""
    path = HERE / f"{name}.py"
    if not path.exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod
    except Exception as exc:  # noqa: BLE001 - 測試環境缺件時要能優雅跳過
        print(f"[WARN] 載入 {path} 失敗，相關測試將被略過：{exc}")
        return None


apply_vocab = _try_load("apply_vocab")
validate_srt = _try_load("validate_srt")
finalize = _try_load("finalize_subtitles")

HAS_VOCAB = apply_vocab is not None and validate_srt is not None
HAS_FINALIZE = finalize is not None and validate_srt is not None


def make_srt(blocks, newline="\n"):
    """blocks: [(idx, tc, text), ...] → SRT 字串。"""
    parts = []
    for idx, tc, text in blocks:
        parts.append(f"{idx}{newline}{tc}{newline}{text}")
    return (newline + newline).join(parts) + newline + newline


def parse(path):
    return validate_srt.parse_srt(Path(path))


@unittest.skipUnless(apply_vocab is not None, "找不到同目錄的 apply_vocab.py")
class TestDistribute(unittest.TestCase):
    """比例分配器：跨段替換的核心，決定替換結果怎麼分回原段落。"""

    def test_single_owner_keeps_whole(self):
        # 未跨段：整串歸同一段，等同逐段替換的行為
        self.assertEqual(
            apply_vocab._distribute("AB", [(7, 2)]),
            [(7, "AB")],
        )

    def test_two_owners_equal_split(self):
        # 一個詞被切在段 315／段 316 邊界 → 替換結果各回一段
        out = apply_vocab._distribute("AB", apply_vocab._group([315, 316]))
        self.assertEqual(out, [(315, "A"), (316, "B")])

    def test_no_empty_group_when_long_enough(self):
        # new 比段數多時，每段至少 1 字，不可清空任何來源段（validate_srt 不允許空段）
        out = apply_vocab._distribute("ABCDE", apply_vocab._group([1, 2]))
        for _, sub in out:
            self.assertGreaterEqual(len(sub), 1)
        self.assertEqual("".join(s for _, s in out), "ABCDE")

    def test_group_compresses_runs(self):
        self.assertEqual(apply_vocab._group([3, 3, 4, 4, 4]), [(3, 2), (4, 3)])


@unittest.skipUnless(apply_vocab is not None, "找不到同目錄的 apply_vocab.py")
class TestApplyVocabEngine(unittest.TestCase):
    """直接測跨段引擎，規則由測試傳入，與 config/vocab.json 無關。"""

    def test_cross_boundary_chinese(self):
        # 中文詞被切在段界：段A 結尾「叫」＋ 段B 開頭「本」
        bodies = ["這份叫", "本要改"]
        out = apply_vocab.apply_cross_segment(bodies, [("叫本", "腳本")])
        self.assertEqual(len(out), 2, "段數不可改變")
        self.assertIn("腳本", "".join(out))
        self.assertNotIn("叫本", "".join(out))

    def test_cross_boundary_english(self):
        # 英文詞被切：Pyton → Python，跨兩段
        bodies = ["先裝Py", "ton 環境"]
        out = apply_vocab.apply_cross_segment(bodies, [("Pyton", "Python")])
        self.assertEqual(len(out), 2)
        self.assertIn("Python", "".join(out))

    def test_within_segment_same_as_plain_replace(self):
        # 段內命中：與單純的 str.replace 結果一致
        bodies = ["請打開Pyton"]
        out = apply_vocab.apply_cross_segment(bodies, [("Pyton", "Python")])
        self.assertEqual(out, ["請打開Python"])

    def test_no_rule_no_change(self):
        bodies = ["第一段", "第二段"]
        self.assertEqual(apply_vocab.apply_cross_segment(bodies, []), bodies)

    def test_never_empties_a_segment(self):
        # 替換成空字串時，來源段會退回原文，不產生空段
        bodies = ["AA", "BB"]
        out = apply_vocab.apply_cross_segment(bodies, [("AABB", "")])
        for seg in out:
            self.assertNotEqual(seg, "")


@unittest.skipUnless(HAS_VOCAB, "找不到同目錄的 apply_vocab.py 或 validate_srt.py")
class TestApplyVocabFile(unittest.TestCase):
    """整份 SRT 進出：不論詞表內容為何，結構都必須原封不動。"""

    def _run(self, src_text):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "in.srt"
            dst = Path(d) / "out.srt"
            # 用 bytes 寫入，避免 Windows 的換行轉換破壞手工 CRLF
            src.write_bytes(src_text.encode("utf-8"))
            apply_vocab.process_srt(src, dst)
            rc = validate_srt.validate(src, dst)
            return parse(dst), rc

    def test_structure_preserved(self):
        src = make_srt([
            ("1", "00:00:10,000 --> 00:00:12,000", "這是第一段的內容"),
            ("2", "00:00:12,000 --> 00:00:14,000", "這是第二段的內容"),
            ("3", "00:00:14,000 --> 00:00:16,500", "這是第三段的內容"),
        ])
        clean, rc = self._run(src)
        self.assertEqual(rc, 0, "validate_srt 必須通過（段數/時間碼/段號一致）")
        self.assertEqual(len(clean), 3, "段數不可改變")
        self.assertEqual(clean[0][1], "00:00:10,000 --> 00:00:12,000")
        self.assertEqual(clean[2][1], "00:00:14,000 --> 00:00:16,500")

    def test_crlf_and_separators_preserved(self):
        src = make_srt([
            ("1", "00:00:00,000 --> 00:00:02,000", "第一段文字"),
            ("2", "00:00:02,000 --> 00:00:04,000", "第二段文字"),
        ], newline="\r\n")
        clean, rc = self._run(src)
        self.assertEqual(rc, 0)
        self.assertEqual(len(clean), 2)

    def test_multiline_body_preserved(self):
        src = make_srt([
            ("1", "00:00:00,000 --> 00:00:02,000", "上行文字\n下行文字"),
        ])
        clean, rc = self._run(src)
        self.assertEqual(rc, 0)
        self.assertEqual(len(clean), 1)


@unittest.skipUnless(HAS_FINALIZE, "找不到同目錄的 finalize_subtitles.py 或 validate_srt.py")
class TestFinalize(unittest.TestCase):
    def _run(self, src_text, replaces, builtin=None):
        custom = []
        for r in replaces:
            old, new = r.split("->", 1)
            custom.append((old.strip(), new.strip()))
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "in.srt"
            dst = Path(d) / "out.srt"
            src.write_bytes(src_text.encode("utf-8"))
            # builtin 明確傳入，測試不受使用者 config/replacements.tsv 影響
            finalize.process_srt(src, dst, custom, builtin or [])
            rc = validate_srt.validate(src, dst)
            return parse(dst), rc

    def test_builtin_table_cross_boundary(self):
        # 內建替換表（來自 config/replacements.tsv）也吃跨段：Open AI → OpenAI
        src = make_srt([
            ("1", "00:00:00,000 --> 00:00:02,000", "先打開Open"),
            ("2", "00:00:02,000 --> 00:00:04,000", " AI 網站"),
        ])
        clean, rc = self._run(src, [], builtin=[("Open AI", "OpenAI")])
        self.assertEqual(rc, 0)
        joined = clean[0][2] + clean[1][2]
        self.assertIn("OpenAI", joined)

    def test_builtin_table_is_case_sensitive(self):
        # 內建表是「大小寫敏感的字面替換」，大小寫不同就不該命中
        src = make_srt([
            ("1", "00:00:00,000 --> 00:00:02,000", "先打開open ai 網站"),
        ])
        clean, rc = self._run(src, [], builtin=[("Open AI", "OpenAI")])
        self.assertEqual(rc, 0)
        self.assertEqual(clean[0][2], "先打開open ai 網站")

    def test_empty_builtin_table_is_noop(self):
        # 讀不到 config/replacements.tsv 時走空表：不替換、不報錯、內容原樣
        src = make_srt([
            ("1", "00:00:00,000 --> 00:00:02,000", "完全不該被改動的一段話"),
        ])
        clean, rc = self._run(src, [], builtin=[])
        self.assertEqual(rc, 0)
        self.assertEqual(clean[0][2], "完全不該被改動的一段話")

    def test_custom_cross_boundary(self):
        # 命令列 --replace 的全域規則同樣吃跨段
        src = make_srt([
            ("1", "00:00:00,000 --> 00:00:02,000", "他說叫"),
            ("2", "00:00:02,000 --> 00:00:04,000", "本寫好了"),
        ])
        clean, rc = self._run(src, ["叫本->腳本"])
        self.assertEqual(rc, 0)
        joined = clean[0][2] + clean[1][2]
        self.assertIn("腳本", joined)
        self.assertNotIn("叫本", joined)

    def test_global_rule_ignores_case(self):
        # 全域規則是 re.IGNORECASE：大小寫不同一樣會被替換
        src = make_srt([
            ("1", "00:00:00,000 --> 00:00:02,000", "打開pyton 環境"),
        ])
        clean, rc = self._run(src, ["Pyton->Python"])
        self.assertEqual(rc, 0)
        self.assertIn("Python", clean[0][2])

    def test_global_rule_has_no_word_boundary(self):
        # 文件化的已知陷阱：全域規則沒有詞界限制，會咬進更長的詞裡
        src = make_srt([
            ("1", "00:00:00,000 --> 00:00:02,000", "Abcdef 是一個詞"),
        ])
        clean, rc = self._run(src, ["Abc->Abcx"])
        self.assertEqual(rc, 0)
        self.assertIn("Abcxdef", clean[0][2])

    def test_per_segment_rule_still_single_segment(self):
        # 段號規則只作用於指定那一段
        src = make_srt([
            ("390", "00:00:00,000 --> 00:00:02,000", "這個AGE很強"),
            ("391", "00:00:02,000 --> 00:00:04,000", "另一個AGE不動"),
        ])
        clean, rc = self._run(src, ["390:AGE->Agent"])
        self.assertEqual(rc, 0)
        self.assertIn("Agent", clean[0][2])
        self.assertIn("AGE", clean[1][2])  # 段號規則只動 390

    def test_per_segment_rule_is_case_sensitive(self):
        # 段號規則是大小寫敏感的 str.replace，小寫不會被動到
        src = make_srt([
            ("390", "00:00:00,000 --> 00:00:02,000", "這個age不該被動"),
        ])
        clean, rc = self._run(src, ["390:AGE->Agent"])
        self.assertEqual(rc, 0)
        self.assertEqual(clean[0][2], "這個age不該被動")

    def test_crlf_preserved(self):
        src = make_srt([
            ("1", "00:00:00,000 --> 00:00:02,000", "改成叫"),
            ("2", "00:00:02,000 --> 00:00:04,000", "本了"),
        ], newline="\r\n")
        clean, rc = self._run(src, ["叫本->腳本"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(clean), 2)


@unittest.skipUnless(finalize is not None, "找不到同目錄的 finalize_subtitles.py")
class TestReplacementsTsvParsing(unittest.TestCase):
    """設定檔解析：`#` 註解、空行、缺 TAB 的行都不能讓程式壞掉。"""

    def test_parse_basic(self):
        text = (
            "# 這是註解\n"
            "\n"
            "Github\tGitHub\n"
            "Open AI\tOpenAI\n"
        )
        self.assertEqual(
            finalize.parse_replacements_tsv(text),
            [("Github", "GitHub"), ("Open AI", "OpenAI")],
        )

    def test_parse_skips_malformed_lines(self):
        text = "沒有TAB的一行\nGithub\tGitHub\n\t只有新字\n"
        self.assertEqual(finalize.parse_replacements_tsv(text), [("Github", "GitHub")])

    def test_missing_file_returns_empty(self):
        # 檔案不存在 = 空表，不丟例外
        self.assertEqual(
            finalize.load_replacements_file(HERE / "__definitely_not_here__.tsv"),
            [],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
