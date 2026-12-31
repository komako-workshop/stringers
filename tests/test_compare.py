"""/compare: the data box of a niche (compare.py), its report (compare-report.py) and the sheet that names both (compare.md). Offline."""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

import test_validate as shared

SKILL, SCRIPTS, KEY = shared.SKILL, shared.SCRIPTS, shared.KEY
read, load_script, png, row = shared.read, shared.load_script, shared.png, shared.row

FINCH, FINCH_PLAY, PILL, TOLAN, TIPSY = 'ios_1111111111', 'play_com.finch', 'ios_2222222222', 'ios_3333333333', 'play_com.tipsy'
APPS = {                                   # name, maker, the line with the money, what the ad library has on record
    FINCH: ('Finch: Self-Care Pet', 'Finch Care', '月收入 $1.4M(区间 $98K – $2.4M) · 月下载 100,000 · 近 30 天增长 +1%'),
    FINCH_PLAY: ('Finch: Self-Care Pet', 'Finch Care', '月收入 $1.6M(区间 $61K – $1.7M) · 月下载 200,000 · 近 30 天增长 +2%'),
    PILL: ('Pill Buddy: Cute Med Reminders', 'Kai Loh', '月收入 $32K(区间 $5.8K – $92K) · 月下载 14,605 · 近 30 天增长 +9%'),
    TOLAN: ('Tolan: Your Friendly Guide', 'Portola', '月收入 ≤$900 · 月下载 104 · 近 30 天增长 +4%'),
    TIPSY: ('Tipsy: Live Your Story', 'krachdev', '月收入 $7.9M(区间 $61K – $7.9M) · 月下载 700,479 · 近 30 天增长 +13%')}
RECORD = '''
## 投放(四个平台)
【Meta(Facebook / Instagram)】在投 2 条
  投得最久的:
    - 2026-08-05 开始 · 在投 · 至少投了 147 天 · IMAGE
      文案:Self Care Pet Game
      封面:https://cdn.test/one.png
      原页:https://www.facebook.com/ads/library/?id=1
    - 2026-08-06 开始 · 已停 · 投了 121 天 · IMAGE
      文案:A bird that needs you
      封面:https://cdn.test/two.png
      原页:https://www.facebook.com/ads/library/?id=2
    - 2026-08-07 开始 · 已停 · 投了 100 天 · IMAGE
      文案:The third one
      封面:https://cdn.test/three.png
      原页:https://www.facebook.com/ads/library/?id=3
【Google】暂未查过。
'''
ABOUT = '\n'.join(['Meet your new self-care best friend!', 'https://finch.test/', 'Line 2', 'Line 3', 'Line 4', 'Line 5', 'Line 6', 'Buried and dull', 'All core features are FREE, no ads.', 'Plus is a subscription.'])
WAVE = {'asof': '2026-12-31', 'url': 'https://stringers.io/appdb/#wave/play_a', 'members': [
    {'k': 'play_a', 'n': 'Alpha', 'rv': 6000, 'rel': '2024-06', 'plat': '安卓'}, {'k': 'ios_5', 'n': 'Bravo', 'rv': 3000, 'rel': '2025-07', 'plat': 'iOS'},
    {'k': 'ios_6', 'n': 'Charlie', 'rv': 1000, 'rel': '2025-08', 'plat': 'iOS'}, {'k': 'ios_7', 'n': 'Ceiling', 'rv': 900000, 'fl': True, 'rel': '2026-01', 'plat': 'iOS'},
    {'k': 'ios_8', 'n': 'Unknown', 'rel': '2026-02', 'plat': 'iOS'}]}
WAVE_TEXT = '赛道:角色聊天(key=play_a)\n\n## 深度分析精简版:别再套壳\n钱很集中。\n\n核心指标:x\n- Alpha(play_a) · 在投 5 条广告 · 有调查稿\n更早的同类:Zeta'


def sheet_of(key, record=''):
    name, maker, money = APPS[key]
    return '\n'.join(['# %s(%s · %s)key=%s' % (name, maker, 'App Store' if key.startswith('ios') else 'Google Play', key), '一句话:一句 · 品类 健康', '', '## 核心指标', money,
                      '上架 2025-05-21(589 天) · 评分 4.89(3,009 个,近 30 天新增 250) · 免费下载', '', '## 赛道与跟进格局', '不在我们归出的任何一条赛道里', record])


def compared(keys):
    """What compare_apps answers for up to three keys."""
    line = lambda title, f: '| %s | %s |' % (title, ' | '.join(f(k) for k in keys))
    return '\n'.join(['# 竞品并排对比', '', line('维度', lambda k: '[%s](https://stringers.io/appdb/#app/%s)' % (APPS[k][0], k)), '|---' * (len(keys) + 1) + '|', line('开发者体量', lambda k: APPS[k][1] + ' (2个App)'),
                      line('主力市场(Top3)', lambda k: '市场 ' + k), line('投放状态', lambda k: '在投 1 条'), '']
                     + ['## %s（`%s` · 详情页 x）\n近期 1–2 星真实差评：\n- too much %s\n' % (APPS[k][0], k, k) for k in keys]) + '\n分析提示：x'


class Harness(shared.Harness):
    """compare.py against the made-up service of test_validate.py."""

    def load(self):
        self.box = load_script('compare.py')
        self.box.tool.parser = self.box.parser                  # as the script does when it is run
        return self.box.tool

    def setUp(self):
        super().setUp()
        self.record, self.ads = {}, []
        self.kit.fetch_bytes = self.page
        self.answers.update(get_app=lambda a: sheet_of(a['key'], self.record.get(a['key'], '')) if a['key'] in APPS else '没有', compare_apps=lambda a: compared(a['keys']),
                            search_apps=lambda a: 'x\n\n' + '\n'.join(row(i, APPS[k][0], '健康 · App Store · %s · 评分 4.8(100) · %s · key=%s' % (APPS[k][2].split('(')[0].replace('月收入', '月入'), APPS[k][1], k))
                                                                       for i, k in enumerate((k for k in APPS if a['query'].split(':')[0].lower() in APPS[k][0].lower()), 1)))

    def page(self, url, headers=None, timeout=0):
        if url.startswith('https://cdn.test/'):
            return png()
        if 'itunes.apple.com/lookup' in url and 'entity=' not in url:
            app = re.search(r'id=(\d+)', url).group(1)
            return json.dumps({'results': [{'trackId': int(app), 'artistId': 9, 'releaseDate': '2025-05-21T00:00:00Z', 'description': ABOUT, 'screenshotUrls': ['https://cdn.test/s.png']}]}).encode()
        if 'play.google.com/store/apps/details' in url:
            return '<div data-g-id="description">Stories &amp; you<br>Play is free<br><b>Diamonds</b> are sold</div>'.encode()
        return b'{}'

    def download(self, url, timeout=0, payload=None, key=None, seen=None):
        tool, args = payload['tool'], dict(payload['args'])
        with self.guard:
            self.calls.append((tool, args))
            if tool == 'social_lookup':
                self.lookups.append(args)
        if tool == 'social_lookup':
            return json.dumps({'status': 'ok', 'action': args['action'], 'cached': self.cached, 'credits_used': 0 if self.cached else self.credits, 'data': {'searchResults': self.ads, 'searchResultsCount': 7, 'posts': [shared.POST]}})
        answer = self.answers.get(tool, '没有命中')
        if isinstance(answer, Exception):
            raise answer
        return answer(args) if callable(answer) else answer

    def asked(self, tool):
        return [a for t, a in self.calls if t == tool]

    def table(self, out):
        return {c[0]: c[1:] for c in ([x.strip() for x in line.strip('|').split('|')] for line in out.split('\n') if line.startswith('| '))}


def ad(n, days, link):
    return {'ad_archive_id': n, 'page_name': 'Somebody', 'start_date': 1790000000 - days * 86400, 'snapshot': {'title': 'Ad %d' % n, 'body': {'text': 'words %d' % n}, 'link_url': link, 'images': [{'resized_image_url': 'https://cdn.test/ad%d.png' % n}]}}


class TestStoreDescription(Harness):
    def test_the_opening_and_the_lines_on_price_are_printed_and_all_of_it_is_kept(self):
        out, err, code = self.run_tool('app', PILL)
        self.assertEqual(code, 0, err)
        part = out[out.index('## Its own description on the App Store'):].split('\n\n')[0]
        for words in ('Meet your new self-care best friend!', 'All core features are FREE, no ads.', 'Plus is a subscription.', 'data/description-%s.txt' % PILL):
            self.assertIn(words, part)
        self.assertNotIn('Buried and dull', part)                       # past the opening and not about money: in the file only
        self.assertNotIn('https://finch.test/', part)
        self.assertEqual(read(self.dir, 'data', 'description-%s.txt' % PILL).strip(), ABOUT)

    def test_google_play_is_read_from_its_page_as_plain_text(self):
        out, err, code = self.run_tool('app', TIPSY)
        self.assertEqual(code, 0, err)
        self.assertIn('## Its own description on Google Play', out)
        self.assertEqual(read(self.dir, 'data', 'description-%s.txt' % TIPSY), 'Stories & you\nPlay is free\nDiamonds are sold\n')

    def test_reading_it_costs_no_second_look_at_the_store(self):
        urls, page = [], self.kit.fetch_bytes
        self.kit.fetch_bytes = lambda url, headers=None, timeout=0: urls.append(url) or page(url)
        fetch = self.kit.store
        self.run_tool('app', PILL)
        self.assertEqual(len([u for u in urls if 'lookup' in u and 'entity=' not in u]), 1)
        self.assertIs(self.kit.store, fetch)                            # and the shared lookup is put back

    def test_the_research_is_credited(self):
        self.answers['get_app'] = lambda a: sheet_of(a['key']) + '\n## 调查稿\n' + '一个人做的吃药提醒。' * 40
        out, _, _ = self.run_tool('app', PILL)
        self.assertIn('## Research published by Stringers, credit it as theirs, ', out)


class TestSideBySide(Harness):
    def test_four_apps_are_asked_for_in_two_batches_and_none_is_lost(self):     # compare_apps takes three at a time
        out, err, code = self.run_tool('compare', FINCH, PILL, TOLAN, TIPSY)
        self.assertEqual(code, 0, err)
        self.assertEqual([a['keys'] for a in self.asked('compare_apps')], [[FINCH, PILL, TOLAN], [TOLAN, TIPSY]])
        self.assertEqual(self.table(out)['top markets'], ['市场 ' + k for k in (FINCH, PILL, TOLAN, TIPSY)])
        for key in (FINCH, PILL, TOLAN, TIPSY):
            self.assertEqual(out.count('- too much %s\n' % key), 1)
        self.assertNotIn('分析提示', out)
        self.assertEqual((self.trace()[-1]['cmd'], self.trace()[-1]['rows']), ('compare', 4))

    def test_two_or_three_apps_are_one_batch(self):
        for keys in ([PILL, TIPSY], [PILL, TOLAN, TIPSY]):
            self.calls.clear()
            self.run_tool('compare', *keys, keep=False)
            self.assertEqual([a['keys'] for a in self.asked('compare_apps')], [keys])

    def test_both_stores_are_added_up(self):
        out, err, _ = self.run_tool('compare', FINCH, PILL)
        table = self.table(out)
        self.assertEqual(table['keys'], ['%s + %s' % (FINCH, FINCH_PLAY), PILL], err)
        self.assertEqual(table['revenue a month'], ['$3M (iOS $1.4M + Android $1.6M)', '$32K (iOS $32K)'])
        self.assertEqual(table['revenue per download of the month'][0], '$10.00')

    def test_a_ceiling_is_marked_and_never_added(self):
        out, _, _ = self.run_tool('compare', TOLAN, PILL)
        table = self.table(out)
        self.assertEqual((table['revenue a month'][0], table['revenue per download of the month'][0]), ('? (iOS ≤$900)', '?'))
        app = lambda money, ceiling: {'store': 'ios', 'revenue': money, 'ceiling': ceiling, 'revenue_range': [], 'downloads': 10, 'stars': 4, 'ratings': 1, 'ratings30': 1, 'growth30': None, 'launched': None}
        self.assertTrue(self.box.add_up([app('$2K', False), app('$900K', True)])['revenue'].startswith('$2K ('))

    def test_two_to_four_apps(self):
        for keys in ([PILL], [FINCH, FINCH_PLAY, PILL, TOLAN, TIPSY]):
            _, err, code = self.run_tool('compare', *keys)
            self.assertEqual((code, 'two to four apps' in err), (2, True))
        self.assertEqual(self.calls, [])

    def test_a_name_means_the_biggest_app_that_starts_with_it(self):
        self.assertEqual(self.box.known_as('Finch')[0], FINCH_PLAY)
        self.assertIn('Others: Finch: Self-Care Pet [%s]' % FINCH, self.box.known_as('Finch')[1])


class TestNiche(Harness):
    def test_every_player_is_listed_and_a_ceiling_stays_out_of_the_shares(self):
        self.answers['get_wave'] = lambda a: json.dumps(WAVE) if a.get('format') == 'json' else WAVE_TEXT
        out, err, code = self.run_tool('wave', 'play_a')
        self.assertEqual(code, 0, err)
        self.assertIn('## Data, all 5 players, biggest first: $10K a month together, as of 2026-12-31', out)
        self.assertIn('1. $6K a month · 2024-06 · 安卓 · Alpha [play_a] · 在投 5 条广告 · 有调查稿', out)
        self.assertIn('3. $1K a month · top 3 hold 100% ·', out)
        self.assertIn('- ≤$900K · 2026-01 · iOS · Ceiling [ios_7]', out)
        self.assertIn('- no estimate · 2026-02 · iOS · Unknown [ios_8]', out)
        self.assertNotRegex(out, r'\d\. \$900K')

    def test_what_stringers_published_is_marked_as_its_own(self):
        self.answers['get_wave'] = lambda a: json.dumps(WAVE) if a.get('format') == 'json' else WAVE_TEXT
        out, _, _ = self.run_tool('wave', 'play_a')
        self.assertTrue(out.startswith('## Published by Stringers: '))
        self.assertIn('Credit what you use of it to Stringers (https://stringers.io/appdb/#wave/play_a); it is not your finding', out)
        self.assertLess(out.index('### 深度分析精简版'), out.index('## Data, all'))        # its headings go below ours


class TestAdPictures(Harness):
    def test_the_ads_on_record_are_free_and_kept(self):
        self.record[PILL] = RECORD
        out, err, _ = self.run_tool('app', PILL)
        self.assertIn('## Meta ads running longest\n%s/ad-1.png | ' % PILL, out, err)
        self.assertIn('"A bird that needs you"', out)
        self.assertNotIn('The third one" | ', out)
        self.assertEqual(sorted(x for x in os.listdir(os.path.join(self.dir, 'evidence', PILL)) if x.startswith('ad-')), ['ad-1.png', 'ad-2.png'])
        self.assertEqual(self.lookups, [])

    def test_without_a_record_one_live_search_is_asked_once(self):
        self.ads = [ad(1, 50, 'https://apps.apple.com/us/app/id2222222222'), ad(2, 90, 'https://apps.apple.com/us/app/id999')]
        for _ in range(2):
            out, err, _ = self.run_tool('app', PILL)
            self.assertIn('%s/ad-1.png | ' % PILL, out, err)
            self.assertIn('1 of the first 2 are its own', out)           # the ad of a stranger is counted, not shown
            self.assertNotIn('"Ad 2"', out)
        self.assertEqual([x['action'] for x in self.lookups], ['meta_ads_search'])

    def test_finding_none_is_not_proof_of_none(self):
        out, _, _ = self.run_tool('app', PILL)
        self.assertIn('which is not proof of "no ads"', out)

    def test_a_plain_word_is_searched_with_ai(self):
        app = lambda name: [{'name': name, 'developer': 'X', 'site': ''}]
        self.assertEqual(self.box.ad_words(app('Pocket: AI Note Taker')), 'Pocket AI')
        self.assertEqual(self.box.ad_words(app('Pill Buddy: Cute Med Reminders')), 'Pill Buddy')


class TestBudget(Harness):
    def used(self):
        return json.loads(read(self.dir, 'budget.json'))['used']

    def test_the_folder_stops_at_25_credits(self):
        for i in range(27):
            out, err, code = self.run_tool('social', 'reddit_search', '--arg', 'query=q%d' % i)
            self.assertEqual(code, 0, err)
        self.assertIn('the budget of 25 credits is spent', out)
        self.assertEqual((len(self.lookups), self.used()), (25, 25))

    def test_ad_pictures_leave_credits_for_the_agent(self):
        for i in range(25 - self.box.OWN_CREDITS):
            self.run_tool('social', 'reddit_search', '--arg', 'query=q%d' % i)
        out, _, _ = self.run_tool('app', PILL)
        self.assertIn('the credits left are for your own lookups', out)
        self.assertEqual(self.used(), 25 - self.box.OWN_CREDITS)


class TestExitCodes(Harness):
    def test_a_failed_lookup_is_2_and_no_empty_market(self):
        self.answers['search_apps'] = OSError('down')
        out, err, code = self.run_tool('apps', 'pet')
        self.assertEqual((out, code), ('', 2))
        self.assertTrue(err.startswith('compare.py: '))                  # the shared code speaks in the name of this script
        self.assertIn('not an empty market', err)

    def test_the_quota_is_3(self):
        self.answers['search_apps'] = self.kit.birds.stringers.Failure('the quota is used up', 3)
        _, err, code = self.run_tool('apps', 'pet')
        self.assertEqual((code, err.startswith('compare.py: ')), (3, True), err)

    def test_a_malformed_key_is_3(self):
        os.environ['STRINGERS_API_KEY'] = 'bad key\nwith a break'
        _, err, code = self.run_tool('apps', 'pet')
        self.assertEqual(code, 3, err)

    def test_an_app_nobody_has_is_said(self):
        self.answers.update(search_apps='没有', get_app=shared.MISSING)
        out, _, code = self.run_tool('compare', 'mytonee', PILL)
        self.assertEqual(code, 0)
        self.assertIn('Fewer than two apps were found', out)

    def test_the_key_is_never_printed_or_kept(self):
        self.answers['search_apps'] = shared.SEARCH.replace('跟唱', KEY)
        out, err, _ = self.run_tool('apps', 'sing')
        self.assertNotIn(KEY, out + err + ''.join(read(self.dir, 'data', x) for x in os.listdir(os.path.join(self.dir, 'data'))) + read(self.dir, 'trace.jsonl'))

    def test_several_countries_are_asked_one_by_one(self):
        self.run_tool('aso', 'pill reminder', '--country', 'us,jp')
        self.assertEqual([a['country'] for a in self.asked('check_aso_keywords')], ['us', 'jp'])


class TestReport(unittest.TestCase):
    BOARD = {'lang': 'zh', 'topic': 'AI 陪伴', 'title': 'AI 陪伴还能进', 'call': '换个做法', 'tone': 'change', 'verdict': '让**一个角色**管一件事',
             'facts': [{'label': '新进的', 'value': '0 / 11', 'note': '过 $1K'}, {'label': 'Pill Buddy', 'value': '$32K', 'note': '估算'}],
             'sections': [{'heading': '五种赢法', 'md': '正文'}, {'heading': '切口', 'md': '1. 先测'}], 'gaps': ['看不到续费率']}

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        for name in ('ios_1/ad-1.png', 'ios_1/store-ios-1.png', 'icons/ios_1111111111.png'):
            os.makedirs(os.path.dirname(os.path.join(self.dir, 'evidence', name)), exist_ok=True)
            with open(os.path.join(self.dir, 'evidence', name), 'wb') as f:
                f.write(png())

    def make(self, **more):
        with open(os.path.join(self.dir, 'compare.json'), 'w', encoding='utf-8') as f:
            json.dump(dict(self.BOARD, **more), f, ensure_ascii=False)
        out, err, self.code, tool = io.StringIO(), io.StringIO(), 0, load_script('compare-report.py')
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['compare-report.py', self.dir]):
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
        self.assertIn('<title>AI 陪伴还能进 · 赛道机会</title>', page)
        body = page[page.index('<main>'):]
        order = [body.index(x) for x in ('赛道机会报告', '<h1>AI 陪伴还能进</h1>', '<b>赛道</b>AI 陪伴</p>', '<span class="call">换个做法</span>', '0 / 11', '>五种赢法', '>切口', '看不到续费率')]
        self.assertEqual(order, sorted(order))
        self.assertEqual(self.out.splitlines()[-2:], ['report.html: ' + os.path.join(self.dir, 'report.html'), 'opened: no'])
        self.assertIn('Where the opening is', self.make(lang='en'))

    def test_pictures_and_ads_stand_in_the_text(self):
        page = self.chapter('[[fig: ios_1/ad-1.png, ios_1/store-ios-1.png, gone.png | 广告和**商店图**]]\n\n[[compare: ios_1/ad-1.png | 广告说的 | ios_1/store-ios-1.png | 打开看到的 | 说明]]')
        self.assertIn('src="evidence/ios_1/ad-1.png"', page)
        self.assertIn('<figcaption>广告和<b>商店图</b></figcaption>', page)
        self.assertEqual(page.count('<div class="half">'), 2)
        self.assertIn('no such picture in evidence/, left out: gone.png', self.out)

    def test_a_drawing_is_cleaned(self):
        page = self.chapter('```svg 图注\n<svg viewBox="0 0 760 90" onload="alert(1)"><script>alert(2)</script><foreignObject><div>x</div></foreignObject><image href="http://x.test/y.png"/>'
                            '<rect width="10" height="10" fill="#166534" onclick="x()"/><text x="20" y="50">$300K</text></svg>\n```')
        drawn = page[page.index('<div class="draw"'):]
        drawn = drawn[:drawn.index('</svg>')].lower()
        for bad in ('script', 'onload', 'onclick', 'foreignobject', 'x.test', '<image'):
            self.assertNotIn(bad, drawn)
        self.assertIn('fill="#166534"', drawn)
        self.assertIn('$300k', drawn)

    def test_no_buttons_beyond_reading_and_no_box_for_a_leader(self):
        for lang in ('zh', 'en'):
            page = self.make(lang=lang, leader_in_wedge={'name': 'BIGGEST'}, leader='BIGGEST')
            for gone in ('复制给 Agent', 'Copy for Agent', 'clipboard', 'class="btn"', 'BIGGEST'):
                self.assertNotIn(gone, page)
            self.assertEqual(page[page.index('<header class="top">'):page.index('</header>')].count('<button'), 1)
        self.assertNotIn('leader', read(SCRIPTS, 'compare-report.py'))

    def test_an_app_in_a_table_gets_its_icon(self):
        page = self.chapter('| App | 月入 |\n|---|---|\n| [Pill](https://stringers.io/appdb/#app/ios_1111111111) | $32K |')
        self.assertEqual(page.count('<img class="app-i" src="evidence/icons/ios_1111111111.png"'), 1)

    def test_what_is_wrong_is_said_in_its_own_name(self):
        self.make(title='')
        self.assertEqual(self.code, 2)
        self.assertIn('compare-report.py: compare.json needs fixing', self.err)
        self.assertIn('"title" is missing', self.err)
        self.assertNotIn('validate', self.err)
        self.assertFalse(os.path.exists(os.path.join(self.dir, 'report.html')))

    def test_help_shows_every_field_and_block(self):
        for flag in ('--help', '-h'):
            done = subprocess.run([sys.executable, os.path.join(SCRIPTS, 'compare-report.py'), flag], capture_output=True, text=True, encoding='utf-8', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
            self.assertEqual((done.returncode, done.stderr), (0, ''))
            for words in list(self.BOARD) + ['[[fig: ', '[[compare: ', '```svg', 'go | change | careful | stop', '--no-open']:
                self.assertIn(words, done.stdout)

    def test_the_chart_in_the_help_can_be_drawn_as_it_stands(self):
        sample = re.search(r'<svg.*</svg>', load_script('compare-report.py').__doc__).group(0)
        self.assertIn('$300K', self.chapter('```svg x\n%s\n```' % sample).split('<main>')[1])
        self.assertEqual(self.code, 0)


class TestSheet(unittest.TestCase):
    """tools/compare.md and the two scripts agree."""

    def setUp(self):
        self.text = read(SKILL, 'tools', 'compare.md')

    def test_every_command_on_the_sheet_exists_and_the_other_way_round(self):
        parser = load_script('compare.py').parser()
        commands = set(next(a for a in parser._actions if a.dest == 'cmd').choices)
        self.assertEqual(set(re.findall(r'`([a-z][a-z-]*) (?:"<|<)', self.text)), commands)

    def test_parts_and_the_bar(self):
        self.assertEqual(re.findall(r'^## .*$', self.text, re.M), ['## What you have', '## The bar', '## Hand it over'])
        self.assertTrue(self.text.startswith('# `/compare` — '))
        for words in ('would actually base an entry decision on', 'name the closest precedents, including those that tried it and stayed small', 'say so plainly', 'with a judgement of your own'):
            self.assertIn(words, self.text)

    def test_figures_match_the_script(self):
        tool = load_script('compare.py')
        self.assertIn('%d credits a job' % tool.kit.BUDGET, self.text)
        for text in (self.text, tool.__doc__):
            self.assertIn('2.6M+ apps', text)
        self.assertIn('`≤` is a ceiling', self.text)
        self.assertIn('(../references/data-layer.md)', self.text)

    def test_the_sample_json_names_what_the_report_reads(self):
        sample = json.loads(re.search(r'```json\n(.*?)\n```', self.text, re.S).group(1))
        self.assertEqual(set(sample), set(TestReport.BOARD))
        self.assertEqual(set(sample['tone'].split('|')), set(load_script('compare-report.py').view.TONES))


if __name__ == '__main__':
    unittest.main()
