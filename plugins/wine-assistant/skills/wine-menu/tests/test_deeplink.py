"""Offline contract tests for the Wine Assistant Pages destination."""
import json
import random
import string
import subprocess
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

SCRIPT = Path(__file__).parents[1] / 'scripts' / 'deeplink.py'
sys.path.insert(0, str(SCRIPT.parent))

from deeplink import build_link, decode_link, validate_wines, LinkError  # type: ignore


class WineLinkTests(unittest.TestCase):
    def setUp(self):
        self.wines = [
            {"name": "G.D. Vajra Barbera d'Alba", "year": 2022, "type": "red", "menuPrice": 58, "metadata": {"serving": "bottle"}},
            {"name": "Château d'Yquem Sauternes", "year": 2015, "type": "dessert", "menuPrice": 39, "metadata": {"serving": "glass"}},
            {"name": "François Chidaine Les Choisilles", "type": "white", "menuPrice": 18.5, "metadata": {"serving": "125ml"}},
            {"name": "Bérêche et Fils Réserve Brut", "type": "sparkling", "menuPrice": 98},
            {"name": "Kelley Fox Mirabai", "year": 2021, "type": "red"},
            {"name": "Rosé de Saignée", "type": "rose", "menuPrice": 23},
            {"name": "Amontillado La Bota", "type": "fortified", "menuPrice": 11, "metadata": {"serving": "75ml"}},
            {"name": "Weingut Ökonomierat Rebholz", "year": 2020, "type": "white", "menuPrice": 65},
            {"name": "Hoshizora ☄️ Cuvée", "menuPrice": 1800},
            {"name": "Opus One", "year": 2021, "menuPrice": 420, "metadata": {"section": "Red Wines"}},
        ]

    def test_numeric_top_level_menu_price_round_trips(self):
        wines = [
            {"name": "G.D. Vajra Barbera d'Alba", "year": 2022, "menuPrice": 58},
            {"name": "Château d'Yquem", "menuPrice": 39.5, "metadata": {"serving": "glass"}},
            {"name": "Opus One", "menuPrice": 0},
            {"name": "Bérêche et Fils", "type": "sparkling"},
        ]
        link = build_link(wines)
        self.assertEqual(decode_link(link['url'])['wines'], wines)
        self.assertIn('autorun=true', link['url'])

    def test_non_numeric_and_negative_menu_prices_are_rejected(self):
        for price in ["£58", "58", None, True, False, -1, float('nan'), float('inf'), [], {}]:
            with self.subTest(price=price), self.assertRaisesRegex(LinkError, 'menuPrice'):
                validate_wines([{"name": "Wine", "menuPrice": price}])

    def test_menu_price_above_js_safe_integer_rejected(self):
        with self.assertRaisesRegex(LinkError, 'menuPrice'):
            validate_wines([{"name": "Wine", "menuPrice": 2**53 + 1}])

    def test_legacy_metadata_menuprice_does_not_silently_pass(self):
        with self.assertRaisesRegex(LinkError, 'menuPrice'):
            validate_wines([{"name": "Wine", "metadata": {"menuPrice": "£58"}}])

    def test_round_trip_preserves_wines_order_prices_and_unicode(self):
        result = build_link(self.wines)
        self.assertEqual(result['count'], len(self.wines))
        self.assertTrue(result['url'].startswith('https://choonkiatlee.github.io/wines/#'))
        self.assertIn('autorun=true', result['url'])
        self.assertNotIn('sort=', result['url'])
        self.assertEqual(decode_link(result['url']), {'wines': self.wines, 'autorun': True})

    def test_compares_with_native_js_json_query_and_gzip_decoding(self):
        result = build_link(self.wines)
        js = r'''
        const { gunzipSync } = require('node:zlib');
        const url = new URL(process.argv[1]);
        const params = new URLSearchParams(url.hash.slice(1));
        const raw = params.has('z') ? gunzipSync(Buffer.from(params.get('z'), 'base64url')).toString('utf8') : params.get('wines');
        process.stdout.write(JSON.stringify({wines: JSON.parse(raw), autorun: params.get('autorun') === 'true'}));
        '''
        run = subprocess.run(['node', '-e', js, result['url']], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(run.stdout), {'wines': self.wines, 'autorun': True})

    def test_two_page_synthetic_menu_fixture_round_trip(self):
        expected_file = Path(__file__).parent / 'fixtures' / 'expected-wines.json'
        expected = json.loads(expected_file.read_text(encoding='utf-8'))
        self.assertEqual(len(expected), 10)  # photo 2 repeats the last wine of photo 1
        self.assertEqual(decode_link(build_link(expected)['url'])['wines'], expected)

    def test_plain_payload_uses_wines_query(self):
        result = build_link([{'name': 'Test'}])
        self.assertFalse(result['compressed'])
        self.assertIn('#wines=', result['url'])
        self.assertEqual(decode_link(result['url'])['wines'], [{'name': 'Test'}])

    def test_no_autorun(self):
        out = build_link([self.wines[0]], autorun=False)
        self.assertNotIn('autorun=', out['url'])
        self.assertFalse(decode_link(out['url'])['autorun'])

    def test_preserves_value_types_and_metadata_order(self):
        wines = [{"name": "Test", "menuPrice": 12, "metadata": {"serving": "glass", "available": False, "stock": 0, "note": None}}]
        out = decode_link(build_link(wines)['url'])['wines']
        self.assertEqual(out, wines)
        self.assertEqual(list(out[0]['metadata'].keys()), list(wines[0]['metadata'].keys()))

    def test_whitespace_trimming_like_pages(self):
        wines = [{"name": "  Opus One  ", "year": 2022}]
        self.assertEqual(validate_wines(wines), [{"name": "Opus One", "year": 2022}])

    def test_60_wines_compresses_without_truncation(self):
        wines = [{"name": f"Domaine de l'Étoile – Cuvée {i:02d}", "year": 2010+i%15, "type": "white", "menuPrice": i*3+10, "metadata": {"serving": "bottle"}} for i in range(60)]
        result = build_link(wines)
        self.assertEqual(result['count'], 60)
        self.assertTrue(result['compressed'])
        self.assertLessEqual(len(result['url']), 8000)
        self.assertEqual(decode_link(result['url'])['wines'], wines)

    def test_oversized_compressed_link_raises_never_truncates(self):
        rng = random.Random(42)
        wines = [{"name": ''.join(rng.choices(string.ascii_letters, k=220))} for _ in range(60)]
        with self.assertRaisesRegex(LinkError, 'too long|Split'):
            build_link(wines)

    def test_vintage_range_and_type_rejections(self):
        for invalid in [1900.1, True, 0, 1799, 2101, '2022']:
            with self.subTest(year=invalid), self.assertRaises(LinkError):
                validate_wines([{"name": "Opus One", "year": invalid}])
        with self.assertRaises(LinkError):
            validate_wines([{"name": "Rosé", "type": "rosé"}])

    def test_invalid_input_length_rejects(self):
        with self.assertRaises(LinkError):
            validate_wines([])
        with self.assertRaises(LinkError):
            validate_wines([{"name": "Wine"}]*61)
        with self.assertRaises(LinkError):
            validate_wines([{"name": "x"*221}])
        with self.assertRaises(LinkError):
            validate_wines([{"name": "🎈"*111}])  # UTF-16 code units, not Python code points

    def test_metadata_validation(self):
        for metadata in [
            {"__proto__": "malice"}, {"bad-key": "x"}, {"x": []}, {"x": {}},
            {"x": float('nan')}, {"x": float('inf')}, {"x": "a"*221},
            {f"k{i}": i for i in range(9)},
        ]:
            with self.subTest(metadata=metadata), self.assertRaises(LinkError):
                validate_wines([{"name": "Wine", "metadata": metadata}])
        with self.assertRaises(LinkError):
            validate_wines([{"name": "Wine", "metadata": None}])

    def test_bad_top_level_and_unknown_fields_cannot_disappear_silently(self):
        for invalid in [None, {}, "wine", ["wine"], [{"name": ""}], [{"name": "Wine", "price": "£99"}]]:
            with self.subTest(value=invalid), self.assertRaises(LinkError):
                validate_wines(invalid)

    def test_payload_exceeds_24k_rejected(self):
        wines = [{"name": "X", "metadata": {f"m{j}": "x"*220 for j in range(8)}} for _ in range(60)]
        with self.assertRaisesRegex(LinkError, '24 KB'):
            build_link(wines)

    def test_mock_api_receives_canonical_array_unchanged(self):
        # A future API destination receives the same records, not re-extracted or URL-decoded ones.
        captured = []
        def mock_enrich_wines(wines):
            captured.append(wines)
            return {"matches": []}
        canonical = validate_wines(self.wines)
        build_link(canonical)
        mock_enrich_wines(canonical)
        self.assertEqual(captured[0], self.wines)

    def test_cli_with_stdin(self):
        run = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(self.wines, ensure_ascii=False), capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(decode_link(json.loads(run.stdout)['url'])['wines'], self.wines)

    def test_cli_fails_nonzero_on_invalid_input(self):
        run = subprocess.run([sys.executable, str(SCRIPT)], input='[{"name":""}]', capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('error', run.stderr.lower())
        self.assertFalse(run.stdout.strip())


if __name__ == '__main__':
    unittest.main()
