"""The /aso-copy helper: counting, Apple's written rules, and the front-row lookup. No network."""
import contextlib
import importlib.util
import io
import json
import os
import plistlib
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ['STRINGERS_NO_OPEN'] = '1'      # never open a browser during tests
PATH = os.path.join(ROOT, 'skills', 'stringers', 'scripts', 'aso-copy.py')
spec = importlib.util.spec_from_file_location('aso_copy', PATH)
aso = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aso)


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = aso.main(list(argv))
    return code, out.getvalue()


class TestCheck(unittest.TestCase):
    def test_limits_are_exact(self):
        ok = {'name': 'a' * 30, 'subtitle': 'b' * 30, 'keywords': 'c' * 100, 'promotional_text': 'd' * 170, 'description': 'e' * 4000}
        self.assertEqual(aso.check(ok)[1], [])
        for key in ok:
            counts, must, _ = aso.check(dict(ok, **{key: ok[key] + 'z'}))
            self.assertEqual(counts[key], aso.LIMITS[key] + 1)
            self.assertTrue(any(key in m and '1 over' in m for m in must), must)

    def test_a_trailing_newline_in_a_file_is_not_counted(self):
        self.assertEqual(aso.check({'name': 'Twofold\n'})[0]['name'], 7)

    def test_spaces_commas_and_empty_entries(self):
        self.assertIn('2 character(s) lost', ' '.join(aso.check({'keywords': 'rent, chore, bill'})[1]))
        self.assertIn('empty entry', ' '.join(aso.check({'keywords': 'rent,bill,'})[1]))
        self.assertIn('plain comma', ' '.join(aso.check({'keywords': '临期，囤货'})[1]))
        self.assertEqual(aso.check({'keywords': 'real estate,house'})[1], [])       # a space inside a phrase is allowed

    def test_repeats_across_fields_count_plurals_as_the_same_word(self):
        look = ' '.join(aso.check({'name': 'Twofold: Couples Budget', 'subtitle': 'Split bills', 'keywords': 'couple,bill,rent'})[2])
        self.assertIn('"couple" is used 2 times (name + keywords)', look)
        self.assertIn('"bill" is used 2 times (subtitle + keywords)', look)
        self.assertNotIn('"rent"', look)

    def test_words_that_only_look_plural_are_left_alone(self):
        for word in ('fitness', 'focus', 'tennis', 'bus', 'news'):
            self.assertEqual(aso.singular(word), word)
        self.assertEqual([aso.singular(w) for w in ('groceries', 'boxes', 'expenses', 'chores')], ['grocery', 'box', 'expense', 'chore'])

    def test_chinese_repeats_are_reported_as_whole_pieces(self):
        look = aso.check({'name': '先吃这个-食品保质期提醒', 'subtitle': '冰箱食材临期管家', 'keywords': '保质期,囤货清单'})[2]
        self.assertIn('"保质期" is used twice (name + keywords)', look)
        self.assertFalse([line for line in look if '囤货' in line])

    def test_chinese_keywords_warn_about_bytes_but_do_not_fail(self):
        counts, must, look = aso.check({'keywords': '食材收纳,剩菜剩饭,囤货清单,生鲜蔬菜,厨房整理,买菜计划,节约粮食,临期折扣'})
        self.assertLessEqual(counts['keywords'], 100)
        self.assertEqual(must, [])
        self.assertTrue(any('stop after "节约粮食"' in line for line in look), look)

    def test_price_category_filler_and_short_terms(self):
        self.assertTrue(aso.check({'subtitle': 'Free budget tracker'})[1])
        self.assertTrue(aso.check({'name': '先吃这个 ¥18买断'})[1])
        for ok_sub in ('A gluten-aware pantry', 'Gluten Free Recipes', 'Hands-free workout timer', 'Ad-free reading list'):
            self.assertEqual(aso.check({'subtitle': ok_sub})[1], [], ok_sub)
        look = ' '.join(aso.check({'keywords': 'finance,app,the,iou,hq'}, category='Finance')[2])
        self.assertIn('app, finance', look)
        self.assertIn('filler words in keywords: the', look)
        self.assertIn('2 characters or fewer (Apple asks for more than two): hq', look)
        self.assertEqual(aso.check({'keywords': '副业,记账,选品'})[2], [])

    def test_rival_brands_are_flagged_as_whole_words(self):
        rivals = ['Honeydue: Couples Finance', 'Splitwise', '过期啦 - 扫码录入的保质期提醒', '什么值得做-独立开发者出海选题']
        look = ' '.join(aso.check({'keywords': 'splitwise,honey,dues'}, rivals)[2])
        self.assertIn('"Splitwise"', look)
        self.assertNotIn('Honeydue', look)
        self.assertIn('"过期啦"', ' '.join(aso.check({'keywords': '过期啦,囤货'}, rivals)[2]))
        self.assertEqual(aso.check({'name': '什么值得做-出海选题与App拆解'}, rivals)[2], [])


class TestCommandLine(unittest.TestCase):
    def test_reads_json_and_a_fastlane_folder_and_sets_the_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            draft = os.path.join(d, 'draft.json')
            with open(draft, 'w', encoding='utf-8') as f:
                json.dump({'A': {'name': 'Twofold'}, 'B': {'name': 'x' * 31}}, f)
            code, out = run('check', draft)
            self.assertEqual(code, 1)
            self.assertIn('[A] name 7/30\n  nothing to fix', out)
            self.assertIn('[B] name 31/30', out)
            folder = os.path.join(d, 'en-US')
            os.mkdir(folder)
            for key, value in (('name', 'Twofold\n'), ('keywords', 'rent,chore\n')):
                with open(os.path.join(folder, key + '.txt'), 'w', encoding='utf-8') as f:
                    f.write(value)
            self.assertEqual(run('check', folder), (0, '[en-US] name 7/30 · keywords 10/100\n  nothing to fix\n'))

    def test_rank_prints_facts_and_never_a_score(self):
        apps = {'results': [{'trackName': 'Splitwise: Split Expenses', 'userRatingCount': 30482, 'releaseDate': '2011-08-24T07:00:00Z',
                             'trackViewUrl': 'https://apps.apple.com/us/app/splitwise/id458023433?uo=4'}]}
        hints = plistlib.dumps({'hints': [{'term': 'Split Bill'}, {'term': 'Split Expenses'}]})
        with mock.patch.object(aso, 'get', side_effect=lambda url, headers=None: hints if 'MZSearchHints' in url else json.dumps(apps).encode()):
            code, out = run('rank', 'split expenses')
        self.assertEqual(code, 0)
        self.assertIn('1. Splitwise: Split Expenses · 30,482 ratings · 2011-08-24', out)
        self.assertIn('1 have the term in their title', out)
        self.assertIn('suggested by the search box: yes (#2)', out)
        self.assertIn('not a popularity score', out)

    def test_namesakes_are_found_beyond_the_first_rows(self):
        for mine, other in (('Twofold', 'Twofold: Couples Budget'), ('Twofold', 'Two Fold: Uno\'s Quest'), ('Twofold', 'twofold inc.'),
                            ('先吃这个', '先吃它-食材保质期管理'), ('先吃这个', '先吃')):
            self.assertTrue(aso.looks_alike(mine, other), other)
        for mine, other in (('Twofold', 'Honeydue: Couples Finance'), ('Twofold', 'Threefold'), ('先吃这个', '过期啦 - 保质期提醒')):
            self.assertFalse(aso.looks_alike(mine, other), other)

    def test_the_name_is_compared_locally_and_never_sent(self):
        apps = [{'trackName': 'Other %d' % i} for i in range(20)] + [{'trackName': 'Twofold: Couples Budget', 'primaryGenreName': 'Finance'}]
        asked = []

        def fake(url, headers=None):
            asked.append(url)
            return json.dumps({'results': apps}).encode()
        with mock.patch.object(aso, 'get', side_effect=fake):
            out = run('rank', 'couples budget', '--name', 'Twofold')[1]
            self.assertIn('Twofold: Couples Budget · Finance', out)       # found at place 21, behind the printed rows
            self.assertIn('none among the 21 apps', run('rank', 'rent', '--name', 'Zebrafish')[1])
        self.assertTrue(asked)
        self.assertFalse([u for u in asked if 'twofold' in u.lower() or 'zebrafish' in u.lower()])

    def test_rank_says_so_when_apple_cannot_be_reached(self):
        with mock.patch.object(aso, 'get', side_effect=OSError('offline')):
            code, out = run('rank', 'split expenses')
        self.assertEqual(code, 1)
        self.assertIn('search failed: offline', out)
        self.assertIn('WARNING: 1 of 1 terms failed', out)

    def test_rank_warns_on_partial_failure_and_namesake_caveat(self):
        def fake(url, headers=None):
            if 'MZSearchHints' in url:
                return plistlib.dumps({'hints': []})
            if 'term=bad' in url:
                raise OSError('HTTP Error 403')
            return json.dumps({'results': [{'trackName': 'Other App', 'userRatingCount': 10, 'releaseDate': '2026-01-01'}]}).encode()
        with mock.patch.object(aso, 'get', side_effect=fake):
            code, out = run('rank', 'good', 'bad', '--name', 'SipWell')
        self.assertEqual(code, 0)
        self.assertIn('WARNING: 1 of 2 terms failed', out)
        self.assertIn('NOT a full App Store clearance', out)

    def test_a_missing_suggestion_list_is_unknown_not_no(self):
        def fake(url, headers=None):
            if 'MZSearchHints' in url:
                raise OSError('blocked')
            return b'{"results": []}'
        with mock.patch.object(aso, 'get', side_effect=fake):
            self.assertIn('suggested by the search box: could not be read', run('rank', 'rent')[1])


class TestBuildAsoCopyBoard(unittest.TestCase):
    def test_builds_offline_single_direction_board_in_zh_and_en(self):
        board_path = os.path.join(ROOT, 'skills', 'stringers', 'scripts', 'build-aso-copy-board.py')
        bspec = importlib.util.spec_from_file_location('build_aso_copy_board', board_path)
        mod = importlib.util.module_from_spec(bspec)
        bspec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as d:
            rank_file = os.path.join(d, 'rank.json')
            with open(rank_file, 'w', encoding='utf-8') as f:
                json.dump([{
                    'term': 'budget',
                    'apps': [
                        {'name': 'Twofold: Couples Budget', 'ratings': 0, 'released': '2026-12-01', 'category': 'Finance', 'icon': '', 'shots': []},
                        {'name': 'Splitwise', 'ratings': 30482, 'released': '2011-08-24', 'category': 'Finance', 'icon': '', 'shots': []},
                    ],
                }], f)
            for lang, expected_title in (('zh', 'ASO 关键词掘金'), ('en', 'App Store ASO')):
                manifest = os.path.join(d, f'board-{lang}.json')
                with open(manifest, 'w', encoding='utf-8') as f:
                    json.dump({
                        'lang': lang,
                        'country': 'US' if lang == 'en' else 'CN',
                        'date': '2026-12-25',
                        'app': {'name': 'Twofold', 'category': 'Finance'},
                        'copy': {'name': 'Twofold: Couples Budget', 'subtitle': 'Split bills calmly', 'keywords': 'budget,rent,chore'},
                        'terms': [
                            {'term': 'budget', 'status': 'keep', 'surface': 'keywords', 'angle': 'problem',
                             'official_pop': '55/100', 'suggest': '#1', 'under_100': '4/10', 'title_hits': '6/10',
                             'top_rivals': 'Splitwise(30,482)', 'reason': 'High intent'},
                            {'term': 'crypto', 'status': 'skip', 'angle': 'trap', 'reason': 'Wrong audience'},
                        ],
                        'namesake': {'safe': True, 'summary': 'None found.'},
                    }, f)
                out_dir = os.path.join(d, f'out-{lang}')
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(mod.main([manifest, '-o', out_dir, '--rank', rank_file, '--no-embed']), 0)
                with open(os.path.join(out_dir, 'index.html'), encoding='utf-8') as hf:
                    html = hf.read()
                self.assertIn(expected_title, html)
                self.assertIn('aspect-ratio:393/852', html)
                self.assertIn('Splitwise', html)
                self.assertNotIn('Twofold: Couples Budget","category":"Finance","ratings":0', html)  # own app filtered from rivals
                self.assertNotIn('线上现版', html)
                self.assertNotIn('备选版', html)
                self.assertNotIn('noteInput', html)


if __name__ == '__main__':
    unittest.main()
