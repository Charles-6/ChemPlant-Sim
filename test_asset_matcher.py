import json
import unittest
from pathlib import Path
from asset_matcher import best_asset_match, score_asset, VOCABULARY

ROOT = Path(__file__).resolve().parent
CATALOG = json.loads((ROOT / 'equipment_catalog.json').read_text(encoding='utf-8'))
ITEMS = {item['name']: item for group in CATALOG for item in group['items']}

class AssetMatcherTests(unittest.TestCase):
    def test_chinese_filename(self):
        score, hits = score_asset(ITEMS['离心泵'], Path('离心泵_现场照片.jpg'))
        self.assertGreaterEqual(score, 80)
        self.assertTrue(hits)

    def test_english_filename(self):
        score, hits = score_asset(ITEMS['板式换热器'], Path('plate-heat-exchanger.png'))
        self.assertGreaterEqual(score, 80)
        self.assertTrue(hits)

    def test_industry_abbreviation(self):
        score, hits = score_asset(ITEMS['反应器（CSTR）'], Path('continuous_stirred_tank_reactor.jpg'))
        self.assertGreaterEqual(score, 80)

    def test_material_formula_and_common_name(self):
        score, hits = score_asset(ITEMS['氢氧化钠'], Path('caustic_soda_NaOH.jpg'))
        self.assertGreaterEqual(score, 80)

    def test_ambiguous_alias_is_not_auto_assigned(self):
        # rotary kiln appears in both dryer and calciner/roaster entries.
        a = score_asset(ITEMS['回转窑 / 转筒干燥器'], Path('rotary_kiln.jpg'))[0]
        b = score_asset(ITEMS['回转窑 / 焙烧炉'], Path('rotary_kiln.jpg'))[0]
        self.assertEqual(a, 0)
        self.assertEqual(b, 0)

    def test_specific_alias_still_matches(self):
        score, hits = score_asset(ITEMS['回转窑 / 焙烧炉'], Path('rotary_calciner.jpg'))
        self.assertGreaterEqual(score, 80)

    def test_no_generic_guess(self):
        score, hits = score_asset(ITEMS['离心泵'], Path('industrial_equipment_001.jpg'))
        self.assertEqual(score, 0)

    def test_vocabulary_covers_catalog(self):
        self.assertEqual(set(ITEMS), set(VOCABULARY))

    def test_one_photo_cannot_be_reused(self):
        candidate = Path('centrifugal_pump.jpg')
        used = {candidate.resolve()}
        match, score, hits = best_asset_match(ITEMS['离心泵'], [candidate], used)
        self.assertIsNone(match)

if __name__ == '__main__':
    unittest.main(verbosity=2)
