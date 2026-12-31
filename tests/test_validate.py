"""/validate: the data box (validate.py), the report (validate-report.py), and the two readings of a search row it shares with teardown.py. Offline."""
import concurrent.futures
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import threading
import unittest
import unittest.mock
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, 'skills', 'stringers')
SCRIPTS = os.path.join(SKILL, 'scripts')
KEY = 'wt_test_not_a_real_key'
os.environ['STRINGERS_NO_OPEN'] = '1'      # no test opens a browser


def read(*path):
    with open(os.path.join(*path), encoding='utf-8') as f:
        return f.read()


def load_script(name):
    loader = importlib.machinery.SourceFileLoader(re.sub(r'\W', '_', name), os.path.join(SCRIPTS, name))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def png(width=90, height=195):
    chunk = lambda kind, body: struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\0' * ((width + 1) * height))) + chunk(b'IEND', b'')


def row(n, name, facts, tagline='一句话'):
    return '%d. %s — %s\n   %s · 详情 x' % (n, name, tagline, facts)


SEARCH = '搜「sing」\n\n' + '\n'.join([
    row(1, 'Simply Sing', '音乐 · App Store · 月入 $567K · 上架 1,204 天 · 近 30 天 +4% · 评分 4.71(88,120) · Simply Ltd · key=ios_1111111111', '跟唱'),
    row(2, 'Capped Vocal', '音乐 · App Store · 月入上限 $1.2K · 上架 90 天 · 近 7 天新增评分 567(增速比同店大盘 +38%) · Small Maker · key=ios_2222222222', '练声'),
    row(3, 'Bounded Vocal', '音乐 · Google Play · 月入 ≤$900 · 评分 4.10(33) · Other Maker · key=play_com.bounded.vocal', '练声'),
    row(4, 'Guess Coach', '音乐 · App Store · 月入 $316(未上榜,粗估) · Guess Maker · key=ios_3333333333', 'AI 教练')])
MISSING = "App 库里没有「mytonee」。key 形如 ios_<App Store 数字 id>。名字或意思接近的:MyTone key=ios_4444444444;Myzone key=ios_5555555555"
APP = '\n'.join(['# Simply Sing(Simply Ltd · App Store)key=ios_1111111111', '一句话:跟唱 · 品类 音乐', '', '## 核心指标', '月收入 $567K(区间 $100K – $900K) · 月下载 9,102 · 近 30 天增长 +3%',
                 '上架 2023-09-14(1,204 天) · 评分 4.71(88,120 个,近 30 天新增 540) · 免费下载', '', '## 赛道与跟进格局', '不在我们归出的任何一条赛道里', ''])
POST = {'id': 'abc123', 'author': 'ann', 'subreddit': 'singing', 'title': 'It never hears me', 'selftext': 'Flat notes pass.', 'ups': 40, 'num_comments': 12, 'created_at_iso': '2026-11-02T10:00:00Z'}


class Harness(unittest.TestCase):
    """validate.py against a made-up service."""
    has_key = True

    def load(self):
        return load_script('validate.py')

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home)
        self.dir = os.path.join(self.home, 'run')
        env = unittest.mock.patch.dict(os.environ, {'HOME': self.home, 'USERPROFILE': self.home, 'STRINGERS_CACHE_DIR': os.path.join(self.home, 'cache')})
        env.start()
        self.addCleanup(env.stop)
        self.tool = self.load()
        self.kit = self.tool.kit
        for name in self.kit.birds.stringers.KEY_ENV:
            os.environ.pop(name, None)
        if self.has_key:
            os.environ['STRINGERS_API_KEY'] = KEY
        self.calls, self.answers, self.lookups, self.guard = [], {}, [], threading.Lock()
        self.cached, self.credits = False, 1
        self.kit.birds.download = self.download
        self.kit.fetch_bytes = lambda url, headers=None, timeout=0: png() if url.startswith('https://cdn.test/') else b'{}'
        self.kit.read_play_reviews = lambda *a: []
        self.kit.waves.read_icons = lambda keys: {k: 'https://cdn.test/%s.png' % k for k in keys}
        rest = unittest.mock.patch.object(self.kit.time, 'sleep')
        rest.start()
        self.addCleanup(rest.stop)

    def download(self, url, timeout=0, payload=None, key=None, seen=None):
        tool, args = payload['tool'], dict(payload['args'])
        with self.guard:
            self.calls.append((tool, args))
            if tool == 'social_lookup':
                self.lookups.append(args)
        if tool == 'social_lookup':
            return json.dumps({'status': 'ok', 'action': args['action'], 'cached': self.cached, 'credits_used': 0 if self.cached else self.credits, 'data': {'posts': [POST]}})
        answer = self.answers.get(tool, '没有命中')
        if isinstance(answer, Exception):
            raise answer
        return answer

    def run_tool(self, *args, keep=True):
        out, err, code = io.StringIO(), io.StringIO(), 0
        self.kit.LOG.clear(), self.kit.GAPS.clear()
        self.tool.FOUND.clear()
        self.tool.FOUND['rows'] = None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['validate.py', *args] + (['--dir', self.dir] if keep else [])):
            try:
                self.tool.main()
            except SystemExit as exc:
                code = exc.code or 0
        return out.getvalue(), err.getvalue(), code

    def trace(self):
        return [json.loads(x) for x in read(self.dir, 'trace.jsonl').splitlines()]


class TestSearchRows(Harness):
    def rows(self):
        return {r['key']: r for r in self.kit.found_apps(SEARCH)}

    def test_a_ceiling_in_words_is_a_ceiling(self):                 # teardown.py once knew only the sign "≤"
        rows = self.rows()
        self.assertEqual((rows['ios_2222222222']['revenue'], rows['ios_2222222222']['ceiling']), ('$1.2K', True))
        self.assertEqual((rows['play_com.bounded.vocal']['revenue'], rows['play_com.bounded.vocal']['ceiling']), ('$900', True))
        self.assertEqual((rows['ios_1111111111']['revenue'], rows['ios_1111111111']['ceiling']), ('$567K', False))

    def test_new_ratings_are_not_stars(self):                       # "新增评分 567" once read as 567 stars
        rows = self.rows()
        self.assertIsNone(rows['ios_2222222222']['stars'])
        self.assertEqual((rows['ios_1111111111']['stars'], rows['ios_1111111111']['ratings']), (4.71, 88120))
        line = self.kit.found_apps('x\n' + row(1, 'Both', '音乐 · App Store · 月入 $2K · 近 7 天新增评分 567(增速比同店大盘 +38%) · 评分 4.2(1,200) · M · key=ios_9'))[0]
        self.assertEqual((line['stars'], line['ratings']), (4.2, 1200))

    def test_income_says_what_kind_of_figure_it_is(self):
        said = {k: self.tool.income(r['line'], r['revenue']) for k, r in self.rows().items()}
        self.assertEqual(said, {'ios_1111111111': '$567K', 'ios_2222222222': '≤$1.2K ceiling, not income', 'play_com.bounded.vocal': '≤$900 ceiling, not income', 'ios_3333333333': '~$316 guess, not charted'})
        self.assertEqual(self.tool.income('音乐 · App Store', None), 'no estimate')

    def test_apps_prints_a_digest_and_keeps_the_answer(self):
        self.answers['search_apps'] = SEARCH
        out, err, code = self.run_tool('apps', 'sing', '--recent-days', '365', '--rev-min', '1000')
        self.assertEqual(code, 0, err)
        self.assertIn('[ios_1111111111] Simply Sing — 跟唱 | $567K · 1,204 days old · 4.71★ 88,120', out)
        self.assertIn('≤$1.2K ceiling, not income', out)
        asked = next(a for t, a in self.calls if t == 'search_apps')
        self.assertEqual((asked['age_max_days'], asked['rev_min']), (365, 1000.0))
        kept = os.listdir(os.path.join(self.dir, 'data'))
        self.assertEqual(kept, ['apps-sing-365.txt'])
        self.assertIn('# As the server gave it', read(self.dir, 'data', kept[0]))
        self.assertTrue(os.path.exists(os.path.join(self.dir, 'evidence', 'icons', 'ios_1111111111.png')))
        self.assertEqual([(x['cmd'], x['rows'], x['status']) for x in self.trace()], [('apps', 4, 'ok')])


class TestApp(Harness):
    def test_a_name_nobody_has_reads_nothing_and_offers_what_is_near(self):
        self.answers['get_app'] = MISSING
        out, err, code = self.run_tool('app', 'mytonee')
        self.assertEqual(code, 0, err)
        self.assertIn('No app called "mytonee" in the library', out)
        self.assertIn('Nothing was read.', out)
        self.assertIn('Near in name or meaning, NOT the same app:', out)
        self.assertIn('- MyTone [ios_4444444444]', out)
        self.assertNotIn('## Figures', out)
        self.assertEqual([t for t, _ in self.calls], ['get_app'])            # one question, and no figures of a stranger
        self.assertEqual((self.trace()[-1]['rows'], self.trace()[-1]['status']), (0, 'no such app'))

    def test_a_name_close_to_another_is_flagged(self):
        self.answers['get_app'] = '没有名字恰好叫「Sing」的\n' + APP
        key, remark = self.tool.named('Sing')
        self.assertEqual(key, 'ios_1111111111')
        self.assertTrue(remark.startswith('! No app is called exactly "Sing": the closest is Simply Sing'), remark)

    def test_a_failed_lookup_is_not_an_empty_market(self):
        self.answers['search_apps'] = OSError('down')
        out, err, code = self.run_tool('apps', 'sing')
        self.assertEqual((out, code), ('', 2))
        self.assertIn('That is a failed lookup, not an empty market', err)
        self.assertTrue(self.trace()[-1]['errors'])


class TestBudget(Harness):
    def budget(self):
        return json.loads(read(self.dir, 'budget.json'))

    def test_the_folder_stops_at_25_credits(self):
        self.assertEqual(self.kit.BUDGET, 25)
        for i in range(25):
            out, err, code = self.run_tool('social', 'reddit_search', '--arg', 'query=q%d' % i)
            self.assertEqual(code, 0, err)
        self.assertIn('It never hears me', out)
        self.assertIn('credits: 25 of 25 used, 0 left in this folder', out)
        out, _, _ = self.run_tool('social', 'reddit_search', '--arg', 'query=one more')
        self.assertIn('the budget of 25 credits is spent', out)
        self.assertEqual((len(self.lookups), self.budget()['used'], self.budget()['left']), (25, 25, 0))
        self.assertEqual(self.trace()[-1]['status'], 'budget spent')

    def test_agents_side_by_side_share_one_limit(self):
        self.kit.OUT = self.dir
        os.makedirs(self.dir)
        self.kit.BOOK = self.kit.Budget()
        with concurrent.futures.ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda i: self.kit.social('reddit_search', query='q%d' % i), range(40)))
        self.assertEqual((len(self.lookups), self.budget()['used'], self.budget()['held']), (25, 25, []))

    def test_an_answer_from_the_shared_cache_is_free(self):
        self.cached = True
        out, _, _ = self.run_tool('social', 'reddit_search', '--arg', 'query=sing')
        self.assertIn('from the shared cache, free', out)
        self.assertEqual((self.budget()['used'], self.budget()['cache_hits']), (0, 1))

    def test_a_folder_is_needed_and_arguments_are_checked(self):
        _, err, code = self.run_tool('social', 'reddit_search', '--arg', 'query=x', keep=False)
        self.assertEqual((code, 'needs --dir' in err), (2, True))
        _, err, code = self.run_tool('social', 'reddit_search', '--arg', 'query')
        self.assertEqual((code, '--arg takes name=value' in err), (2, True))
        self.assertEqual(self.lookups, [])

    def test_the_key_is_never_printed_or_kept(self):
        self.answers['search_apps'] = SEARCH.replace('跟唱', KEY)
        out, err, _ = self.run_tool('apps', 'sing')
        self.assertNotIn(KEY, out + err + read(self.dir, 'trace.jsonl'))


class TestWithoutKey(Harness):
    has_key = False

    def test_social_says_what_it_needs_and_spends_nothing(self):
        out, _, code = self.run_tool('social', 'reddit_search', '--arg', 'query=sing')
        self.assertEqual(code, 0)
        self.assertIn('https://stringers.io/start.html#key', out)
        self.assertIn('never in the chat', out)
        self.assertEqual((self.lookups, self.trace()[-1]['status']), ([], 'needs a key'))


class TestDigest(unittest.TestCase):
    def test_long_answers_are_cut_by_chapter_and_the_rest_is_counted(self):
        tool = load_script('validate.py')
        text = '\n\n'.join('## Chapter %d\n%s' % (c, '\n'.join('- line %d %s' % (i, '字' * 60) for i in range(80))) for c in range(4))
        brief = tool.digest(text, 5000)
        self.assertLessEqual(len(brief.encode('utf-8')), 5000)
        for c in range(4):
            self.assertIn('## Chapter %d' % c, brief)
        self.assertRegex(brief, r'… \d+ more lines')
        self.assertEqual(tool.digest('short', 5000), 'short')


class TestReport(unittest.TestCase):
    BOARD = {'lang': 'zh', 'idea': '听你唱歌的 App', 'title': '值得做吗', 'call': '先测再定', 'tone': 'change', 'verdict': '**有人付钱**，但不为点评付',
             'facts': [{'label': '头部', 'value': '$567K/月', 'note': '估算'}, {'label': '对手', 'value': '$1.5K/月', 'note': ''}],
             'sections': [{'heading': '谁在赚钱', 'md': '正文\n\n### 小标题甲\n\n一段'}, {'heading': '怎么进场', 'md': '1. 先测一件事'}], 'gaps': ['看不到续订率']}

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        for name in ('shots/a.png', 'shots/b.png', 'icons/ios_1111111111.png'):
            os.makedirs(os.path.dirname(os.path.join(self.dir, 'evidence', name)), exist_ok=True)
            with open(os.path.join(self.dir, 'evidence', name), 'wb') as f:
                f.write(png())

    def make(self, *args, **more):
        with open(os.path.join(self.dir, 'validate.json'), 'w', encoding='utf-8') as f:
            json.dump(dict(self.BOARD, **more), f, ensure_ascii=False)
        out, err = io.StringIO(), io.StringIO()
        self.code, tool = 0, load_script('validate-report.py')
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['validate-report.py', self.dir, *args]):
            try:
                tool.main()
            except SystemExit as exc:
                self.code = exc.code
        self.out, self.err = out.getvalue(), err.getvalue()
        return read(self.dir, 'report.html') if self.code == 0 else ''

    def chapter(self, md):
        return self.make(sections=[{'heading': '第一章', 'md': md}])

    def test_the_decision_comes_first(self):
        page = self.make()
        self.assertIn('<title>值得做吗 · 立项评估</title>', page)
        body = page[page.index('<main>'):]                                  # the outline names the chapters before it
        order = [body.index(x) for x in ('立项评估报告', '<h1>值得做吗</h1>', '听你唱歌的 App</p>', '<div class="verdict change"><span class="call">先测再定</span>', '<dl class="facts n2">', '$567K/月', '>谁在赚钱', '>怎么进场', '看不到续订率')]
        self.assertEqual(order, sorted(order))
        self.assertIn('<b>有人付钱</b>', page)
        self.assertEqual(self.out.splitlines()[-2:], ['report.html: ' + os.path.join(self.dir, 'report.html'), 'opened: no'])

    def test_both_languages_and_every_tone(self):
        self.assertIn('Should this app be built', self.make(lang='en'))
        for tone, css in (('go', 'go'), ('change', 'change'), ('careful', 'careful'), ('stop', 'stop'), ('odd" onload="x', 'change')):
            self.assertIn('<div class="verdict %s">' % css, self.make(tone=tone))

    def test_the_outline_follows_the_chapters(self):
        page = self.make()
        outline = page[page.index('<nav class="side"'):page.index('</nav>')]
        for words in ('结论', '谁在赚钱', '小标题甲', '怎么进场', '公开数据看不到的'):
            self.assertIn(words, outline)
        for target in re.findall(r'href="#([^"]+)"', outline):
            self.assertIn('id="%s"' % target, page)

    def test_no_buttons_beyond_reading(self):
        for lang in ('zh', 'en'):
            page = self.make(lang=lang)
            for gone in ('复制给 Agent', 'Copy for Agent', '已复制', 'clipboard', 'execCommand', 'class="btn"'):
                self.assertNotIn(gone, page)
            top = page[page.index('<header class="top">'):page.index('</header>')]
            self.assertEqual(top.count('<button'), 1)                       # the outline switch and nothing else

    def test_pictures_stand_in_the_text(self):
        page = self.chapter('前文\n\n[[fig: shots/a.png, evidence/shots/b.png, gone.png | 两张**图**]]\n\n[[compare: shots/a.png | 他们说的 | shots/b.png | 打开看到的 | 说明]]')
        self.assertIn('<figcaption>两张<b>图</b></figcaption>', page)
        self.assertEqual(page.count('<div class="half">'), 2)
        self.assertIn('no such picture in evidence/, left out: gone.png', self.out)
        self.assertNotIn('<figure', self.chapter('[[fig: ../validate.json | x]]\n\n[[fig: /etc/passwd | x]]').split('<main>')[1])

    def test_a_drawing_is_cleaned(self):
        page = self.chapter('```svg 图注\n<svg viewBox="0 0 600 200" onload="alert(1)"><script>alert(2)</script><foreignObject><div>x</div></foreignObject><image href="http://x.test/y.png"/>'
                            '<a href="javascript:alert(3)"><text x="1" y="1">l</text></a><rect width="10" height="10" fill="#166534" onclick="x()"/><text x="20" y="50">R&D 25</text></svg>\n```')
        drawn = page[page.index('<div class="draw"'):]
        drawn = drawn[:drawn.index('</svg>')].lower()
        for bad in ('script', 'onload', 'onclick', 'foreignobject', 'javascript', 'x.test', '<image', '<a '):
            self.assertNotIn(bad, drawn)
        self.assertIn('fill="#166534"', drawn)
        self.assertIn('r&amp;d 25', drawn)
        self.assertIn('<figcaption>图注</figcaption>', page)

    def test_the_agents_words_cannot_become_markup(self):
        page = self.make(title='<script>x</script>', verdict='<img src=x onerror=alert(1)>', sections=[{'heading': '<b onclick=x>', 'md': '[x](javascript:alert(1))'}])
        for bad in ('<script>x', '<img src=x', '<b onclick', 'href="javascript'):
            self.assertNotIn(bad, page)

    def test_an_app_in_a_table_gets_its_icon_and_an_unknown_key_is_named(self):
        os.makedirs(os.path.join(self.dir, 'data'))
        with open(os.path.join(self.dir, 'data', 'apps-sing.txt'), 'w', encoding='utf-8') as f:
            f.write('[ios_1111111111] Simply Sing')
        page = self.chapter('| App | 月入 |\n|---|---|\n| [Simply Sing](https://stringers.io/appdb/#app/ios_1111111111) | $567K |\n| [Typo](https://stringers.io/appdb/#app/ios_9999999999) | ? |')
        self.assertEqual(page.count('<img class="app-i" src="evidence/icons/ios_1111111111.png"'), 1)
        self.assertIn('check the key: ios_9999999999', self.out)
        self.assertNotIn('ios_1111111111', self.out)

    def test_what_is_wrong_is_said_and_nothing_is_written(self):
        for more, words in (({'title': ''}, '"title" is missing'), ({'sections': []}, 'the text: "sections"'), ({'facts': [{'label': 'x'}]}, 'facts: a list of'),
                            ({'sections': [{'heading': '图', 'md': '```svg\n<svg><rect></svg>\n```'}]}, 'chapter "图", svg 1')):
            with self.subTest(words):
                self.make(**more)
                self.assertEqual(self.code, 2)
                self.assertIn('validate-report.py: validate.json needs fixing', self.err)
                self.assertIn(words, self.err)
                self.assertFalse(os.path.exists(os.path.join(self.dir, 'report.html')))


class TestSheet(unittest.TestCase):
    """tools/validate.md and the two scripts agree."""

    def setUp(self):
        self.text = read(SKILL, 'tools', 'validate.md')

    def test_every_command_on_the_sheet_exists_and_the_other_way_round(self):
        parser = load_script('validate.py').parser()
        commands = set(next(a for a in parser._actions if a.dest == 'cmd').choices)
        self.assertEqual(set(re.findall(r'`([a-z][a-z-]*) (?:"<|<)', self.text)), commands)

    def test_figures_match_the_script(self):
        tool = load_script('validate.py')
        self.assertIn('%d credits for the job' % tool.kit.BUDGET, self.text)
        for text in (self.text, tool.__doc__):
            self.assertIn('2.6M+ apps', text)

    def test_the_sample_json_names_what_the_report_reads(self):
        sample = json.loads(re.search(r'```json\n(.*?)\n```', self.text, re.S).group(1))
        self.assertEqual(set(sample), set(TestReport.BOARD))
        self.assertEqual(set(sample['tone'].split('|')), set(load_script('validate-report.py').TONES))


if __name__ == '__main__':
    unittest.main()
