"""Regression checks for bottle photographs using the SAME wine-input contract.

Visual recognition is verified manually in ChatGPT, not by pretending a deterministic
Python unit test can read pixels. These tests verify the packaged skill and
expected outputs can use the existing encoder with no schema changes.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from deeplink import build_link, decode_link, validate_wines, LinkError


class BottleLabelSupportTests(unittest.TestCase):
    def test_bottle_guidance_is_available_and_covers_single_and_multiple(self):
        guidance = (ROOT / 'references' / 'bottle-labels.md').read_text(encoding='utf-8')
        self.assertIn('single bottle', guidance.lower())
        self.assertIn('multiple bottles', guidance.lower())
        self.assertIn('shelf', guidance.lower())
        self.assertIn('partially', guidance.lower())

    def test_skill_trigger_and_extraction_reference_bottle_labels(self):
        skill = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        self.assertIn('bottle labels', skill.lower())
        self.assertIn('references/bottle-labels.md', skill)
        self.assertIn('WineInput[]', skill)
        self.assertIn('top-level numeric `menuPrice`', skill)

    def test_direct_link_documentation_round_trips_without_encoder(self):
        skill = (ROOT / 'SKILL.md').read_text(encoding='utf-8')
        self.assertIn('No code execution, Python script, browser visit, network call, or separate validation step is required', skill)
        self.assertIn('Do not require or run the bundled Python helper for ordinary short links', skill)
        self.assertIn('&autorun=false', skill)
        example = re.search(r'https://choonkiatlee\.github\.io/wines/#wines=%[^\s]+', skill).group(0)
        expected = [{"name":"Bérêche & Fils (Brut) + Réserve","type":"sparkling","menuPrice":58}]
        self.assertEqual(decode_link(example), {'wines': expected, 'autorun': True})
        self.assertEqual(decode_link(example.replace('&autorun=true', '&autorun=false')), {'wines': expected, 'autorun': False})

    def test_skill_launch_prompt_invites_bottle_photos(self):
        meta = (ROOT / 'agents/openai.yaml').read_text(encoding='utf-8').lower()
        self.assertIn('bottle', meta)

    def test_single_bottle_without_price_still_produces_a_link(self):
        wine = [{'name': 'Soalheiro Alvarinho', 'year': 2025, 'type': 'white'}]
        self.assertEqual(decode_link(build_link(wine)['url'])['wines'], wine)

    def test_multi_bottle_photo_expected_array_round_trips(self):
        expected = json.loads((ROOT / 'tests/fixtures/bottle-display-expected.json').read_text(encoding='utf-8'))
        self.assertEqual(len(expected), 3)
        self.assertEqual(decode_link(build_link(expected)['url']), {'wines': expected, 'autorun': True})
        self.assertEqual([w.get('menuPrice') for w in expected], [16.8, 23, None])
        self.assertEqual([w['year'] for w in expected], [2024, 2025, 2025])
        self.assertTrue(all('menuPrice' not in (w.get('metadata') or {}) for w in expected))

    def test_only_complete_bottles_are_in_reference_fixture(self):
        expected = json.loads((ROOT / 'tests/fixtures/bottle-display-expected.json').read_text(encoding='utf-8'))
        self.assertEqual([w['name'] for w in expected], [
            'Quinta de Azevedo Alvarinho Escolha',
            'Soalheiro Alvarinho',
            'Eradus Sauvignon Blanc',
        ])
        validate_wines(expected)


if __name__ == '__main__':
    unittest.main()
