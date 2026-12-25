import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from track_adapters import (CLAIM_TYPES, new_claim, new_shanhai_card, new_xinli_block,
                            validate_claims, validate_kandong, validate_shanhai_cards,
                            validate_xinli)


class TrackAdapterTests(unittest.TestCase):
    def test_shanhai_cards_require_source_and_3_4(self):
        cards = [new_shanhai_card("card_01", "九尾狐", "《山海经》记载……", "《山海经·南山经》")]
        errors, warnings = validate_shanhai_cards(cards)
        self.assertEqual(errors, [])
        self.assertTrue(warnings)

    def test_shanhai_rejects_wrong_aspect(self):
        card = new_shanhai_card("card_01", "t", "s", "src", aspect_ratio="9:16")
        errors, _ = validate_shanhai_cards([card])
        self.assertTrue(any("3:4" in error for error in errors))

    def test_kandong_claims_require_type_text_source(self):
        claims = [new_claim("数据", "纳什均衡演示数据", "官方统计 2025")]
        self.assertEqual(validate_claims(claims), [])
        self.assertEqual(len(CLAIM_TYPES), 5)

    def test_kandong_chart_shot_requires_code_rendered(self):
        claims = [new_claim("定义", "博弈论", "教材")]
        shots = [
            {"shot": 1, "narration": "场景", "type": "scene"},
            {"shot": 2, "narration": "矩阵", "type": "chart", "code_rendered": False, "data_source": "d"},
        ]
        errors, _ = validate_kandong(claims, shots)
        self.assertTrue(any("code_rendered" in e for e in errors))

    def test_xinli_requires_boundaries(self):
        blocks = [new_xinli_block(f"block_{i:02d}", f"块{i}", "旁白", "视觉", "字幕", "情绪")
                  for i in range(1, 8)]
        errors, warnings = validate_xinli(blocks, True, True)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_xinli_missing_blocks_warns(self):
        blocks = [new_xinli_block("block_01", "t", "n", "v", "s", "e")]
        _, warnings = validate_xinli(blocks, True, True)
        self.assertTrue(any("1 blocks" in w for w in warnings))


if __name__ == "__main__":
    unittest.main()
