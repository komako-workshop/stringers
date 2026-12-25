"""The /aso-copy helper: counting, Apple's written rules, and the front-row lookup, and the peer library. No network."""
import contextlib
import importlib.util
import io
import json
import os
import plistlib
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
        self.assertEqual(aso.check({'subtitle': 'A gluten-aware pantry'})[1], [])
        look = ' '.join(aso.check({'keywords': 'finance,app,the,iou,hq'}, category='Finance')[2])
        self.assertIn('app, finance', look)
        self.assertIn('filler words in keywords: the', look)
        self.assertIn('2 characters or fewer (Apple asks for more than two): hq', look)

    def test_rival_brands_are_flagged_as_whole_words(self):
        rivals = ['Honeydue: Couples Finance', 'Splitwise', '过期啦 - 扫码录入的保质期提醒']
        look = ' '.join(aso.check({'keywords': 'splitwise,honey,dues'}, rivals)[2])
        self.assertIn('"Splitwise"', look)
        self.assertNotIn('Honeydue', look)
        self.assertIn('"过期啦"', ' '.join(aso.check({'keywords': '过期啦,囤货'}, rivals)[2]))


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
        apps = {'results': [{'trackName': 'Splitwise', 'userRatingCount': 30482, 'releaseDate': '2011-08-24T07:00:00Z',
                             'trackViewUrl': 'https://apps.apple.com/us/app/splitwise/id458023433?uo=4'}]}
        hints = plistlib.dumps({'hints': [{'term': 'Split Expenses'}]})
        with mock.patch.object(aso, 'get', side_effect=lambda url, headers=None: hints if 'MZSearchHints' in url else json.dumps(apps).encode()):
            code, out = run('rank', 'split expenses')
        self.assertEqual(code, 0)
        self.assertIn('1. Splitwise · 30,482 ratings · 2011-08-24', out)
        self.assertIn('suggested by the search box: yes', out)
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

    def test_a_missing_suggestion_list_is_unknown_not_no(self):
        def fake(url, headers=None):
            if 'MZSearchHints' in url:
                raise OSError('blocked')
            return b'{"results": []}'
        with mock.patch.object(aso, 'get', side_effect=fake):
            self.assertIn('suggested by the search box: could not be read', run('rank', 'rent')[1])


def page(title, sub, cat, rev, one='A note.', plays=()):
    return {'id': '1', 'title': title, 'sub': sub, 'cat': cat, 'rev': rev, 'one': one, 'plays': list(plays)}


PAGES = [
    page('Hotel Finder', 'Rooms tonight', 'Travel', 9000000, 'Speaks to people on a budget.', ['dollar-tag-hook']),
    page('Copilot: Track & Budget Money', 'Spending, investing, net worth', 'Finance', 943210),
    page('Pocket', 'Budgeting made simple', 'Finance', 1240000, 'The conversion essence in one line: ' + 'calm words ' * 30),
    page('Grit: Daily Habit Tracker', 'Goal & Routine Planner', 'Productivity', 113000),
    page('Tracking Habits', 'Streaks', 'Health & Fitness', 500000),
    page('Plant Care', 'Water reminders', 'Lifestyle', 80000),
]
PAGES_ZH = [page('Pocket', 'Budgeting made simple', '财务', 1240000, '它卖的不是记账，是安心。' * 20)]


class TestPeers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = os.path.join(tmp.name, 'cache')
        self.fail, self.asked = None, []

        def fake(url, headers=None):
            self.asked.append(url)
            if self.fail:
                raise self.fail
            return json.dumps({'apps': PAGES if '/en/' in url else PAGES_ZH}).encode()
        for name, value in (('CACHE', self.cache), ('get', fake)):
            patch = mock.patch.object(aso, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def titles(self, *argv):
        code, out = run('peers', *argv)
        self.assertEqual(code, 0)
        return [line.split(' · ')[2].split(' (')[0] for line in out.splitlines() if line[:1].isdigit() and '. $' in line]

    def age(self, hours, lang='en'):
        then = time.time() - hours * 3600
        os.utime(os.path.join(self.cache, 'aso_1000_slim_%s.json' % lang), (then, then))

    def test_relevance_comes_before_revenue(self):
        # the hotel earns most but only its note mentions a budget; the other two are equally close, so revenue decides
        self.assertEqual(self.titles('budget'), ['Pocket', 'Copilot: Track & Budget Money', 'Hotel Finder'])
        self.assertIn('3 matches, 2 with every word in the title or subtitle', run('peers', 'budget')[1])

    def test_an_exact_phrase_beats_the_same_words_apart(self):
        for argv in (['habit tracker'], ['habit', 'tracker']):
            self.assertEqual(self.titles(*argv)[:2], ['Grit: Daily Habit Tracker', 'Tracking Habits'])

    def test_word_forms_match_but_word_beginnings_do_not(self):
        self.assertEqual(self.titles('plans'), ['Grit: Daily Habit Tracker'])          # Planner, not Plant
        for a, b in (('tracker', 'tracking'), ('scanner', 'scan'), ('invoicing', 'invoice'), ('budgeting', 'budget')):
            self.assertEqual(aso.root(a), aso.root(b))

    def test_categories_and_tags_are_searched_and_filler_is_not(self):
        self.assertEqual(self.titles('finance'), ['Pocket', 'Copilot: Track & Budget Money'])
        self.assertEqual(self.titles('dollar'), ['Hotel Finder'])
        self.assertEqual(self.titles('plant for the'), ['Plant Care'])

    def test_category_filter_takes_any_case_and_part_of_the_name(self):
        self.assertEqual(self.titles('--category', 'FINANCE'), ['Pocket', 'Copilot: Track & Budget Money'])
        self.assertEqual(self.titles('--category', 'health'), ['Tracking Habits'])
        self.assertEqual(self.titles('budget', '--category', 'travel'), ['Hotel Finder'])
        self.assertEqual(self.titles('--category', 'finance', '--limit', '1'), ['Pocket'])

    def test_an_unknown_category_lists_the_real_ones(self):
        code, out = run('peers', '--category', 'Money')
        self.assertEqual(code, 0)
        self.assertIn('No category matches "Money"', out)
        self.assertIn('Finance 2 · Travel 1', out)

    def test_categories_are_listed_on_request_or_without_a_query(self):
        code, out = run('peers', '--categories')
        self.assertEqual((code, out), run('peers'))
        self.assertIn('Finance 2 · Travel 1', out)
        self.assertNotIn('Pocket', out)

    def test_a_row_is_short_and_shows_counts(self):
        out = run('peers', 'budgeting', '--limit', '1')[1]
        self.assertIn('Stringers library, 6 high-revenue US App Store pages · "budgeting" · 3 matches', out)
        self.assertIn('showing 1', out)
        self.assertIn('1. $1.2M/mo · Finance · Pocket (6/30) | Budgeting made simple (21/30)\n   calm words', out)
        self.assertLess(max(map(len, out.splitlines()[2:])), 120)
        self.assertEqual([aso.money(n) for n in (37098, 943210, 999600, 22497459)], ['$37K/mo', '$943K/mo', '$1.0M/mo', '$22.5M/mo'])

    def test_chinese_notes_are_searched_without_spaces(self):
        out = run('peers', '记账软件', '--lang', 'zh')[1]
        self.assertIn('财务 · Pocket (6/30)', out)
        self.assertLess(max(map(len, out.splitlines()[2:])), 70)
        self.assertEqual(self.asked, [aso.LIBRARY['zh']])

    def test_no_match_says_what_to_try(self):
        for term in ('zzqx', '???'):
            code, out = run('peers', term)
            self.assertEqual(code, 0)
            self.assertIn('0 matches. Titles and subtitles there are mostly English', out)
            self.assertIn('--categories', out)

    def test_the_library_is_kept_for_a_day(self):
        run('peers', 'budget')
        run('peers', 'habit')
        self.assertEqual(len(self.asked), 1)
        run('peers', 'budget', '--refresh')
        self.assertEqual(len(self.asked), 2)
        self.age(25)
        run('peers', 'budget')
        self.assertEqual(len(self.asked), 3)
        run('peers', 'budget')                                     # the download above renewed the copy
        self.assertEqual(len(self.asked), 3)

    def test_a_damaged_copy_is_downloaded_again(self):
        run('peers')
        with open(os.path.join(self.cache, 'aso_1000_slim_en.json'), 'w') as f:
            f.write('{"apps": [')
        self.assertEqual(self.titles('plant'), ['Plant Care'])
        self.assertEqual(len(self.asked), 2)

    def test_offline_uses_the_old_copy_and_says_so(self):
        run('peers')
        self.age(48)
        self.fail = OSError('offline')
        code, out = run('peers', 'plant')
        self.assertEqual(code, 0)
        self.assertIn('Note: could not refresh the library (offline); using the copy from ', out)
        self.assertIn('Plant Care', out)

    def test_offline_without_a_copy_fails(self):
        self.fail = OSError('offline')
        with self.assertRaises(SystemExit) as stop:
            run('peers', 'budget')
        self.assertIn('could not download https://stringers.io/en/aso/aso_1000_slim.json: offline', stop.exception.code)
        self.assertFalse(os.path.exists(self.cache))

    def test_a_folder_that_cannot_be_written_does_not_stop_the_search(self):
        with open(self.cache, 'w'):                                # a file where the folder should go
            pass
        self.assertEqual(self.titles('plant'), ['Plant Care'])


if __name__ == '__main__':
    unittest.main()
