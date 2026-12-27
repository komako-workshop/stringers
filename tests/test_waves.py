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


def niche(number, score=66, members=None, **more):
    """One row of list_waves, its figures counted from its members as the service does (today: 2026-12)."""
    n = number
    members = members or [member('play_com.w%d.lead' % n, 'Lead %d: The First' % n, '2025-01', 90000, 'leader'),
                          member('ios_%d1' % n, 'Follow %d' % n, '2025-06', 35000), member('ios_%d2' % n, 'Late %d' % n, '2026-11', 2000),
                          member('play_com.w%d.cap' % n, 'Capped %d' % n, '2026-12', 1400, capped=True)]
    late = [m for m in members if m['rel'] >= '2026-10']
    earning = [m for m in members if m['rv'] >= 1000 and not m['fl']]
    months = sorted({m['rel'] for m in members if m['rel']})
    return dict({'k': members[0]['k'], 'n': members[0]['n'], 'name': '赛道 %d' % n, 'dev': 'Dev', 'dir_name': '方向 %d' % (n % 3), 'rel': members[0]['rel'], 'span': 23, 'pos': '定位 %d。' % n,
                 'twist': '巧思 %d。' % n, 'wsc': score, 'wrs': '评估 %d。' % n, 'wrse': 'Review %d.' % n, 'all': len(members), 'ne': len(earning), 'nc': sum(m['fl'] and m['rv'] >= 1000 for m in members),
                 'r3': len(late), 'r3e': sum(m in earning for m in late), 'toprv': max((m['rv'] for m in earning), default=0), 'captop': max((m['rv'] for m in members if m['fl']), default=0),
                 'months': [[x, sum(m['rel'] == x for m in members), sum(m['rel'] == x for m in earning)] for x in months], 'members': members, 'members_omitted': 0}, **more)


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
            rows = [{'key': k, 'kind': args['kind'], 'title': 'Title of ' + k, 'score': 66, 'status': 'ok', 'brief': '**Verdict %s of %s.**\n\nSecond part.' % (args['lang'], k)} if 'none' not in k
                    else {'key': k, 'kind': args['kind'], 'title': '', 'score': None, 'status': 'not_found', 'brief': ''} for k in keys]
            return json.dumps({'total': len(keys), 'not_read': 0, 'missing': [k for k in keys if 'none' in k], 'rows': rows})
        rows = [w for w in self.waves if w['wsc'] >= args['min_score']]
        end = args['offset'] + args['limit']
        return json.dumps({'asof': '2026-12-22', 'total': len(rows), 'offset': args['offset'], 'limit': args['limit'], 'has_more': end < len(rows), 'items': rows[args['offset']:end]})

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

    def catalog(self):
        return json.loads(read(self.data, 'catalog.json'))

    def save_key(self, text):
        folder = os.path.join(self.out, '.config', 'stringers')
        os.makedirs(folder)
        with open(os.path.join(folder, 'key'), 'w', encoding='utf-8') as f:
            f.write(text)


class TestScript(Harness):
    def test_all_joins_the_pages_and_loses_nothing(self):
        out, err, _ = self.read_all([niche(n, 90 - n // 5) for n in range(224)])
        self.assertEqual([c[1:3] for c in self.calls], [('list_waves', {'all_ages': True, 'sort': 'score', 'min_score': 40, 'limit': 100, 'offset': n, 'format': 'json'}) for n in (0, 100, 200)])
        self.assertEqual([w['key'] for w in self.catalog()['items']], [w['k'] for w in self.waves])
        text = ''.join(read(self.data, n) for n in os.listdir(self.data) if n.endswith('.txt'))
        for w in self.waves:
            self.assertEqual(text.count('[%s]' % w['k']), 1)
        for path in re.findall(r'^/.*waves-\d+\.txt$', out, re.M):
            self.assertTrue(os.path.exists(path))
        self.assertIn('niches scored 40 or more: 224 (60+: 155, 50-59: 50), with 896 apps', out)

    def test_a_second_run_costs_no_call(self):
        self.read_all([niche(1)])
        self.read_all()
        self.assertEqual(len(self.calls), 1)

    def test_a_shorter_run_leaves_nothing_of_a_longer_one(self):
        self.read_all([niche(1)])
        shutil.copy(os.path.join(self.data, 'waves-01.txt'), os.path.join(self.data, 'waves-09.txt'))
        self.read_all()
        self.assertEqual(sorted(os.listdir(self.data)), ['catalog.json', 'waves-01.txt'])

    def test_without_a_key_the_trial_is_asked_and_its_counter_shown(self):
        _, err, _ = self.read_all([niche(1)])
        self.assertEqual([(c[0], c[3]) for c in self.calls], [('https://stringers.io/mcp/trial/call', None)])
        self.assertEqual(err, '[Stringers zero-login trial: 1/20 calls used today]\n')

    def test_a_key_in_the_environment_or_the_file_is_used(self):
        self.save_key('ak_' + 'f' * 32)
        self.read_all([niche(1)])
        os.environ['STRINGERS_API_KEY'] = 'ak_' + 'e' * 32
        shutil.rmtree(self.kit.birds.CACHE_DIR)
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
        players = {p['name']: p for p in self.catalog()['items'][0]['players']}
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
        self.assertEqual([p['name'] for p in self.catalog()['items'][0]['players']], ['Lead', 'Older', 'Newer', 'Undated'])

    def test_the_short_story_keeps_leader_strongest_and_newest(self):
        rows = [member('ios_1', 'Lead', '2025-01', 5000, 'leader')] + [member('ios_%d' % n, 'F%d' % n, '2025-%02d' % n, 1000 * n) for n in range(2, 11)]
        rows += [member('ios_50', 'Strong', '2025-07', 80000), member('ios_51', 'Newest', '2026-12', 1100)]
        self.read_all([niche(1, members=rows)])
        picked = [p['name'] for p in self.kit.core_players(self.catalog()['items'][0]['players'], 4, '2026-10')]
        self.assertEqual(len(picked), 4)
        self.assertEqual([n for n in picked if n in ('Lead', 'Strong', 'Newest')], ['Lead', 'Strong', 'Newest'])

    def test_twenty_niches_are_one_call_for_their_analyses(self):
        self.read_all([niche(n) for n in range(1, 21)])
        keys = [w['k'] for w in self.waves]
        out, err, code = self.run_script('--deep', ','.join(keys), '--out', self.out)
        self.assertEqual(code, 0, err)
        self.assertEqual([c[1:3] for c in self.calls[1:]], [('get_briefs', {'keys': ','.join(keys), 'kind': 'wave', 'lang': 'zh', 'format': 'json'})])
        facts = json.loads(read(self.out, 'facts.json'))
        self.assertEqual(list(facts['waves']), keys)
        self.assertEqual(facts['waves'][keys[0]]['icon'], ICON)
        self.assertIn('Verdict zh of ' + keys[0], facts['waves'][keys[0]]['brief'])
        text = read(self.data, 'deep-01.txt')
        for words in ('analysis: Title of play_com.w1.lead\nVerdict zh of play_com.w1.lead.\nSecond part.', '2025-06  Follow 1 $35K', '2026-12  Capped 1 ≤$1.4K', '2025-01  Lead 1 $90K (leader)'):
            self.assertIn(words, text)
        self.run_script('--deep', ','.join(keys), '--out', self.out)
        self.assertEqual(len(self.calls), 2)                                        # kept: the same question costs nothing

    def test_more_than_twenty_niches_are_refused_before_any_call(self):
        self.read_all([niche(n) for n in range(1, 22)])
        _, err, code = self.run_script('--deep', ','.join(w['k'] for w in self.waves), '--out', self.out)
        self.assertEqual((code, len(self.calls)), (2, 1))
        self.assertIn('1 to 20', err)

    def test_english_is_asked_for_and_kept_apart(self):
        self.read_all([niche(1)])
        for lang in ('zh', 'en'):
            self.assertEqual(self.run_script('--deep', 'play_com.w1.lead', '--lang', lang, '--out', self.out)[2], 0)
            self.assertIn('Verdict %s of' % lang, read(self.data, 'deep-01.txt'))
        self.assertEqual([c[2]['lang'] for c in self.calls[1:]], ['zh', 'en'])
        self.run_script('--all', '--lang', 'en', '--out', self.data)
        self.assertIn('review: Review 1.', read(self.data, 'waves-01.txt'))

    def test_a_niche_without_an_analysis_still_shows_its_players(self):
        self.read_all([niche(1, members=[member('play_none.x', 'Quiet', '2025-02', 3000, 'leader'), member('ios_9', 'Second', '2025-04', 2000)]), niche(2)])
        out, err, code = self.run_script('--deep', 'play_none.x,play_com.w2.lead', '--out', self.out)
        self.assertEqual(code, 0, err)
        self.assertIn('2 niches, 1 with an analysis, none yet for: play_none.x', out)
        text = read(self.data, 'deep-01.txt')
        for words in ('none for this niche yet (not_found)', 'review: 评估 1。', '2025-04  Second $2K', 'Verdict zh of play_com.w2.lead.'):
            self.assertIn(words, text)
        self.assertEqual(json.loads(read(self.out, 'facts.json'))['waves']['play_none.x']['brief'], '')

    def test_the_timeline_names_who_earns_and_who_is_new_and_counts_the_rest(self):
        self.read_all([niche(1, members=[member('ios_1', 'Lead', '2025-01', 500, 'leader'), member('ios_2', 'Small', '2025-03', 200), member('ios_3', 'Old cap', '2025-03', 9000, capped=True),
                                         member('ios_4', 'Earner', '2025-03', 4000), member('ios_5', 'New small', '2026-11', 50), member('ios_6', 'New cap', '2026-11', 7000, capped=True)])])
        self.run_script('--deep', 'ios_1', '--out', self.out)
        self.assertEqual(read(self.data, 'deep-01.txt').split('players by month of entry:\n')[1],
                         '2025-01  Lead $500 (leader)\n2025-03  Earner $4K\n2026-11  New small $50 · New cap ≤$7K\nand 2 more, none confirmed earning\n')

    def test_a_spent_trial_in_the_close_look_is_code_3_too(self):
        self.read_all([niche(1)])
        self.refuse = (429, 'The trial is used up for today.')
        _, err, code = self.run_script('--deep', 'play_com.w1.lead', '--out', self.out)
        self.assertEqual(code, 3)
        self.assertIn('start.html#key', err)
        self.assertFalse(os.path.exists(os.path.join(self.out, 'facts.json')))

    def test_a_name_never_carries_the_separator_of_the_timeline(self):
        self.assertEqual([self.kit.named({'name': n, 'revenue': 2000, 'cap': None, 'role': 'follower'}, 24) for n in ('Pet · Wattie', 'Quit: Now', ': x')], ['Pet $2K', 'Quit $2K', ': x $2K'])

    def test_amounts_are_short(self):
        self.assertEqual([self.kit.money(v) for v in (0, 842, 1000, 1449, 9949, 9950, 35000, 999499, 999500, 3468699)], ['$0', '$842', '$1K', '$1.4K', '$9.9K', '$10K', '$35K', '$999K', '$1M', '$3.5M'])

    def test_a_missing_icon_does_not_stop_the_run(self):
        self.no_icon = ('com.w1.lead',)
        self.read_all([niche(1), niche(2)])
        self.assertEqual([w['icon'] for w in self.catalog()['items']], [None, ICON])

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

    def board(self, count=224, top=15, lang='zh', **more):
        """The page for a made-up catalog."""
        self.read_all([niche(n, 90 - n * 50 // max(count, 50)) for n in range(1, count + 1)])
        keys = [w['k'] for w in self.waves]
        self.run_script('--deep', ','.join(keys[:top]), '--out', self.out)
        picks = {'lang': lang, 'title': 'Board', 'you': ['one', 'two'], 'summary': 'Sum.', 'top': [
            dict({k: '%s of %s' % (k, i) for k in ('hook', 'what', 'worth', 'why')}, id=i, **({'name': 'Name of ' + i} if lang == 'en' else {})) for i in keys[:top]]}
        return self.build(dict(picks, **more))

    def build(self, picks):
        with open(os.path.join(self.out, 'picks.json'), 'w', encoding='utf-8') as f:
            json.dump(picks, f)
        out, err = io.StringIO(), io.StringIO()
        self.code = 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['waves-report.py', self.out]):
            try:
                self.report.main()
            except SystemExit as exc:
                self.code = exc.code
        self.said = out.getvalue() + err.getvalue()
        return read(self.out, 'report.html') if not self.code else ''

    def cards(self, page):
        found = re.findall(r'<article class="app( mini-app)?"[^>]* data-id="([^"]+)".*?</article>', page, re.S)
        whole = [m.group(0) for m in re.finditer(r'<article class="app.*?</article>', page, re.S)]
        return [w for w, f in zip(whole, found) if not f[0]], [w for w, f in zip(whole, found) if f[0]]

    def test_top_15_and_the_other_209_are_all_there(self):
        page = self.board()
        top, rest = self.cards(page)
        self.assertEqual((len(top), len(rest)), (15, 209))
        self.assertEqual(sorted(re.findall(r'<article[^>]* data-id="([^"]+)"', page)), sorted(w['k'] for w in self.waves))
        self.assertIn('224 niches, 15 recommended and 209 below them', self.said)

    def test_what_rest_forgot_comes_after_it_by_score(self):
        page = self.board(count=6, top=1, rest=[{'id': 'play_com.w5.lead', 'note': 'First of the rest'}, 'play_com.w3.lead'])
        self.assertEqual(re.findall(r'<article[^>]* data-id="play_com\.w(\d)\.lead"', page), ['1', '5', '3', '2', '4', '6'])
        self.assertIn('First of the rest', page)

    def test_a_top_card_has_the_timeline_and_three_columns(self):
        card = self.cards(self.board(count=3, top=1))[0][0]
        times = re.findall(r'<li class="(\w+)"><span class="m">([\d-]+)(?:<em[^>]*>([^<]+)</em>)?</span><a class="n"[^>]*><bdi>([^<]+)</bdi></a><b class="sum">([^<]+)</b>', card)
        self.assertEqual(times, [('on', '2025-01', '领头', 'Lead 1', '$90K'), ('on', '2025-06', '最强跟进', 'Follow 1', '$35K'), ('on', '2026-11', '近 3 月新人', 'Late 1', '$2K'), ('cap', '2026-12', '近 3 月新人', 'Capped 1', '≤$1.4K')])
        self.assertEqual(re.findall(r'<div( class="me")?><h4>([^<]+)</h4>', card), [('', '是什么'), ('', '为什么值得跟'), (' class="me"', '为什么推荐给你')])
        for words in ('3 / 4', '+2', '$90K', '23 个月', '玩家进场与当前收入', '全部 4 家'):
            self.assertIn(words, card)

    def test_an_ordinary_card_has_players_and_two_columns(self):
        card = self.cards(self.board(count=3, top=1))[1][0]
        self.assertEqual(re.findall(r'<h4>([^<]+)</h4>', card), ['是什么', '为什么值得跟'])
        for words in ('3 / 4 家确认赚钱', '近 3 月新进 2 家', '<p data-q>定位 2。</p>', '评估 2。', 'Lead 2', '$90K', '最强跟进', '最新赚钱', '2026-11', '方向 2'):
            self.assertIn(words, card)
        self.assertNotIn('空白', card)

    def test_every_card_has_the_two_buttons_and_no_store_link(self):
        page = self.board(count=30, top=3)
        for card in sum(self.cards(page), []):
            key = re.search(r'data-id="([^"]+)"', card).group(1)
            acts = re.search(r'<div class="acts">(.*?)</div>', card, re.S).group(1)
            self.assertEqual(re.findall(r'<(a|button) ', acts), ['a', 'button'])
            self.assertIn('href="https://stringers.io/appdb/#wave/%s"' % key, acts)
            self.assertIn('data-wave="%s"' % key, acts)
            self.assertIn('Stringers 详情', acts)
            self.assertIn('复制给 Agent', acts)
            self.assertIn('已复制', acts)
        for gone in ('apps.apple.com', 'play.google.com', '选这款'):
            self.assertNotIn(gone, page)

    def test_the_request_and_the_filters(self):
        page = self.board(count=30, top=3)
        self.assertIn('我从跟进赚钱赛道看板看到 %s，帮我深入研究一下这条赛道（领头和赚钱跟进者怎么起量、怎么收钱、还有什么切口和风险，结合我的情况看值不值得跟）。', page)
        self.assertEqual(re.findall(r'data-fsc="(\d+)"[^>]*>([^<]+)<', page), [('0', '全部'), ('60', '60+ 高分'), ('50', '50+ 精选')])
        for words in ('type="search"', 'data-hot aria-pressed', '全部方向', '方向 1 (9)', '一眼总览表'):
            self.assertIn(words, page)

    def test_the_tiers_have_the_colours_of_the_site(self):
        self.waves = [niche(n, score) for n, score in enumerate((74, 60, 59, 50, 49, 40), 1)]
        self.read_all()
        self.run_script('--deep', 'play_com.w1.lead', '--out', self.out)
        page = self.build({'title': 'T', 'summary': 'S', 'top': [dict({k: 'x' for k in ('hook', 'what', 'worth', 'why')}, id='play_com.w1.lead')]})
        self.assertEqual(re.findall(r'<span class="tag (pt|t50|t40)"[^>]*>(\d+) 分<', page), [('pt', '74'), ('pt', '60'), ('t50', '59'), ('t50', '50'), ('t40', '49'), ('t40', '40')])
        for css in ('.tag.pt{', '.tag.t50{', '.tag.t40{'):
            self.assertIn(css, page)

    def test_the_english_board_is_english(self):
        page = self.board(count=5, top=2, lang='en', rest=[{'id': 'play_com.w3.lead', 'name': 'Third niche', 'what': 'What it does.'}])
        text = re.sub(r'<script[^>]*type="application/json".*?</script>', '', page, flags=re.S)
        self.assertEqual(re.findall(r'[\u3400-\u9fff]+', re.sub(r'<(style|script)\b.*?</\1>', '', text, flags=re.S)), [])
        for words in ('<html lang="en">', 'Name of play_com.w1.lead', 'Third niche', 'What it does.', 'Review 3.', 'Copy for Agent', 'Why for you', 'I spotted %s on the proven niche board.'):
            self.assertIn(words, page)

    def test_other_peoples_text_cannot_become_markup(self):
        evil = '</script><img src=x onerror=alert(1)>"\''
        self.waves = [niche(1, name=evil, n=evil, pos=evil, twist=evil, wrs=evil, dir_name=evil), niche(2, name=evil, pos=evil, wrs=evil, dir_name=evil,
                      members=[member('ios_1', evil, '2025-01', 5000, 'leader'), member('javascript:alert(1)', evil, '2025-02', 3000)])]
        self.read_all()
        self.run_script('--deep', 'play_com.w1.lead', '--out', self.out)
        page = self.build({'lang': 'zh', 'title': evil, 'you': [evil], 'summary': evil, 'top': [dict({k: evil for k in ('hook', 'what', 'worth', 'why')}, id='play_com.w1.lead')], 'rest': [{'id': 'ios_1', 'note': evil}]})
        self.assertEqual(self.code, 0, self.said)
        self.assertNotIn('<img src=x', page)
        self.assertNotIn('href="javascript', page)
        self.assertIn(html.escape(evil)[:20], page)
        data = re.search(r'<script[^>]*id="board-data"[^>]*>(.*?)</script>', page, re.S).group(1)
        self.assertEqual(json.loads(data)['waves']['ios_1']['name'], evil)

    def test_names_what_is_missing(self):
        self.board(count=3, top=1)
        self.build({'title': 'T', 'summary': '', 'top': [{'id': 'play_com.w2.lead', 'hook': 'h', 'what': 'w', 'worth': 'x'}, {'id': 'ios_404'}], 'rest': ['ios_405']})
        self.assertEqual(self.code, 2)
        for words in ('summary: missing text', 'top 1: "why" is missing', 'play_com.w2.lead is not in facts.json', 'ios_404 is not in catalog.json', 'rest 1: id ios_405'):
            self.assertIn(words, self.said)


class TestToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(SKILL, 'tools', 'waves.md')

    def test_short_sheet_with_four_steps(self):
        self.assertTrue(38 <= len(self.text.splitlines()) <= 46)
        self.assertEqual(re.findall(r'^## (\d)\.', self.text, re.M), ['1', '2', '3', '4'])

    def test_quality_and_timeline_lead_and_fit_only_helps(self):
        for words in ('correct it with the timeline', 'not the main one', 'never lifts a weak niche over a strong one', 'Nothing is hidden'):
            self.assertIn(words, self.text)

    def test_numbers_and_names_match_the_scripts(self):
        kit, report = load_script('waves.py'), load_script('waves-report.py')
        self.assertIn('scored %d or more' % kit.MIN_SCORE, self.text)
        self.assertIn('top 15–%d' % kit.MAX_DEEP, self.text)
        self.assertIn('%d+ is high, %d–59 selected' % (report.HIGH, report.GOOD), self.text)
        example = json.loads(re.search(r'```json\n(.*?)```', self.text, re.S).group(1))
        self.assertEqual(tuple(example['top'][0]), report.FIELDS)
        for words in ('复制给 Agent', 'Copy for Agent', '跟进赚钱赛道', 'exit code 3'):
            self.assertIn(words, self.text)

    def test_routed_as_proven_niches(self):
        self.assertIn('[/waves](tools/waves.md) proven niches where followers also earn', read(SKILL, 'SKILL.md'))


if __name__ == '__main__':
    unittest.main()
