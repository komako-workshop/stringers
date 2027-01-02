"""/geo-gap: the data box (geo-gap.py), the pool it starts from (made up here), its report (geo-gap-report.py) and the sheet that names them (geo-gap.md). Offline."""
import contextlib
import datetime
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
import urllib.error
import urllib.parse

import test_validate as shared

ROOT, SKILL, SCRIPTS, KEY = shared.ROOT, shared.SKILL, shared.SCRIPTS, shared.KEY
read, load_script, png = shared.read, shared.load_script, shared.png

NINE = ['us', 'jp', 'kr', 'tw', 'cn', 'de', 'fr', 'br', 'vn', 'es']
APP = '1532020050'
ENGLISH = 'Train your puppy with the best lessons and games for you and your dog.'
WORDS = {'us': ENGLISH, 'jp': '子犬のしつけをアプリでかんたんに。毎日のレッスン。', 'kr': '강아지 훈련을 쉽게 시작하세요', 'tw': '幼犬訓練課程每天一課', 'de': ENGLISH, 'fr': ENGLISH, 'br': ENGLISH, 'vn': ENGLISH, 'es': ENGLISH}
DEMAND = '## %s\n- Apple Ads 官方热度：60\n- 联想词：%s アプリ\n\n1. x（id 7001）· 月入 $12K · 2024\n'


def app_of(number, country, **more):
    return dict({'kind': 'software', 'trackId': int(number), 'trackName': 'Woofz %s' % number, 'description': WORDS.get(country, ENGLISH), 'userRatingCount': 1000, 'averageUserRating': 4.5, 'primaryGenreId': 6012,
                 'primaryGenreName': 'Lifestyle', 'releaseDate': '2020-11-24T00:00:00Z', 'currentVersionReleaseDate': '2026-12-24T00:00:00Z', 'artistName': 'nove8', 'languageCodesISO2A': ['EN', 'JA'],
                 'screenshotUrls': ['https://cdn.test/shot.png']}, **more)


class Harness(shared.Harness):
    """geo-gap.py against made-up stores and a made-up service."""

    def load(self):
        self.box = load_script('geo-gap.py')
        self.box.tool.parser = self.box.parser                  # as the script does when it is run
        return self.box.tool

    def setUp(self):
        super().setUp()
        self.urls, self.shut, self.broken = [], {'cn'}, set()   # not sold in China
        self.kit.fetch_bytes = self.page
        self.answers['check_aso_keywords'] = lambda a: '\n'.join(DEMAND % (t, t) for t in a['terms'].split(','))

    def page(self, url, headers=None, timeout=0):
        with self.guard:
            self.urls.append(url)
        if url.startswith('https://cdn.test/'):
            return png()
        parts = urllib.parse.urlsplit(url)
        asked = {k: v[0] for k, v in urllib.parse.parse_qs(parts.query).items()}
        if parts.path.endswith('/lookup'):
            country = asked.get('country', 'us')
            if country in self.broken:
                raise OSError('down')
            return json.dumps({'results': [] if country in self.shut else [app_of(i, country, userRatingCount=271 if country == 'jp' else 1000) for i in asked['id'].split(',')]}).encode()
        if 'topgrossingapplications' in url:
            return json.dumps({'feed': {'entry': [{'id': {'attributes': {'im:id': i}}} for i in (['1', APP] if '/jp/' in url else ['1'])]}}).encode()
        if parts.netloc == 'apps.apple.com' and '/iphone/search' in url:
            country = parts.path.split('/')[1]
            return ''.join('<a href="https://apps.apple.com/%s/app/x/id%d">' % (country, n) for n in range(7001, 7013)).encode()
        return b'{}'

    def download(self, url, timeout=0, payload=None, key=None, seen=None):
        answer = self.answers.get(payload['tool'])
        if callable(answer):
            with self.guard:
                self.calls.append((payload['tool'], dict(payload['args'])))
            return answer(payload['args'])
        return super().download(url, timeout, payload, key, seen)

    def searched(self):
        return {urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)['term'][0] for u in self.urls if '/iphone/search' in u}

    def asked(self):
        return [t for tool, a in self.calls if tool == 'check_aso_keywords' for t in a['terms'].split(',')]


RIVAL = ['ios_9', 'MyCar JP', 1, 359, 4.3, '2025-11-20', 150000, 'strong']
OPEN = {'id': 'wave:ios_1@jp', 'cc': 'jp', 'track': 'wave_2geo', 'title': '日语车机小组件', 'slice': '给车主', 'cat': '小组件', 'pri': 91.5, 'origin': {'key': 'ios_1', 'name': 'myCar', 'cc': 'us', 'rev': 151031}, 'verified_at': '2027-01-01',
        'tier': 'B', 'what': '车机小组件', 'origin_icon': 'https://cdn.test/icon.png', 'signal': '8 个同类', 'demand': '359 个评分', 'reason': '对手弱', 'act': '录日语语音', 'hooks': ['车型'], 'risk': '快捷指令免费', 'rivals': [RIVAL],
        'subs': [['系统自带', '快捷指令', '能播提示音', 'partial', 'https://cdn.test/a']], 'low_reviews': ['不是日语'], 'validate_2w': ['第 1 周'], 'confidence': '中', 'searched': ['車 起動音'], 'refresh_at': '2999-01-01'}
TRAP = {'id': 'leak:2@kr', 'cc': 'kr', 'title': '韩语证件照修图', 'cat': 'AI图片修图', 'pri': 80, 'origin': ['ios_2', 'PhotoX', 90000], 'at': '2027-01-01', 'occupied_by_zh': 'SNOW 占着', 'full_subs': ['Naver']}
LIBRARY = {'meta': {'updated_at': '2027-01-01T21:04:06+08:00', 'cells': 2392, 'open': 2, 'crowded': 1, 'pruned': 1, 'tiers': {'A': 0, 'B': 1, 'C': 1}, 'tier_rules': {'A': 'a', 'B': 'b', 'C': 'c', 'X': 'x'}, 'by_country': {'jp': {'cells': 177, 'open': 30, 'A': 0, 'B': 2, 'C': 28, 'crowded': 69, 'pruned': 78, 'open_pct_of_deep': 30.3}},
                    'by_track': {'wave_2geo': {'cells': 1045, 'open': 191, 'crowded': 512, 'pruned': 342, 'open_pct_of_deep': 27.2}}, 'by_category': [['小组件', 1, 2]], 'laws': ['没有真空白'], 'notes': ['n']},
           'open': [OPEN, dict(OPEN, id='leak:3@de', cc='de', tier='C', track='untranslated_leak', title='德语狗狗训练', what='训练小狗', cat='宠物', resliced_from='德语养狗', pri=70)], 'crowded': [TRAP], 'pruned': [['kr', '相机滤镜', 'CamX', '强手太多']]}


class TestPool(Harness):
    def setUp(self):
        super().setUp()
        self.library, fetch = json.dumps(LIBRARY).encode(), self.kit.fetch_bytes
        self.kit.fetch_bytes = lambda url, *a, **k: (self.urls.append(url), self.serve())[1] if url == self.box.POOL_URL else fetch(url, *a, **k)

    def serve(self):
        if isinstance(self.library, Exception):
            raise self.library
        return self.library

    def ask(self, *args, code=0):
        out, err, got = self.run_tool('pool', *args)
        self.assertEqual(got, code, err)
        return out if not code else err

    def test_it_comes_from_the_public_address_once_a_day(self):
        self.assertEqual(self.box.POOL_URL, 'https://stringers.io/appdb/geo-gaps-pool.json')
        self.ask(), self.ask('--summary')
        self.assertEqual(self.urls.count(self.box.POOL_URL), 1)
        self.assertEqual(self.calls, [])                        # no Stringers call is counted
        shelf = os.path.join(self.dir, 'data', '.pool-v2.json')
        old = os.path.getmtime(shelf) - 2 * self.box.DAY
        os.utime(shelf, (old, old))
        self.library = OSError('no net')
        self.assertIn('could not be refreshed', self.ask())     # the old copy serves, and says so

    def test_without_net_and_copy_it_says_so(self):
        self.library = OSError('no net')
        self.assertIn('Every other command works without it', self.ask(code=2))

    def test_a_copy_of_today_is_not_fetched_again(self):
        self.ask()
        shelf = os.path.join(self.dir, 'data', '.pool-v2.json')
        for hours, fetched in ((23, 1), (25, 2)):
            then = time.time() - hours * 3600
            os.utime(shelf, (then, then))
            self.ask()
            self.assertEqual(self.urls.count(self.box.POOL_URL), fetched, hours)

    def test_another_address_or_a_file_can_be_named(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        path = os.path.join(folder, 'copy.json')
        with open(path, 'wb') as f:
            f.write(self.library)
        with unittest.mock.patch.dict(os.environ, {'GEO_GAPS_POOL_URL': path}):
            self.assertEqual(load_script('geo-gap.py').POOL_URL, path)
        self.box.POOL_URL = path
        self.assertIn('日语车机小组件', self.ask())
        self.assertEqual([u for u in self.urls if 'geo-gaps' in u], [])

    def test_an_empty_answer_never_replaces_the_copy(self):
        self.ask()
        shelf = os.path.join(self.dir, 'data', '.pool-v2.json')
        os.utime(shelf, (1, 1))
        self.library = b'{"meta": {}, "open": []}'
        self.assertIn('日语车机小组件', self.ask())
        self.assertEqual(len(json.loads(read(shelf))['open']), 2)

    def test_what_is_due_for_a_new_check_says_so(self):
        self.assertNotIn('OVERDUE', self.ask())
        self.library = json.dumps(dict(LIBRARY, open=[dict(OPEN, refresh_at='2027-01-01')])).encode()
        os.remove(os.path.join(self.dir, 'data', '.pool-v2.json'))
        self.assertIn('OVERDUE: check again', self.ask())

    def test_filters(self):
        titles = lambda out: re.findall(r'^## \[\w\] (.+?)(?:, in .+)?$', out, re.M)
        self.assertEqual(titles(self.ask()), ['日语车机小组件', '德语狗狗训练'])
        for args, want in ((['--target', 'jp'], ['日语车机小组件']), (['--tier', 'C'], ['德语狗狗训练']), (['--track', 'untranslated_leak'], ['德语狗狗训练']), (['--orig-only'], ['日语车机小组件']), (['--target', 'kr'], [])):
            self.assertEqual(titles(self.ask(*args)), want, args)

    def test_words_search_openings_traps_and_drop_outs(self):
        self.assertIn('德语狗狗训练', self.ask('--q', 'zzz|狗'))
        out = self.ask('--q', '修图')
        self.assertIn('SNOW 占着', out)
        self.assertIn('does it all outside the store: Naver', out)
        self.assertIn('强手太多', self.ask('--q', '滤镜', '--target', 'kr'))
        self.assertIn('these come close', self.ask('--q', '训练狗狗'))
        self.assertIn('says nothing about the market', self.ask('--q', 'zzzz'))

    def test_one_in_full_and_a_trap(self):
        out = self.ask('--item', 'wave:ios_1@jp')
        for words in ('https://cdn.test/icon.png', 'MyCar JP', '快捷指令', '不是日语', '录日语语音', '第 1 周', '車 起動音'):
            self.assertIn(words, out)
        self.assertTrue(self.ask('--item', 'leak:2@kr').startswith('# TRAP: 韩语证件照修图'))
        self.assertIn('in 2 markets', self.ask('--item', 'ios_1'))
        self.assertIn('No such id', self.ask('--item', 'nope'))

    def test_traps_and_summary(self):
        out = self.ask('--crowded', '--target', 'kr')
        self.assertIn('SNOW 占着', out)
        self.assertNotIn('## [', out)
        out = self.ask('--summary')
        for words in ('没有真空白', '2,392 market cells', '| Japan `jp` | 177 | 30 | 0 | 2 | 28 | 69 | 78 | 30.3% |', 'earns in several languages already `wave_2geo`: 191 openings', '小组件 1/3', '## [B] 日语车机小组件, in Japan'):
            self.assertIn(words, out)
        self.assertNotIn('## [C]', out)                         # those are many, and named in the last line

    def test_a_market_it_does_not_know_is_refused(self):
        self.assertIn('invalid choice', self.ask('--target', 'mars', code=2))


class TestQuota(Harness):
    def test_apple_goes_on_when_the_stringers_calls_are_used_up(self):
        def spent(name, args):
            raise SystemExit(3)
        self.kit.stringers = self.box.unhindered(spent)
        for args in (('aso', 'dog', '--country', 'jp'), ('countries', APP)):
            out, err, code = self.run_tool(*args)
            self.assertEqual(code, 0, err)
            self.assertIn('The Stringers calls of today are used up', out)

    def test_another_ending_is_not_swallowed(self):
        def refused(name, args):
            raise SystemExit(2)
        with self.assertRaises(SystemExit):
            self.box.unhindered(refused)('x', {})


class TestCountries(Harness):
    def table(self, out):
        return {c[0]: c[1:] for c in ([x.strip() for x in line.strip('|').split('|')] for line in out.split('\n') if line.startswith('| '))}

    def test_ten_countries_stand_in_one_table(self):
        out, err, code = self.run_tool('countries', APP)
        self.assertEqual(code, 0, err)
        table = self.table(out)
        self.assertEqual(list(table), ['store'] + [self.box.MARKETS[c] for c in NINE])
        self.assertEqual(table['Mainland China'][0], 'NOT SOLD HERE')
        self.assertEqual(table['Japan'], ['271', '3.3%', '4.5', '#2', 'page in the local language', 'yes'])
        self.assertEqual(table['Germany'][3:], ['not in the top 100', 'page NOT translated, same text as in the US', 'NO'])
        self.assertEqual(table['US'][4:], ['-', 'yes'])                    # the page the others are held against
        self.assertEqual(self.trace()[-1]['rows'], 9)
        self.assertTrue(os.path.exists(os.path.join(self.dir, 'data', 'countries-%s.txt' % APP)))

    def test_a_store_that_could_not_be_read_is_not_a_store_without_it(self):
        self.broken = {'de'}
        out, _, code = self.run_tool('countries', APP)
        self.assertEqual((code, self.table(out)['Germany'][0]), (0, 'could not be read'))
        self.broken = set(NINE)
        out, _, _ = self.run_tool('countries', '999999999')
        self.assertIn('Apple could not be read, which is not "not there"', out)

    def test_gone_everywhere_is_said(self):
        self.shut = set(NINE)
        out, _, code = self.run_tool('countries', APP)
        self.assertEqual(code, 0)
        self.assertIn('is in none of the ten stores', out)

    def test_the_language_is_read_from_the_letters(self):
        said = lambda text, country: self.box.translated({'trackName': '', 'description': text}, country)
        self.assertEqual(said(WORDS['tw'], 'cn'), 'page in the local language')
        self.assertEqual(said(WORDS['jp'], 'cn'), 'page NOT in the local language')         # kanji with kana is Japanese
        self.assertEqual(said(ENGLISH, 'kr'), 'page NOT in the local language')

    def test_every_country_has_a_name_and_a_language(self):
        self.assertEqual(list(self.box.MARKETS), NINE)
        self.assertEqual(set(self.box.TONGUE), set(NINE))


class TestSearchWords(Harness):
    TWELVE = ['語%d' % n for n in range(1, 13)]

    def test_words_past_the_tenth_are_named_everywhere_and_not_looked_up(self):
        out, err, code = self.run_tool('aso', ','.join(self.TWELVE), '--country', 'jp')
        self.assertEqual(code, 0, err)
        note = '12 terms were given and one run looks up 10. NOT looked up, which says nothing about them: 語11, 語12. Run `aso` again with these'
        kept = [x for x in os.listdir(os.path.join(self.dir, 'data')) if x.startswith('aso-')]
        self.assertEqual(len(kept), 1)
        self.assertEqual(out.split('\n')[0], '! ' + note)
        self.assertEqual(read(self.dir, 'data', kept[0]).split('\n')[0], '! ' + note)
        self.assertIn('geo-gap.py: ' + note, err)
        self.assertEqual((self.asked(), self.searched()), (self.TWELVE[:10], set(self.TWELVE[:10])))

    def test_the_note_survives_a_digest_and_is_given_once_for_several_countries(self):
        self.box.tool.ROOM['aso'] = 1500                        # far less than the answer
        out, err, _ = self.run_tool('aso', ','.join(self.TWELVE), '--country', 'jp,kr')
        self.assertIn('in full: ', out)
        self.assertTrue(out.startswith('! 12 terms were given'))
        self.assertEqual((out.count('NOT looked up'), err.count('NOT looked up')), (1, 1))

    def test_ten_words_are_all_looked_up_without_a_note(self):
        out, err, code = self.run_tool('aso', '、'.join(self.TWELVE[:10]), '--country', 'jp')
        self.assertEqual((code, self.asked()), (0, self.TWELVE[:10]))
        self.assertNotIn('NOT looked up', out + err)
        self.assertTrue(out.startswith('# What the App Store of JP is searched for'))

    def test_demand_and_the_real_top_ten_stand_together(self):
        out, err, _ = self.run_tool('aso', '編み物', '--country', 'jp')
        self.assertIn('- Apple Ads 官方热度：60', out, err)
        self.assertIn('top 10 from the search page of the store; most ratings 271, middle 271', out)
        self.assertRegex(out, r'(?m)^1\. \[ios_7001\] Woofz 7001 \| 271 ratings, 4\.5★ \| income \$12K')
        self.assertRegex(out, r'(?m)^2\. \[ios_7002\] .* \| income \? \|')
        self.assertNotIn('ios_7011', out)

    def test_a_failed_lookup_is_neither_no_demand_nor_no_rivals(self):
        self.answers['check_aso_keywords'] = OSError('down')
        self.kit.fetch_bytes = lambda url, headers=None, timeout=0: (_ for _ in ()).throw(OSError('down'))
        out, _, code = self.run_tool('aso', '編み物', '--country', 'jp')
        self.assertEqual(code, 0)
        self.assertIn('demand could not be read, which is not "no demand"', out)
        self.assertIn('the results could not be read, which is not "no rivals"', out)


class TestApple(Harness):
    def setUp(self):
        super().setUp()
        self.kit.OUT = self.dir
        os.makedirs(os.path.join(self.dir, 'data'))

    def answer(self, *steps):
        left = list(steps)

        def fetch(url, headers=None, timeout=0):
            self.urls.append(url)
            step = left.pop(0)
            if isinstance(step, Exception):
                raise step
            return step
        self.kit.fetch_bytes = fetch

    def test_a_page_is_kept_and_not_asked_for_twice(self):
        self.answer(b'page')
        self.assertEqual([self.box.apple('x', 'https://x.test/1') for _ in range(2)], ['page', 'page'])
        self.assertEqual(len(self.urls), 1)

    def test_a_broken_line_and_a_busy_store_are_tried_again(self):
        self.answer(http.client.IncompleteRead(b'x', 9), urllib.error.HTTPError('u', 429, 'slow', {}, io.BytesIO()), b'page')
        self.assertEqual(self.box.apple('x', 'https://x.test/2'), 'page')

    def test_giving_up_is_noted_and_never_raised(self):
        self.answer(*[http.client.IncompleteRead(b'', 9)] * 3)
        self.assertIsNone(self.box.apple('x', 'https://x.test/3'))
        self.assertIn('could not be read', self.kit.GAPS[-1])


class TestReport(unittest.TestCase):
    BOARD = {'lang': 'zh', 'topic': '日本 · 独立开发者', 'title': '先测幼犬训练', 'call': '先小钱验证', 'tone': 'careful', 'verdict': '**先测一个**，再写产品',
             'facts': [{'label': '批量核对', 'value': '992 款', 'note': '海外赚钱'}, {'label': '差评', 'value': '28 / 31', 'note': '提到语言'}],
             'sections': [{'heading': '第一名', 'md': '正文\n\n### 怎么切\n\n一段'}, {'heading': '其实是坑', 'md': '1. 计数器'}], 'gaps': ['看不到日本单国收入']}

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        for name in ('ios_1/store-ios-1.png', 'aso/ios_1-jp.png', 'icons/ios_1111111111.png'):
            os.makedirs(os.path.dirname(os.path.join(self.dir, 'evidence', name)), exist_ok=True)
            with open(os.path.join(self.dir, 'evidence', name), 'wb') as f:
                f.write(png())

    def run_report(self):
        out, err, self.code, tool = io.StringIO(), io.StringIO(), 0, load_script('geo-gap-report.py')
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['geo-gap-report.py', self.dir]):
            try:
                tool.main()
            except SystemExit as exc:
                self.code = exc.code
        self.out, self.err = out.getvalue(), err.getvalue()
        return read(self.dir, 'report.html') if self.code == 0 else ''

    def make(self, **more):
        with open(os.path.join(self.dir, 'geo-gap.json'), 'w', encoding='utf-8') as f:
            json.dump(dict(self.BOARD, **more), f, ensure_ascii=False)
        return self.run_report()

    def chapter(self, md):
        return self.make(sections=[{'heading': '第一章', 'md': md}])

    def test_the_whole_report_in_order(self):
        page = self.make()
        self.assertEqual(self.code, 0, self.err)
        self.assertIn('<title>先测幼犬训练 · 跨语区机会</title>', page)
        body = page[page.index('<main>'):]
        order = [body.index(x) for x in ('跨语区机会报告', '<h1>先测幼犬训练</h1>', '<b>问题</b>日本 · 独立开发者</p>', '<div class="verdict careful"><span class="call">先小钱验证</span>', '992 款', '>第一名', '>其实是坑', '看不到日本单国收入')]
        self.assertEqual(order, sorted(order))
        outline = page[page.index('<nav class="side"'):page.index('</nav>')]
        for words in ('第一名', '怎么切', '其实是坑'):
            self.assertIn(words, outline)
        self.assertEqual(self.out.splitlines()[-2:], ['report.html: ' + os.path.join(self.dir, 'report.html'), 'opened: no'])
        self.assertIn('Worth taking to another market', self.make(lang='en'))

    def test_the_least_it_needs(self):
        with open(os.path.join(self.dir, 'geo-gap.json'), 'w', encoding='utf-8') as f:
            json.dump({'title': 'T', 'verdict': 'V', 'sections': [{'heading': 'H', 'md': 'M'}]}, f)
        page = self.run_report()
        self.assertEqual(self.code, 0, self.err)
        self.assertIn('<h1>T</h1>', page)
        self.assertIn('0 pictures in place, 0 charts', self.out)

    def test_pictures_stand_in_the_text_and_stay_inside_the_folder(self):
        page = self.chapter('[[fig: ios_1/store-ios-1.png, aso/ios_1-jp.png, gone.png | 日本**商店图**]]\n\n[[compare: ios_1/store-ios-1.png | 原版 | aso/ios_1-jp.png | 本地 | 说明]]')
        self.assertIn('src="evidence/aso/ios_1-jp.png"', page)
        self.assertIn('<figcaption>日本<b>商店图</b></figcaption>', page)
        self.assertEqual(page.count('<div class="half">'), 2)
        self.assertIn('left out: gone.png', self.out)
        self.assertNotIn('<figure', self.chapter('[[fig: ../geo-gap.json | x]]\n\n[[fig: /etc/passwd | x]]').split('<main>')[1])

    def test_a_chart_is_drawn_and_cleaned(self):
        sample = re.search(r'<svg.*</svg>', load_script('geo-gap-report.py').__doc__).group(0)
        self.assertIn('$300K', self.chapter('```svg 图注\n%s\n```' % sample).split('<main>')[1])      # the one in the help, as it stands
        self.assertIn(', 1 charts', self.out)
        page = self.chapter('```svg 图注\n<svg viewBox="0 0 760 90" onload="alert(1)"><script>alert(2)</script><foreignObject><div>x</div></foreignObject><image href="http://x.test/y.png"/>'
                            '<a href="javascript:alert(3)"><text x="1" y="1">l</text></a><rect width="10" height="10" fill="#166534" onclick="x()"/><text x="20" y="50">日本</text></svg>\n```')
        drawn = page[page.index('<div class="draw"'):]
        drawn = drawn[:drawn.index('</svg>')].lower()
        for bad in ('script', 'onload', 'onclick', 'foreignobject', 'x.test', '<image', '<a '):
            self.assertNotIn(bad, drawn)
        self.assertIn('fill="#166534"', drawn)
        self.assertIn('日本', drawn)

    def test_words_cannot_become_markup(self):
        bad = '<img src=x onerror=alert(1)>'
        page = self.make(title='<script>x</script>', topic=bad, verdict=bad, call=bad, tone='odd" onload="x', facts=[{'label': bad, 'value': bad, 'note': bad}], gaps=[bad],
                         sections=[{'heading': '<b onclick=x>', 'md': bad + '\n\n[x](javascript:alert(1))\n\n| a |\n|---|\n| %s |' % bad}])
        self.assertEqual(self.code, 0, self.err)
        for words in ('<script>x', '<img src=x', '<b onclick', 'href="javascript', 'onload="x'):
            self.assertNotIn(words, page)

    def test_an_app_in_a_table_gets_its_icon_and_an_unknown_key_is_named(self):
        os.makedirs(os.path.join(self.dir, 'data'))
        with open(os.path.join(self.dir, 'data', 'countries-x.txt'), 'w', encoding='utf-8') as f:
            f.write('[ios_1111111111] Woofz')
        page = self.chapter('| App | 月入 |\n|---|---|\n| [Woofz](https://stringers.io/appdb/#app/ios_1111111111) | $403K |\n| [Typo](https://stringers.io/appdb/#app/ios_9999999999) | ? |')
        self.assertEqual(page.count('<img class="app-i" src="evidence/icons/ios_1111111111.png"'), 1)
        self.assertIn('check the key: ios_9999999999', self.out)

    def test_what_is_wrong_is_said_in_its_own_name_and_nothing_is_written(self):
        for more, words in (({'title': ''}, '"title" is missing'), ({'verdict': ''}, '"verdict" is missing'), ({'sections': []}, 'the text: "sections"'), ({'facts': [{'label': 'x'}]}, 'facts: a list of'),
                            ({'sections': [{'heading': '图', 'md': '```svg\n<svg><rect></svg>\n```'}]}, 'chapter "图", svg 1')):
            with self.subTest(words):
                self.make(**more)
                self.assertEqual(self.code, 2)
                self.assertIn('geo-gap-report.py: geo-gap.json needs fixing', self.err)
                self.assertIn(words, self.err)
                self.assertNotIn('validate', self.err)
                self.assertFalse(os.path.exists(os.path.join(self.dir, 'report.html')))

    def test_a_file_that_is_missing_broken_or_no_object_ends_with_2(self):
        for text in (None, '{"title": ', '[1]'):
            with self.subTest(text):
                if text:
                    with open(os.path.join(self.dir, 'geo-gap.json'), 'w', encoding='utf-8') as f:
                        f.write(text)
                self.run_report()
                self.assertEqual(self.code, 2)
                self.assertIn('geo-gap.json', self.err)

    def test_help_shows_every_field_and_block(self):
        done = subprocess.run([sys.executable, os.path.join(SCRIPTS, 'geo-gap-report.py'), '--help'], capture_output=True, text=True, encoding='utf-8', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
        self.assertEqual((done.returncode, done.stderr), (0, ''))
        for words in list(self.BOARD) + ['[[fig: ', '[[compare: ', '```svg', 'go | change | careful | stop', '--no-open']:
            self.assertIn(words, done.stdout)


class TestSheet(unittest.TestCase):
    """tools/geo-gap.md, its command and the scripts agree."""

    def setUp(self):
        self.text = read(SKILL, 'tools', 'geo-gap.md')

    def test_every_command_on_the_sheet_exists_and_the_other_way_round(self):
        parser = load_script('geo-gap.py').parser()
        commands = set(next(a for a in parser._actions if a.dest == 'cmd').choices)
        self.assertEqual(set(re.findall(r'`([a-z][a-z-]*) (?:"<|"…|<|\[)', self.text)), commands)

    def test_parts_and_the_bar(self):
        self.assertEqual(re.findall(r'^## .*$', self.text, re.M), ['## What you have', '## How they fit together', '## The bar', '## Hand it over'])
        self.assertTrue(self.text.startswith('# `/geo-gap` — '))
        for words in ("Search by the wedge's own phrasing and look inside those results", 'richly illustrated report (with real screenshots, paywalls, ads and charts)', 'real evidence, honest doubts, a judgement on each',
                      "Don't stop to ask", '[../references/data-layer.md](../references/data-layer.md)'):
            self.assertIn(words, self.text)
        self.assertNotRegex(self.text, r'(?m)^\d+\. |\bStep \d')        # context, not a procedure

    def test_figures_match_the_script(self):
        tool = load_script('geo-gap.py')
        self.assertIn('%d credits a job' % tool.kit.BUDGET, self.text)
        self.assertLessEqual(len(self.text.encode()), 3600)
        self.assertIn('in %d countries' % len(tool.MARKETS), self.text)
        for text in (self.text, tool.__doc__):
            self.assertIn('2.6M+ apps', text)

    def test_the_library_is_public_dated_and_not_shipped(self):
        self.assertIn('`pool` is updated daily', self.text)
        self.assertFalse(os.path.exists(os.path.join(SKILL, 'data', 'geo_gaps.json')))
        for name in (('scripts', 'geo-gap.py'), ('scripts', 'geo-gap-report.py'), ('tools', 'geo-gap.md'), ('tools', 'README.md')):
            text = read(SKILL, *name)
            self.assertNotIn('geo_gaps.json', text)
            self.assertNotRegex(text, r'(?i)komako\.(?:io|me)')

    def test_the_command_is_the_copy_of_its_neighbour(self):
        body = lambda name: read(ROOT, 'commands', name + '.md').split('---\n', 2)[2].replace(name + '.md', '*')
        self.assertEqual(body('geo-gap'), body('angle'))


if __name__ == '__main__':
    unittest.main()
