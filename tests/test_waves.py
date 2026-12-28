"""Tests of /waves: tools/waves.md, scripts/waves.py and scripts/waves-report.py. Standard library only, no network, no quota."""
import contextlib
import html
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
import unittest.mock
import urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, 'skills', 'stringers')
ICON = 'https://play-lh.googleusercontent.com/icon'
os.environ['STRINGERS_NO_OPEN'] = '1'      # no test, and no script a test starts, opens a browser


def read(*path):
    with open(os.path.join(*path), encoding='utf-8') as f:
        return f.read()


def load_script(name):
    loader = importlib.machinery.SourceFileLoader(re.sub(r'\W', '_', name), os.path.join(SKILL, 'scripts', name))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def member(key, name, since, revenue=0, role='follower', capped=False, **more):
    return dict({'k': key, 'n': name, 'rel': since, 'rv': revenue, 'fl': int(capped), 'plat': '安卓' if key.startswith('play_') else 'iOS', 'role': role, 'removed': False}, **more)


ALL = {'all_ages': True, 'sort': 'score', 'min_score': 40, 'limit': 100, 'format': 'json', 'include_brief': True, 'lang': 'zh'}


def analysis(key, lang='zh'):
    """What the service has written about a niche."""
    return '开头 %s。第二句。\n\n中段。\n\n结论 %s。最后一句。' % (key, key) if lang == 'zh' else 'Opening of %s. Second.\n\nMiddle.\n\nVerdict on %s. Last.' % (key, key)


def niche(number, score=66, members=None, **more):
    """One row of list_waves, its figures counted from its members as the service does (today: 2026-12)."""
    n = number
    members = members or [member('play_com.w%d.lead' % n, 'Lead %d: The First' % n, '2025-01', 90000, 'leader'),
                          member('ios_%d1' % n, 'Follow %d' % n, '2025-06', 35000), member('ios_%d2' % n, 'Late %d' % n, '2026-11', 2000),
                          member('play_com.w%d.cap' % n, 'Capped %d' % n, '2026-12', 1400, capped=True)]
    late = [m for m in members if m['rel'] >= '2026-10']
    earning = [m for m in members if m['rv'] >= 1000 and not m['fl']]
    return dict({'k': members[0]['k'], 'n': members[0]['n'], 'name': '赛道 %d' % n, 'name_en': 'Niche %d' % n, 'dev': 'Dev', 'dir_name': '方向 %d' % (n % 3), 'rel': members[0]['rel'], 'span': 23, 'pos': '不是普通的工具，而是定位 %d。后一句。' % n,
                 'twist': '巧思 %d。' % n, 'wsc': score, 'wrs': '评估 %d。' % n, 'wrse': 'Review %d.' % n, 'all': len(members), 'ne': len(earning), 'nc': sum(m['fl'] and m['rv'] >= 1000 for m in members),
                 'r3': len(late), 'r3e': sum(m in earning for m in late), 'toprv': max((m['rv'] for m in earning), default=0), 'captop': max((m['rv'] for m in members if m['fl']), default=0),
                 'members': members, 'members_omitted': 0}, **more)


class Harness(unittest.TestCase):
    """The whole run against a made-up service and made-up stores."""

    def setUp(self):
        self.kit = load_script('waves.py')
        self.out = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.out)
        self.data = os.path.join(self.out, 'data')
        self.kit.birds.CACHE_DIR = os.path.join(self.out, 'cache')
        env = unittest.mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for name in self.kit.birds.stringers.KEY_ENV:
            os.environ.pop(name, None)
        os.environ['HOME'] = self.out                     # no key file of the person running the tests
        self.waves, self.calls, self.refuse, self.no_icon = [], [], None, ()
        self.kit.birds.download = self.fake_download

    def fake_download(self, url, timeout=0, payload=None, key=None, seen=None):
        if not payload:
            if url.startswith(self.kit.birds.PLAY):
                if any(k in url for k in self.no_icon):
                    raise OSError('blocked')
                return '<meta property="og:image" content="%s">' % ICON
            ids = self.kit.birds.urllib.parse.unquote_plus(re.search(r'[?&]id=([^&]+)', url).group(1)).split(',')
            return json.dumps({'results': [{'kind': 'software', 'trackId': int(i), 'trackName': i, 'artworkUrl512': 'https://is1-ssl.mzstatic.com/%s.png' % i} for i in ids]})
        args = payload['args']
        self.calls.append((url, payload['tool'], args, key))
        if self.refuse:
            raise urllib.error.HTTPError(url, self.refuse[0], 'no', None, io.BytesIO(self.refuse[1].encode('utf-8')))
        if not key:
            seen['x-trial-used'] = '%d/20' % len(self.calls)
        if payload['tool'] == 'get_briefs':
            keys = args['keys'].split(',')
            rows = [{'key': k, 'kind': args['kind'], 'title': 'Title of ' + k, 'score': 66, 'status': 'ok', 'brief': analysis(k, args['lang'])} if 'none' not in k
                    else {'key': k, 'kind': args['kind'], 'title': '', 'score': None, 'status': 'not_found', 'brief': ''} for k in keys]
            return json.dumps({'total': len(keys), 'not_read': 0, 'missing': [k for k in keys if 'none' in k], 'rows': rows})
        rows = [dict({'brief': analysis(w['k'], args['lang']), 'brief_status': 'ok'}, **w) for w in self.waves if w['wsc'] >= args['min_score']]
        end = args['offset'] + args['limit']
        return json.dumps({'asof': '2026-12-22', 'total': len(rows), 'offset': args['offset'], 'limit': args['limit'], 'has_more': end < len(rows), 'next_offset': end if end < len(rows) else None, 'items': rows[args['offset']:end]})

    def run_script(self, *args):
        out, err, code = io.StringIO(), io.StringIO(), 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['waves.py', *args]):
            try:
                self.kit.main()
            except SystemExit as exc:
                code = exc.code
        return out.getvalue(), err.getvalue(), code

    def read_all(self, waves=None):
        self.waves = waves or self.waves
        result = self.run_script('--all', '--out', self.data)
        self.assertEqual(result[2], 0, result[1])
        return result

    def raw(self):
        return json.loads(read(self.data, 'raw.json'))

    def niches(self):
        return [self.kit.niche(w) for w in self.raw()['items']]

    def save_key(self, text):
        folder = os.path.join(self.out, '.config', 'stringers')
        os.makedirs(folder)
        with open(os.path.join(folder, 'key'), 'w', encoding='utf-8') as f:
            f.write(text)


class TestScript(Harness):
    def test_all_joins_the_pages_and_loses_nothing(self):
        out, err, _ = self.read_all([niche(n, 90 - n // 5) for n in range(224)])
        self.assertEqual([c[1:3] for c in self.calls], [('list_waves', dict(ALL, offset=n)) for n in (0, 100, 200)])
        self.assertTrue(all(w['brief'] for w in self.niches()))
        self.assertEqual([w['key'] for w in self.niches()], [w['k'] for w in self.waves])
        text = ''.join(read(self.data, n) for n in os.listdir(self.data) if n.endswith('.txt'))
        for w in self.waves:
            self.assertEqual(text.count('[%s]' % w['k']), 1)
        for path in re.findall(r'^/.*waves-\d+\.txt$', out, re.M):
            self.assertTrue(os.path.exists(path))
        self.assertIn('niches scored 40 or more: 224 (60+: 155, 50-59: 50), with 896 apps in them, 224 with an analysis', out)

    def test_148_niches_with_their_analyses_are_two_calls(self):
        out, err, _ = self.read_all([niche(n, 80 - n // 4) for n in range(148)])
        self.assertEqual([(c[1], c[2]['offset'], c[2]['include_brief']) for c in self.calls], [('list_waves', 0, True), ('list_waves', 100, True)])
        self.assertIn('148 with an analysis', out)

    def test_a_second_run_costs_no_call_for_6_hours(self):
        self.read_all([niche(1)])
        self.read_all()
        self.assertEqual(len(self.calls), 1)
        path = os.path.join(self.data, 'raw.json')
        os.utime(path, (os.path.getmtime(path) - 7 * 3600,) * 2)
        self.read_all()
        self.assertEqual(len(self.calls), 2)

    def test_another_language_or_score_is_asked_anew(self):
        self.read_all([niche(1), niche(2, 30)])
        for extra, count in ((('--lang', 'en'), 2), (('--lang', 'en'), 2), (('--min-score', '30'), 3)):
            self.assertEqual(self.run_script('--all', '--out', self.data, *extra)[2], 0)
            self.assertEqual(len(self.calls), count)

    def test_a_shorter_run_leaves_nothing_of_a_longer_one(self):
        self.read_all([niche(1)])
        shutil.copy(os.path.join(self.data, 'waves-01.txt'), os.path.join(self.data, 'waves-09.txt'))
        self.read_all()
        self.assertEqual(sorted(os.listdir(self.data)), ['raw.json', 'waves-01.txt'])

    def test_without_a_key_the_trial_is_asked_and_its_counter_shown(self):
        _, err, _ = self.read_all([niche(1)])
        self.assertEqual([(c[0], c[3]) for c in self.calls], [('https://stringers.io/mcp/trial/call', None)])
        self.assertEqual(err, '[Stringers zero-login trial: 1/20 calls used today]\n')

    def test_a_key_in_the_environment_or_the_file_is_used(self):
        self.save_key('ak_' + 'f' * 32)
        self.read_all([niche(1)])
        os.environ['STRINGERS_API_KEY'] = 'ak_' + 'e' * 32
        os.remove(os.path.join(self.data, 'raw.json'))
        _, err, _ = self.read_all()
        self.assertEqual([c[3] for c in self.calls], ['ak_' + 'f' * 32, 'ak_' + 'e' * 32])
        self.assertNotIn('trial', self.calls[0][0] + err)

    def test_a_spent_trial_ends_with_code_3_and_the_way_to_a_key(self):
        self.refuse = (429, 'The trial is used up for today.')
        _, err, code = self.run_script('--all', '--out', self.data)
        self.assertEqual(code, 3)
        self.assertIn('waves.py: ', err)
        self.assertIn('The trial is used up for today.', err)
        self.assertIn('start.html#key', err)
        self.assertFalse(os.path.exists(self.data))

    def test_a_ceiling_is_never_revenue(self):
        self.read_all([niche(1)])
        players = {p['name']: p for p in self.niches()[0]['players']}
        self.assertEqual((players['Capped 1']['revenue'], players['Capped 1']['cap']), (None, 1400))
        self.assertEqual((players['Follow 1']['revenue'], players['Follow 1']['cap']), (35000, None))
        text = read(self.data, 'waves-01.txt')
        self.assertIn('2026-12 Capped 1 ≤$1.4K', text)
        self.assertIn('2025-06 Follow 1 $35K', text)

    def test_the_short_story_leaves_out_followers_nothing_is_known_about(self):
        self.read_all([niche(1, members=[member('ios_1', 'Lead', '2025-03', 0, 'leader'), member('ios_2', 'Blank', '', 0), member('ios_3', 'Newer', '2026-11', 9000)])])
        self.assertIn('entered: 2025-03 Lead ? (leader) > 2026-11 Newer $9K\n', read(self.data, 'waves-01.txt'))

    def test_players_stand_in_the_order_they_entered(self):
        self.read_all([niche(1, members=[member('ios_1', 'Lead', '2025-03', 5000, 'leader'), member('ios_2', 'Undated', '', 0), member('ios_3', 'Newer', '2026-11', 9000), member('ios_4', 'Older', '2025-05', 2000)])])
        self.assertEqual([p['name'] for p in self.niches()[0]['players']], ['Lead', 'Older', 'Newer', 'Undated'])

    def test_the_short_story_keeps_leader_strongest_and_newest(self):
        rows = [member('ios_1', 'Lead', '2025-01', 5000, 'leader')] + [member('ios_%d' % n, 'F%d' % n, '2025-%02d' % n, 1000 * n) for n in range(2, 11)]
        rows += [member('ios_50', 'Strong', '2025-07', 80000), member('ios_51', 'Newest', '2026-12', 1100)]
        self.read_all([niche(1, members=rows)])
        picked = [p['name'] for p in self.kit.core_players(self.niches()[0]['players'], 4, '2026-10')]
        self.assertEqual(len(picked), 4)
        self.assertEqual([n for n in picked if n in ('Lead', 'Strong', 'Newest')], ['Lead', 'Strong', 'Newest'])

    def test_the_close_look_at_twenty_niches_costs_no_call(self):
        self.read_all([niche(n) for n in range(1, 21)])
        keys = [w['k'] for w in self.waves]
        out, err, code = self.run_script('--deep', ','.join(keys), '--out', self.out)
        self.assertEqual((code, len(self.calls)), (0, 1), err)
        self.assertIn('20 niches, 20 with an analysis\n', out)
        text = read(self.data, 'deep-01.txt')
        for words in ('analysis:\n开头 play_com.w1.lead。第二句。\n中段。\n结论 play_com.w1.lead。最后一句。', '2025-06  Follow 1 $35K', '2026-12  Capped 1 ≤$1.4K', '2025-01  Lead 1 $90K (leader)'):
            self.assertIn(words, text)
        self.assertEqual(sorted(os.listdir(self.data)), ['deep-01.txt', 'raw.json', 'waves-01.txt'])

    def test_missing_analyses_are_fetched_in_one_call_and_kept(self):
        self.read_all([niche(1), niche(2, brief='', brief_status='pending'), niche(3, brief='', brief_status='pending')])
        for _ in range(2):
            out, err, code = self.run_script('--deep', 'play_com.w1.lead,play_com.w2.lead,play_com.w3.lead', '--out', self.out)
            self.assertEqual(code, 0, err)
            self.assertIn('3 niches, 3 with an analysis\n', out)
        self.assertEqual([c[1:3] for c in self.calls[1:]], [('get_briefs', {'keys': 'play_com.w2.lead,play_com.w3.lead', 'kind': 'wave', 'lang': 'zh', 'format': 'json'})])
        self.assertTrue(all(w['brief'] for w in self.niches()))

    def test_more_than_twenty_niches_are_refused_before_any_call(self):
        self.read_all([niche(n) for n in range(1, 22)])
        _, err, code = self.run_script('--deep', ','.join(w['k'] for w in self.waves), '--out', self.out)
        self.assertEqual((code, len(self.calls)), (2, 1))
        self.assertIn('1 to 20', err)

    def test_english_is_asked_for_and_followed(self):
        self.read_all([niche(1)])
        self.assertEqual(self.run_script('--all', '--lang', 'en', '--out', self.data)[2], 0)
        self.assertEqual([c[2]['lang'] for c in self.calls], ['zh', 'en'])
        self.assertIn('review: Review 1.', read(self.data, 'waves-01.txt'))
        self.assertEqual(self.run_script('--deep', 'play_com.w1.lead', '--out', self.out)[2], 0)
        self.assertIn('Verdict on play_com.w1.lead.', read(self.data, 'deep-01.txt'))
        _, err, code = self.run_script('--deep', 'play_com.w1.lead', '--lang', 'zh', '--out', self.out)
        self.assertEqual((code, len(self.calls)), (2, 2))
        self.assertIn('--all --lang zh', err)

    def test_a_niche_without_an_analysis_still_shows_its_players(self):
        self.read_all([niche(1, members=[member('play_none.x', 'Quiet', '2025-02', 3000, 'leader'), member('ios_9', 'Second', '2025-04', 2000)], brief='', brief_status='not_found'), niche(2)])
        out, err, code = self.run_script('--deep', 'play_none.x,play_com.w2.lead', '--out', self.out)
        self.assertEqual(code, 0, err)
        self.assertIn('2 niches, 1 with an analysis, none yet for: play_none.x', out)
        text = read(self.data, 'deep-01.txt')
        for words in ('analysis: none for this niche yet', 'review: 评估 1。', '2025-04  Second $2K', '结论 play_com.w2.lead。'):
            self.assertIn(words, text)

    def test_the_timeline_names_who_earns_and_who_is_new_and_counts_the_rest(self):
        self.read_all([niche(1, members=[member('ios_1', 'Lead', '2025-01', 500, 'leader'), member('ios_2', 'Small', '2025-03', 200), member('ios_3', 'Old cap', '2025-03', 9000, capped=True),
                                         member('ios_4', 'Earner', '2025-03', 4000), member('ios_5', 'New small', '2026-11', 50), member('ios_6', 'New cap', '2026-11', 7000, capped=True)])])
        self.run_script('--deep', 'ios_1', '--out', self.out)
        self.assertEqual(read(self.data, 'deep-01.txt').split('players by month of entry:\n')[1],
                         '2025-01  Lead $500 (leader)\n2025-03  Earner $4K\n2026-11  New small $50 · New cap ≤$7K\nand 2 more, none confirmed earning\n')

    def test_a_spent_trial_in_the_close_look_is_code_3_too(self):
        self.read_all([niche(1, brief='', brief_status='pending')])
        self.refuse = (429, 'The trial is used up for today.')
        _, err, code = self.run_script('--deep', 'play_com.w1.lead', '--out', self.out)
        self.assertEqual(code, 3)
        self.assertIn('start.html#key', err)
        self.assertFalse(os.path.exists(os.path.join(self.data, 'deep-01.txt')))

    def test_a_name_never_carries_the_separator_of_the_timeline(self):
        self.assertEqual([self.kit.named({'name': n, 'revenue': 2000, 'cap': None, 'role': 'follower'}, 24) for n in ('Pet · Wattie', 'Quit: Now', ': x')], ['Pet $2K', 'Quit $2K', ': x $2K'])

    def test_amounts_are_short(self):
        self.assertEqual([self.kit.money(v) for v in (0, 842, 1000, 1449, 9949, 9950, 35000, 999499, 999500, 3468699)], ['$0', '$842', '$1K', '$1.4K', '$9.9K', '$10K', '$35K', '$999K', '$1M', '$3.5M'])

    def test_a_missing_icon_does_not_stop_the_run(self):
        self.no_icon = ('com.w1.lead',)
        self.read_all([niche(1), niche(2)])
        icons = self.raw()['icons']
        self.assertEqual((icons.get('play_com.w1.lead'), icons['play_com.w2.lead'], icons['ios_11']), (None, ICON, 'https://is1-ssl.mzstatic.com/11.png'))

    def test_the_cards_show_leader_strongest_and_newest_that_earn(self):
        rows = [member('ios_1', 'Lead', '2025-01', 5000, 'leader')] + [member('ios_%d' % n, 'F%d' % n, '2025-%02d' % n, 1000 * n) for n in range(2, 11)]
        rows += [member('ios_50', 'Capped', '2026-12', 9000, capped=True), member('ios_51', 'Newest', '2026-11', 1100), member('ios_52', 'Small', '2026-12', 300)]
        self.read_all([niche(1, members=rows)])
        players = self.niches()[0]['players']
        self.assertEqual([p['name'] for p in self.kit.faces(players, 5)], ['Lead', 'F8', 'F9', 'F10', 'Newest'])
        self.assertEqual([p['name'] for p in self.kit.faces(players, 4)], ['Lead', 'F9', 'F10', 'Newest'])
        self.assertEqual(self.kit.faces([p for p in players if p['name'] in ('Capped', 'Small')], 4), [])

    def test_bad_input_is_code_2(self):
        self.assertEqual(self.run_script('--deep', 'ios_1', '--out', self.out)[2], 2)                   # nothing read yet
        self.read_all([niche(1)])
        for args in ((), ('--all',), ('--deep', 'ios_404', '--out', self.out), ('--deep', '', '--out', self.out), ('--all', '--deep', 'ios_1', '--out', self.out)):
            with self.subTest(args=args):
                self.assertEqual(self.run_script(*args)[2], 2)
        self.assertEqual(len(self.calls), 1)


class TestReport(Harness):
    def setUp(self):
        super().setUp()
        self.report = load_script('waves-report.py')

    def board(self, count=148, top=15, lang='zh', **more):
        """The page for a made-up list of niches."""
        self.waves = [niche(n, 90 - n * 50 // max(count, 50)) for n in range(1, count + 1)]
        self.assertEqual(self.run_script('--all', '--lang', lang, '--out', self.data)[2], 0)
        picks = {'lang': lang, 'title': 'Board', 'you': ['one', 'two'], 'summary': 'Sum.', 'top': [{k: '%s of %s' % (k, w['k']) if k != 'id' else w['k'] for k in ('id', 'hook', 'why')} for w in self.waves[:top]]}
        return self.build(dict(picks, **more))

    def build(self, picks, *flags):
        with open(os.path.join(self.out, 'picks.json'), 'w', encoding='utf-8') as f:
            json.dump(picks, f)
        out, err = io.StringIO(), io.StringIO()
        self.code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['waves-report.py', self.out, *flags]):
            try:
                self.report.main()
            except SystemExit as exc:
                self.code = exc.code
        self.said = out.getvalue() + err.getvalue()
        return read(self.out, 'report.html') if not self.code else ''

    def cards(self, page):
        found = [m.group(0) for m in re.finditer(r'<article class="app.*?</article>', page, re.S)]
        return [c for c in found if 'mini-app' not in c[:40]], [c for c in found if 'mini-app' in c[:40]]

    def test_says_where_the_page_is_and_whether_it_was_opened(self):
        self.board(count=3, top=1)
        end = 'report.html: %s\nopened: %%s\n' % os.path.join(self.out, 'report.html')
        self.assertTrue(self.said.endswith(end % 'no'), self.said)
        with open(os.path.join(self.out, 'picks.json'), encoding='utf-8') as f:
            picks = json.load(f)
        with unittest.mock.patch.object(self.report.base, 'open_page', return_value=True) as opener:
            self.build(picks)
            self.assertTrue(self.said.endswith(end % 'yes'), self.said)
            opener.assert_called_once_with(os.path.join(self.out, 'report.html'))
            self.build(picks, '--no-open')
            self.assertTrue(self.said.endswith(end % 'no'), self.said)
            opener.assert_called_once()
        self.build(picks, '--other')
        self.assertEqual(self.code, 2)
        self.assertIn('usage: waves-report.py DIR [--no-open]', self.said)

    def test_all_148_are_on_the_page_from_the_start(self):
        page = self.board()
        top, rest = self.cards(page)
        self.assertEqual((len(top), len(rest)), (15, 133))
        self.assertEqual(sorted(re.findall(r'<article[^>]* id="wave-([^"]+)"', page)), sorted(w['k'] for w in self.waves))
        self.assertIn('148 niches, 15 recommended and 133 below them', self.said)
        for gone in ('再看 ', '还剩', 'id="more"', '.late', '任务书', 'STEP'):
            self.assertNotIn(gone, page)
        self.assertEqual(page.count('<img '), page.count('loading="lazy"'))
        self.assertEqual(len(self.calls), 2)

    def test_what_rest_forgot_comes_after_it_by_score(self):
        page = self.board(count=6, top=1, rest=['play_com.w5.lead', 'play_com.w3.lead'])
        self.assertEqual(re.findall(r'<article[^>]* id="wave-play_com\.w(\d)\.lead"', page), ['1', '5', '3', '2', '4', '6'])
        self.assertIn('3 of them were not in picks.json', self.said)

    def test_a_top_card_has_figures_players_analysis_and_one_reason(self):
        card = self.cards(self.board(count=3, top=1))[0][0]
        self.assertIn('确认赚钱 <b>3/4</b> 家</span><span>近 3 月新进 2（<em>1 家赚</em>）</span><span>最高 <b>$90K</b></span><span>23 个月', card)
        self.assertEqual(re.findall(r'<bdi>([^<]+)</bdi></b><span>([^<]+)</span><small>([^<]+)</small>', card), [('Lead 1', '$90K', '2025-01'), ('Follow 1', '$35K', '2025-06'), ('Late 1', '$2K', '2026-11')])
        key = 'play_com.w1.lead'
        self.assertIn('<h4>赛道深度速读</h4><div class="br"><p><span class="ld">开头 %s。</span>第二句。</p><p>中段。</p><p><span class="ld">结论 %s。</span>最后一句。</p></div>' % (key, key), card)
        self.assertTrue(card.endswith('<div class="me"><h4>为什么推荐给你</h4><p>why of %s</p></div></article>' % key))
        for gone in ('为什么适合你', '从哪里切入', '第一步怎么试', 'class="w', 'class="ws"'):
            self.assertNotIn(gone, card)

    def test_an_ordinary_card_is_the_same_without_the_reason(self):
        card = self.cards(self.board(count=3, top=1))[1][0]
        for words in ('<p>定位 2</p>', 'data-tier="60"', '<span class="ld">开头 play_com.w2.lead。</span>', '<b>3/4</b>', 'Late 2', '方向 2', '#2'):
            self.assertIn(words, card)
        self.assertNotIn('为什么推荐给你', card)
        self.assertNotIn('class="me"', card)

    def test_an_analysis_is_shown_word_for_word(self):
        prose = self.report.prose
        self.assertEqual(prose('**标题**\n\n有人问“是吗？”，然后走了。第二句。\n\n中段 **重点**。', 'zh'), '<p class="ti"><b>标题</b></p><p><span class="ld">有人问“是吗？”，然后走了。</span>第二句。</p><p><span class="ld">中段 重点。</span></p>')
        self.assertEqual(prose('The U.S. App Store pays $9.99 a month. Next.', 'en'), '<p><span class="ld">The U.S. App Store pays $9.99 a month.</span> Next.</p>')
        self.assertEqual(prose('没有句号', 'zh'), '<p>没有句号</p>')
        self.assertEqual(prose('After they say *that*', 'en'), '<p>After they say that</p>')

    def test_every_card_has_the_two_buttons(self):
        for card in sum(self.cards(self.board(count=30, top=3)), []):
            key = re.search(r'id="wave-([^"]+)"', card).group(1)
            acts = re.search(r'<div class="acts">(.*?)</div>', card, re.S).group(1)
            self.assertEqual(re.findall(r'<(a|button) ', acts), ['a', 'button'])
            for words in ('href="https://stringers.io/appdb/#wave/%s"' % key, 'data-wave="%s"' % key, 'Stringers 详情', '复制给 Agent', '已复制'):
                self.assertIn(words, acts)

    def test_icons_come_from_the_stores_only_and_a_missing_one_is_a_letter(self):
        self.no_icon = ('com.w1.lead',)
        page = self.board(count=3, top=1)
        self.assertEqual({re.match(r'https://[^/]+', u).group() for u in re.findall(r'<img src="([^"]+)"', page)}, {'https://play-lh.googleusercontent.com', 'https://is1-ssl.mzstatic.com'})
        self.assertIn('<span class="ico bad" data-t="L"></span>', self.cards(page)[0][0])
        self.assertNotIn('appdb2/icon', page)

    def test_the_request_the_search_and_the_tiers(self):
        page = self.board(count=30, top=3)
        self.assertIn('我从跟进赚钱赛道看板看到「%s」(%k)，帮我深入研究一下这条赛道（领头和赚钱跟进者怎么起量、怎么收钱、还有什么切口和风险，结合我的情况看值不值得跟）。', page)
        bars = re.findall(r'<div class="flt">.*?</div><span class="cnt"', page, re.S)
        self.assertEqual([re.findall(r'data-tier="(\d+)"[^>]*>([^<]+)<', b) for b in bars], [[('0', '全部 27'), ('60', '60+ 高分 27')], [('0', '全部 30'), ('60', '60+ 高分 30')]])
        for words in ('type="search"', '一眼总览表', 'data-jump="top"', 'data-jump="rest"'):
            self.assertIn(words, page)
        self.assertIn('Capped 5', re.search(r'id="wave-play_com.w5.lead"[^>]* data-more="([^"]+)"', page).group(1))          # every player can be searched for

    def test_the_tiers_have_the_colours_of_the_site(self):
        self.read_all([niche(n, score) for n, score in enumerate((74, 60, 59, 50, 49, 40), 1)])
        page = self.build({'title': 'T', 'summary': 'S', 'top': [{'id': 'play_com.w1.lead', 'hook': 'h', 'why': 'w'}]})
        self.assertEqual(re.findall(r'<span class="tag (pt|t50|t40)"[^>]*>(\d+) 分<', page), [('pt', '74'), ('pt', '60'), ('t50', '59'), ('t50', '50'), ('t40', '49'), ('t40', '40')])
        self.assertEqual(re.findall(r'data-tier="(\d+)"[^>]*>([^<]+)<', page)[:4], [('0', '全部 5'), ('60', '60+ 高分 1'), ('50', '50–59 精选 2'), ('40', '40–49 可看 2')])

    def test_the_english_board_is_english(self):
        page = self.board(count=5, top=2, lang='en')
        text = re.sub(r'<(style|script)\b.*?</\1>', '', page, flags=re.S)
        self.assertEqual(re.findall(r'[\u3400-\u9fff]+', text), [])
        for words in ('<html lang="en">', '>Niche 1<', '<p>Review 3.</p>', 'Copy for Agent', 'Why for you', '<span class="ld">Opening of play_com.w3.lead.</span> Second.', 'I spotted “%s” (%k) on the proven niche board.'):
            self.assertIn(words, page)

    def test_the_language_of_the_board_is_that_of_the_analyses(self):
        self.board(count=2, top=1)
        self.build({'lang': 'en', 'title': 'T', 'summary': 'S', 'top': [{'id': 'play_com.w1.lead', 'hook': 'h', 'why': 'w'}]})
        self.assertEqual(self.code, 2)
        self.assertIn('run waves.py --all --lang en', self.said)

    def test_other_peoples_text_cannot_become_markup(self):
        evil = '</script><img src=x onerror=alert(1)>"\''
        self.read_all([niche(1, name=evil, n=evil, pos=evil, wrs=evil, dir_name=evil, brief=evil + '\n\n' + evil), niche(2, name=evil, pos=evil, wrs=evil, dir_name=evil, brief='', brief_status='none',
                       members=[member('ios_1', evil, '2025-01', 5000, 'leader'), member('javascript:alert(1)', evil, '2025-02', 3000)])])
        page = self.build({'lang': 'zh', 'title': evil, 'you': [evil], 'summary': evil, 'top': [{'id': 'play_com.w1.lead', 'hook': evil, 'why': evil}], 'rest': ['ios_1']})
        self.assertEqual(self.code, 0, self.said)
        self.assertNotIn('<img src=x', page)
        self.assertNotIn('href="javascript', page)
        self.assertNotIn('#app/javascript', page)
        self.assertIn(html.escape(evil)[:20], page)
        data = re.search(r'<script[^>]*id="board-data"[^>]*>(.*?)</script>', page, re.S).group(1)
        self.assertEqual(json.loads(data)['names']['ios_1'], evil)

    def test_names_what_is_missing(self):
        self.board(count=3, top=1)
        self.build({'title': 'T', 'summary': '', 'top': [{'id': 'play_com.w2.lead', 'hook': 'h'}, {'id': 'ios_404'}], 'rest': ['ios_405']})
        self.assertEqual(self.code, 2)
        for words in ('summary: missing text', 'top 1: "why" is missing', 'top 2: id ios_404 is not in raw.json', 'rest 1: ios_405'):
            self.assertIn(words, self.said)


class TestToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(SKILL, 'tools', 'waves.md')

    def test_short_sheet_with_four_steps(self):
        self.assertTrue(35 <= len(self.text.splitlines()) <= 40)
        self.assertEqual(re.findall(r'^## (\d)\.', self.text, re.M), ['1', '2', '3', '4'])

    def test_quality_and_timeline_lead_and_fit_only_helps(self):
        for words in ('correct it with the timeline', 'not the main one', 'never lifts a weak niche over a strong one', 'Nothing is hidden'):
            self.assertIn(words, self.text)

    def test_numbers_and_names_match_the_scripts(self):
        kit, report = load_script('waves.py'), load_script('waves-report.py')
        self.assertIn('scored %d or more' % kit.MIN_SCORE, self.text)
        self.assertIn('best 15–%d' % kit.MAX_DEEP, self.text)
        self.assertIn('%d+ is high, %d–59 selected' % (report.HIGH, report.GOOD), self.text)
        example = json.loads(re.search(r'```json\n(.*?)```', self.text, re.S).group(1))
        self.assertEqual(tuple(example['top'][0]), report.FIELDS)
        self.assertEqual(list(example), ['lang', 'title', 'you', 'summary', 'top', 'rest'])
        self.assertTrue(all(isinstance(k, str) for k in example['rest']))
        for words in ('复制给 Agent', 'Copy for Agent', '跟进赚钱赛道', 'exit code 3'):
            self.assertIn(words, self.text)

    def test_the_reason_is_one_natural_paragraph(self):
        for words in ('one natural paragraph', 'No numbered parts', 'about 2 API calls', 'at no further call'):
            self.assertIn(words, self.text)
        for gone in ('three columns', 'catalog.json', 'facts.json', '"worth"', '"what"'):
            self.assertNotIn(gone, self.text)

    def test_the_board_is_the_delivery_and_the_reply_is_free(self):
        reply = self.text[self.text.index('The board (`report.html`) is the real deliverable'):]
        for words in ('`opened: yes|no`', 'full path', 'what is worth looking at first', 'drawing them into the board rather than replacing it', '复制给 Agent / Copy for Agent'):
            self.assertIn(words, reply)
        for gone in ('3–5 lines', 'First line, in bold', 'a few words each'):          # context and goal, no template for the reply
            self.assertNotIn(gone, reply)

    def test_routed_as_proven_niches(self):
        self.assertIn('[/waves](tools/waves.md) proven niches where followers also earn', read(SKILL, 'SKILL.md'))


if __name__ == '__main__':
    unittest.main()
