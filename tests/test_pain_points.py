"""/pain-points: the data box (pain-points.py), its report (pain-points-report.py) and the sheet that names them (pain-points.md). Offline."""
import contextlib
import datetime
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
import urllib.error
import urllib.parse

import test_validate as shared

ROOT, SKILL, SCRIPTS = shared.ROOT, shared.SKILL, shared.SCRIPTS
read, load_script, png, row = shared.read, shared.load_script, shared.png, shared.row

APP = '1111111111'
KEY = 'ios_' + APP
TODAY = datetime.date.today()
ago = lambda days: (TODAY - datetime.timedelta(days=days)).isoformat()
LONGER = ' It is the app I open every day in the kitchen and I have paid for it since the very first version came out, so please take this as praise and not as a rant from somebody who has just arrived here.'


def entry(n, stars, text, days=10, version='5.2', likes=0, title='T'):
    label = lambda x: {'label': str(x)}
    return {'id': label(n), 'im:rating': label(stars), 'title': label(title), 'content': label(text), 'updated': label(ago(days) + 'T10:00:00-07:00'), 'im:version': label(version), 'im:voteSum': label(likes), 'author': {'name': label('SECRET NAME')}}


FEED = [entry(1, 3, 'I wish I could share the grocery list with my wife.' + LONGER, version='5.1'), entry(2, 1, 'It crashes.'), entry(3, 1, 'They charged me after the free trial, I want a refund, this is a scam and nobody answers my mails.'),
        entry(4, 1, 'The new update removed folders, so I switched to Mela and will not come back to this one.'), entry(5, 2, 'No way to share the grocery list.' + LONGER, days=40, version='5.0'), entry(6, 5, 'Love it.'),
        entry(7, 4, 'The grocery list cannot be shared with my family.' + LONGER, days=900, version='4.1', likes=31), entry(8, 4, 'Good.')]
def listing(x):
    return {'userReviewId': x['id']['label'], 'rating': x['im:rating']['label'], 'title': x['title']['label'], 'body': x['content']['label'], 'date': x['updated']['label'][:10] + 'T17:00:00Z', 'voteSum': x['im:voteSum']['label'], 'name': 'SECRET NAME'}


LOOKUP = {'kind': 'software', 'trackId': int(APP), 'trackName': 'Simply Cook: Recipes', 'description': 'Keeps recipes.', 'userRatingCount': 88120, 'averageUserRating': 4.71, 'primaryGenreName': 'Food & Drink', 'releaseDate': '2019-09-14T00:00:00Z',
          'currentVersionReleaseDate': '2026-12-24T00:00:00Z', 'version': '5.2', 'artistName': 'Simply Ltd', 'artistId': 77, 'trackViewUrl': 'https://apps.apple.com/us/app/x/id' + APP, 'artworkUrl512': 'https://cdn.test/icon.png',
          'screenshotUrls': ['https://cdn.test/1.png', 'https://cdn.test/2.png', 'https://cdn.test/3.png'], 'ipadScreenshotUrls': ['https://cdn.test/p.png']}
release = lambda v, d, t: '<p><span><!-- HTML_TAG_START -->%s<!-- HTML_TAG_END --> </span></p> <div><span class="a">%s</span> <time datetime="%s" class="a">1d ago</time></div>' % (t, v, d)
PAGE = '"title":"In-App Purchases","leadingText":"Pro yearly","trailingText":"$39.99","shouldAlwaysPresentExpanded"' + release('5.2', '2026-12-24', '- Shared grocery lists &amp; more\n- Bug fixes') + release('5.1', '2026-11-02', 'Bug fixes')
STRINGERS = '\n'.join(['# Simply Cook(Simply Ltd · App Store)key=' + KEY, '一句话:菜谱 · 品类 菜谱', '', '## 核心指标', '月收入 $567K(区间 $100K – $900K) · 月下载 9,102 · 近 30 天增长 +3%', '上架 2019-09-14(2,667 天) · 评分 4.71(88,120 个,近 30 天新增 540) · 免费下载', '',
                       '## 赛道与跟进格局', '不在我们归出的任何一条赛道里', '', '## 同一开发者的其他 App(按估算月入,前 3 个)', '- Simply Cook for Android(play_com.simply.cook · 菜谱 · $90K/月 · 上架 900 天)',
                       '- Simply Sing(ios_2222222222 · 音乐 · $120K/月 · 上架 800 天)', '- Small Thing(ios_3333333333 · 工具 · ≤$900/月 · 上架 90 天)', ''])
ROWS = '搜「recipe」\n\n' + '\n'.join([row(1, 'Recify', '菜谱 · App Store · 月入 $40K · 上架 400 天 · 评分 4.71(8,120) · Recify Ltd · 赛道「菜谱收藏」 · key=ios_4444444444', '存菜谱'),
                                     row(2, 'Tiny Cook', '菜谱 · App Store · 月入上限 $250(没上过畅销榜) · 上架 500 天 · Tiny · key=ios_5555555555', '小')])


class Harness(shared.Harness):
    """pain-points.py against made-up stores and a made-up service."""
    has_key = False

    def load(self):
        self.box = load_script('pain-points.py')
        self.box.tool.parser = self.box.parser                  # as the script does when it is run
        self.box.kit.stringers = self.box.geo.unhindered(self.box.kit.stringers)
        return self.box.tool

    def setUp(self):
        super().setUp()
        self.urls, self.blank, self.shut, self.feeds, self.lists = [], 0, 0, {('us', 1): FEED}, {'us': [listing(x) for x in FEED]}
        self.kit.fetch_bytes = self.page
        self.answers.update(get_app=STRINGERS, search_apps=ROWS, list_apps=ROWS)

    def page(self, url, headers=None, timeout=0):
        with self.guard:
            self.urls.append(url)
            if '/rss/customerreviews/' in url and self.blank > 0:
                self.blank -= 1
                return b'{"feed": {}}'
        if url.startswith('https://cdn.test/'):
            return png()
        parts = urllib.parse.urlsplit(url)
        asked = {k: v[0] for k, v in urllib.parse.parse_qs(parts.query).items()}
        if 'userReviewsRow' in url:
            if self.shut:
                raise urllib.error.HTTPError(url, self.shut, 'x', {}, None)
            country = next(k for k, v in self.box.FRONTS.items() if headers['X-Apple-Store-Front'] == '%d,29' % v)
            start = int(asked['startIndex'])
            rows = sorted(self.lists.get(country, []), key=lambda r: r['date'] if asked['sort'] == '4' else r['voteSum'], reverse=True)
            return json.dumps({'userReviewList': rows[start:start + 200]}).encode()
        if '/rss/customerreviews/' in url:
            country, n = parts.path.split('/')[1], int(re.search(r'page=(\d+)', url).group(1))
            return json.dumps({'feed': {'entry': self.feeds.get((country, n), [])}}).encode()
        if parts.path.endswith('/lookup'):
            return json.dumps({'results': [dict(LOOKUP, trackId=int(i)) for i in asked['id'].split(',')]}).encode()
        if parts.path.endswith('/search'):
            return json.dumps({'results': [LOOKUP, dict(LOOKUP, trackId=9, trackName='Simply Cook Lite', userRatingCount=3), dict(LOOKUP, trackId=8, trackName='Other', userRatingCount=999999)]}).encode()
        return PAGE.encode() if parts.netloc == 'apps.apple.com' else b'{}'

    def good(self, *args):
        out, err, code = self.run_tool(*args)
        self.assertEqual(code, 0, err)
        return out

    def reviews(self):
        return {r['id']: r for r in json.loads(read(self.dir, 'data', 'reviews-%s.json' % KEY))['rows']}


class TestReviews(Harness):
    def part(self, out, n):
        return next(x for x in out.split('\n## ') if x.startswith('%d. ' % n))

    def test_the_telling_ones_come_first_and_each_has_its_id(self):
        out = self.good('reviews', KEY)
        self.assertIn('[r1] 3★ %s v5.1 us' % ago(10), self.part(out, 1))
        self.assertIn('[r5] 2★', self.part(out, 2))
        self.assertIn('[r4] 1★', self.part(out, 3))
        self.assertIn('#worse #rival', self.part(out, 3))
        self.assertIn('[r7] 4★ %s v4.1 us +31' % ago(900), self.part(out, 4))           # old, and many agreed
        for other in ('[r2]', '[r3]', '[r8]'):                                          # a crash, a charge, "Good.": not shown, never hidden
            self.assertNotIn(other, out)
            self.assertIn(other, read(self.dir, 'data', 'reviews-%s.txt' % KEY))

    def test_the_noise_is_counted_aloud(self):
        out = self.good('reviews', KEY)
        self.assertIn('8 reviews read, 7 of them from the last 365 days', out)
        self.assertIn('| 1★ | 3 |', out)
        self.assertRegex(out, r'Likely noise, asking for nothing: 1★ 100% \(2 money or breakdowns, 1 short and general, of 3\); 3-4★ 50% ')

    def test_words_are_kept_as_they_are_and_names_are_not_kept(self):
        self.good('reviews', KEY)
        self.assertEqual(self.reviews()['r1']['text'], 'I wish I could share the grocery list with my wife.' + LONGER)
        self.assertNotIn('SECRET NAME', read(self.dir, 'data', 'reviews-%s.json' % KEY) + read(self.dir, 'data', 'reviews-%s.txt' % KEY))

    def test_the_feed_adds_the_version_and_the_release_notes_stand_in_for_it(self):
        self.assertNotIn('versions:', self.good('reviews', KEY))
        self.assertEqual(self.reviews()['r1']['version'], '5.1')
        shutil.rmtree(self.dir)
        self.feeds = {}                                         # blank for hours, as it is at times
        self.lists['us'].append(dict(self.lists['us'][0], userReviewId='90', body='Needs folders, please.' + LONGER, date='2026-11-20T00:00:00Z'))
        out = self.good('reviews', KEY)
        self.assertIn('versions: 0 of 9 as the reviewer had them', out)
        self.assertRegex(out, r'\[r90\] 3★ 2026-11-20 ~v5\.1 us')
        self.assertLess(len([u for u in self.urls if '/rss/' in u]), 50)
        self.assertEqual((self.reviews()['r90']['version'], self.reviews()['r90']['near']), ('', '5.1'))

    def test_blank_answers_are_asked_for_again_under_a_fresh_address(self):
        self.blank = 9
        self.good('reviews', KEY)
        self.assertEqual(self.reviews()['r1']['version'], '5.1')
        asked = [u for u in self.urls if '/rss/customerreviews/' in u]
        self.assertEqual(len(asked), len(set(asked)))

    def test_a_long_list_is_read_to_its_end_or_to_the_limit(self):
        self.feeds = {}
        self.lists = {'us': [listing(entry(1000 + n, 4, 'Nice %d' % n)) for n in range(450)]}
        self.assertIn('450 reviews read', self.good('reviews', KEY))
        self.lists = {'us': [listing(entry(1000 + n, 4, 'Nice %d' % n)) for n in range(2600)]}
        shutil.rmtree(self.dir)
        self.assertIn('US newest: 1000,', self.good('reviews', KEY))

    def test_when_the_list_is_closed_the_feed_answers_and_when_both_are_nothing_is_called_empty(self):
        self.shut = 503
        self.assertIn('[r1]', self.good('reviews', KEY))
        shutil.rmtree(self.dir)
        self.feeds = {}
        self.assertIn('none came (HTTP 503), which is not "no reviews"', self.good('reviews', KEY))
        self.assertFalse(os.path.exists(os.path.join(self.dir, 'data', 'reviews-%s.json' % KEY)))        # the next run asks again

    def test_apple_is_left_alone_when_it_says_so(self):
        def busy(url, headers=None, timeout=0):
            raise urllib.error.HTTPError(url, 429, 'slow', {}, None)
        self.kit.fetch_bytes = busy
        self.assertIn('none came (HTTP 429)', self.good('reviews', KEY))

    def test_saved_reviews_are_used_again_and_a_new_country_is_added(self):
        self.good('reviews', KEY)
        before = len(self.urls)
        self.good('reviews', KEY)
        self.assertEqual(len(self.urls), before)
        self.lists['gb'] = [listing(entry(70, 3, 'Needs metric units.' + LONGER))]
        out = self.good('reviews', KEY, '--country', 'us,gb')
        self.assertIn('[r70]', out)
        self.assertEqual(self.reviews()['r70']['country'], 'gb')
        self.assertIn('r1', self.reviews())

    def test_grep_counts_people_time_and_versions(self):
        self.good('reviews', KEY)
        out = self.good('reviews', 'all', '--grep', 'grocery list')
        self.assertIn('3 people of 7 (1-4 stars)', out)
        self.assertIn('first %s, last %s, 2 in the last 365 days | 3 versions, v4.1 to v5.1' % (ago(900), ago(10)), out)
        self.assertIn('nobody among 7', self.good('reviews', KEY, '--grep', 'zebra'))
        self.assertIn('1 people of 7', self.good('reviews', KEY, '--grep', 'mela'))
        self.assertIn('nobody among 7', self.good('reviews', KEY, '--grep', '(crashes'))               # no pattern: taken as it stands

    def test_google_play_by_package_with_thumbs(self):
        self.kit.read_play_reviews = lambda package, stars, room: [{'stars': stars, 'title': '', 'text': 'Please add folders. %d' % stars, 'likes': 44, 'date': ago(5), 'store': 'play', 'id': 'u-%d' % stars, 'version': None}]
        out = self.good('reviews', 'com.example.app')
        self.assertIn('[play_com.example.app]', out)
        self.assertEqual(len(re.findall(r'\[p[0-9a-f]{10}\] \d★ \S+ us \+44', out)), 4)
        self.assertIn('say nothing about the share of stars', out)
        self.assertNotRegex(out, r'\] 5★')
        self.assertRegex(self.good('reviews', 'com.example.app', '--all-stars'), 'say nothing')

    def test_with_a_key_the_library_is_added_and_without_one_it_is_not_asked(self):
        self.good('reviews', KEY)
        self.assertEqual(self.calls, [])                       # no call of the 50 is spent on reviews
        os.environ['STRINGERS_API_KEY'] = shared.KEY
        shutil.rmtree(self.dir)
        self.answers['get_app'] = '# x\n\n## 用户评论\n- [%s · 3★ · v5.0] 「Folders」I still want folders for my recipes\n' % ago(200)
        self.assertRegex(self.good('reviews', KEY), r'Stringers library: 1, shortened')
        self.assertEqual(self.calls[0], ('get_app', {'key': KEY, 'sections': 'reviews,release_notes', 'review_max_rating': 4, 'review_days': 365}))


class TestApps(Harness):
    def test_by_meaning_or_by_words_in_one_call(self):
        out = self.good('apps', 'save recipes', '--rev-min', '100')
        self.assertEqual(self.calls, [('search_apps', {'rev_min': 100.0, 'query': 'save recipes', 'limit': 30})])
        self.assertIn('[ios_5555555555] Tiny Cook — 小 | ≤$250 ceiling, not income · since %s' % ago(500)[:7], out)
        self.assertIn('niche: 菜谱收藏', out)
        self.good('apps', 'save recipes|recipe keeper', '--sort', 'newest', '--rev-max', '1000')
        self.assertEqual(self.calls[1], ('list_apps', {'rev_max': 1000.0, 'keywords': 'save recipes|recipe keeper', 'scope': 'all', 'sort': 'newest', 'limit': 30}))

    def test_when_the_calls_are_used_up_apple_still_answers(self):
        self.box.geo.SPENT.append('x')
        out = self.good('apps', 'simply cook', '--sort', 'ratings')
        self.assertIn('income is unknown here, which is not "none"', out)
        self.assertLess(out.index('Other'), out.index('Simply Cook Lite'))
        self.assertIn('which is not "earns nothing"', self.good('app', KEY))


class TestApp(Harness):
    def test_income_publisher_releases_and_prices(self):
        out = self.good('app', KEY)
        self.assertEqual(self.calls[0][1]['sections'], 'wave,release_notes,developer,description,research')
        self.assertEqual(len(self.calls), 1)
        for words in ('$567K', '2 other apps on record, together $120K a month', 'the same app in the other store: Simply Cook for Android [play_com.simply.cook] $90K a month', 'Pro yearly $39.99', '2 releases on record, 2026-11-02 to 2026-12-24', '- v5.2 2026-12-24: Shared grocery lists & more / Bug fixes'):
            self.assertIn(words, out)
        known = json.loads(read(self.dir, 'data', 'apps.json'))[KEY]
        self.assertEqual((known['name'], known['revenue'], known['others_income'], known['launched']), ('Simply Cook: Recipes', '$567K', 120000, '2019-09-14'))

    def test_was_it_ever_fixed(self):
        out = self.good('app', KEY, '--grep', 'share')
        self.assertIn('## Releases that speak of "share": 1; 2 releases on record', out)
        self.assertNotIn('Bug fixes', out)
        self.assertIn('no proof that nothing was done', self.good('app', KEY, '--grep', 'zebra'))

    def test_a_name_is_the_app_with_the_most_ratings_that_starts_with_it(self):
        out = self.good('app', 'Simply Cook')
        self.assertIn('took Simply Cook: Recipes [%s]. Others: Simply Cook Lite [ios_9]' % KEY, out)
        self.assertIn('No app called "Nope"', self.good('app', 'Nope'))

    def test_a_search_row_never_replaces_what_was_read(self):
        self.good('app', KEY)
        self.answers['search_apps'] = ROWS.replace('ios_4444444444', KEY)
        self.good('apps', 'x y z')
        self.assertEqual(json.loads(read(self.dir, 'data', 'apps.json'))[KEY]['revenue'], '$567K')

    def test_pictures(self):
        out = self.good('screenshots', KEY, '--limit', '2')
        for name in ('icon', 'store-ios-1', 'store-ios-2', 'store-ipad-1'):
            self.assertIn('%s/%s.png' % (KEY, name), out)
            self.assertTrue(os.path.exists(os.path.join(self.dir, 'evidence', KEY, name + '.png')))
        self.assertNotIn('store-ios-3', out)


class TestReport(unittest.TestCase):
    BOARD = {'lang': 'zh', 'topic': '菜谱管理', 'title': '先做共享清单', 'call': '先小范围测', 'tone': 'careful', 'verdict': '痛点是真的。', 'facts': [{'label': '评论', 'value': '8 条', 'note': '美区'}],
             'sections': [{'heading': '共享清单', 'md': '正文'}, {'heading': '怎么测', 'md': '两周。'}], 'gaps': ['看不到付费转化']}
    REVIEW = {'id': 'r1', 'stars': 3, 'title': 'So <close>', 'text': 'I wish I could share the list & more.', 'date': '2026-12-20', 'version': '5.1', 'likes': 7, 'country': 'us', 'store': 'ios', 'by': 'recent'}

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        os.makedirs(os.path.join(self.dir, 'data'))
        os.makedirs(os.path.join(self.dir, 'evidence', 'icons'))
        with open(os.path.join(self.dir, 'evidence', 'icons', 'ios_1.png'), 'wb') as f:
            f.write(png())
        self.keep('data/reviews-ios_1.json', {'key': 'ios_1', 'name': '', 'rows': [self.REVIEW, dict(self.REVIEW, id='r2', stars=1, text='x' * 400, version='', near='5.0')]})
        self.keep('data/reviews-play_a.b.json', {'key': 'play_a.b', 'name': 'B', 'rows': [dict(self.REVIEW, id='p3', by='relevant')]})
        self.keep('data/apps.json', {'ios_1': {'read': True, 'name': 'Alpha <b>', 'developer': 'Big Co', 'launched': '2024-04-01', 'revenue': '$979K', 'ceiling': False, 'others_income': 250000, 'twin': [{'key': 'play_a.b', 'revenue': '$40K', 'ceiling': False}], 'stars': 4.7, 'ratings': 1234},
                                     'ios_2': {'read': True, 'name': 'Beta', 'developer': 'Solo', 'launched': '2025-08-01', 'revenue': '$353', 'ceiling': True, 'others_income': 0}, 'ios_3': {'name': 'Only searched'}})

    def keep(self, name, data):
        with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)

    def make(self, **more):
        self.keep('pain-points.json', dict(self.BOARD, **more))
        out, err, self.code, tool = io.StringIO(), io.StringIO(), 0, load_script('pain-points-report.py')
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['pain-points-report.py', self.dir]):
            try:
                tool.main()
            except SystemExit as exc:
                self.code = exc.code
        self.out, self.err = out.getvalue(), err.getvalue()
        return read(self.dir, 'report.html') if self.code == 0 else ''

    def chapter(self, md):
        return self.make(sections=[{'heading': '第一章', 'md': md}]).partition('<main>')[2]

    def test_the_whole_report(self):
        page = self.make()
        self.assertEqual(self.code, 0, self.err)
        for words in ('<title>先做共享清单 · 差评挖需求</title>', '差评挖需求报告', '<b>范围</b>菜谱管理', '<div class="verdict careful"><span class="call">先小范围测</span>', '看不到付费转化'):
            self.assertIn(words, page)
        self.assertEqual(self.out.splitlines()[-2:], ['report.html: ' + os.path.join(self.dir, 'report.html'), 'opened: no'])
        self.assertNotIn('复制给', page)

    def test_a_quote_is_the_saved_review_word_for_word(self):
        page = self.chapter('前文\n\n[[review: r1 | 想**共享**清单]]\n[[review: r2 | 长]]\n\n后文')
        self.assertIn('<p>想<b>共享</b>清单</p><p class="o"><b>So &lt;close&gt;</b>\nI wish I could share the list &amp; more.</p>', page)
        for words in ('★★★</span>', '2026-12-20', 'v5.1', '约 v5.0（当时最新版）', '>US<', '7 人觉得有用', 'evidence/icons/ios_1.png', 'Alpha &lt;b&gt;'):
            self.assertIn(words, page)
        self.assertEqual((page.count('<div class="says">'), page.count('<div class="say"'), page.count('<details>')), (1, 2, 1))        # together; the long one folds
        self.assertIn('2 reviews quoted (1★ 1, 3★ 1)', self.out)
        self.chapter('[[review: r1]]')
        self.assertIn('quoted without a translation: r1', self.out)

    def test_a_quote_nobody_wrote_stops_the_page(self):
        for md, words in (('[[review: r99 | 编的]]', 'no saved review has the id "r99"'), ('他说 [[review: r1 | x]] 对吧', 'stands on a line of its own')):
            self.chapter(md)
            self.assertEqual(self.code, 2)
            self.assertIn(words, self.err)
            self.assertFalse(os.path.exists(os.path.join(self.dir, 'report.html')))

    def test_those_who_made_it_and_those_who_did_not_stand_side_by_side(self):
        page = self.chapter('```rivals 谁动手了\nwon | ios_1 | 拍照**即记**\nlost | ios_2 | 没有渠道\nother | [Notion](https://notion.so) | 模板\n```')
        for words in ('<h4>谁动手了</h4>', '做成的', '没做起来的', '商店之外的替代', '估收 $979K/月；另一商店同款估收 $40K/月', '估收上限 $353/月', 'Big Co：名下其他 App 合计 $250K/月', 'Solo：名下没有其他有收入的 App', '2024-04-01 上架', '1,234 个评分', '拍照<b>即记</b>', 'href="https://notion.so"'):
            self.assertIn(words, page)
        self.assertIn('1 won, 1 lost, 0 too new, 1 outside the stores', self.out)

    def test_an_app_that_was_not_read_cannot_be_a_rival(self):
        for line, words in (('won | ios_3 | x', 'ios_3 has not been read yet'), ('lost | ios_404 | x', 'ios_404 has not been read yet'), ('maybe | ios_1 | x', 'not "maybe"')):
            self.chapter('```rivals\n%s\n```' % line)
            self.assertEqual(self.code, 2)
            self.assertIn(words, self.err)

    def rival(self, side, launched, **more):
        apps = json.loads(read(self.dir, 'data', 'apps.json'))
        apps['ios_9'] = {'read': True, 'name': 'Gamma', 'developer': 'Solo', 'launched': launched, 'revenue': '$353', 'ceiling': True, 'others_income': 0, **more}
        self.keep('data/apps.json', apps)
        return self.chapter('```rivals\n%s | ios_9 | 没有渠道\n```' % side)

    def test_an_app_younger_than_a_year_has_not_failed(self):
        page = self.rival('lost', ago(120))
        self.assertIn('<div class="early"><span class="side-t">上线未满一年，尚难定论</span>', page)
        self.assertNotIn('没做起来的', page)
        self.assertIn('moved from lost to early', self.out)
        self.assertIn('- Gamma [ios_9], launched ' + ago(120), self.out)
        self.assertIn('0 won, 0 lost, 1 too new', self.out)
        self.assertIn('上线未满一年，尚难定论', self.rival('early', ago(120)))
        self.assertNotIn('moved from', self.out)
        self.assertIn('做成的', self.rival('won', ago(120)))         # earning within months is a fact already
        self.assertEqual(self.code, 0)

    def test_a_young_app_that_earns_has_made_it(self):
        for side in ('early', 'lost'):
            page = self.rival(side, ago(120), revenue='$10K', ceiling=False)
            self.assertIn('<div class="won"><span class="side-t">做成的</span>', page)
            self.assertNotIn('尚难定论', page)
            self.assertIn('so moved to won', self.out)
            self.assertIn('- Gamma [ios_9], launched ' + ago(120), self.out)
            self.assertIn('1 won, 0 lost, 0 too new', self.out)
            self.assertNotIn('from lost to early', self.out)
        self.assertIn('做成的', self.rival('early', ago(120), revenue='$6K', ceiling=False, twin=[{'key': 'play_a.b', 'revenue': '$4.5K', 'ceiling': False}]))     # two stores, one app
        self.rival('won', ago(120), revenue='$50K', ceiling=False)
        self.assertNotIn('moved to won', self.out)               # said so already

    def test_a_young_app_without_proven_income_stays_too_new_to_tell(self):
        for more in ({'revenue': '$9.9K', 'ceiling': False}, {'revenue': '$50K', 'ceiling': True}, {'revenue': '$50K', 'ceiling': False, 'guess': True}, {'revenue': None, 'ceiling': False},
                     {'revenue': '$6K', 'ceiling': False, 'twin': [{'key': 'play_a.b', 'revenue': '$9K', 'ceiling': True}]}):
            self.assertIn('上线未满一年，尚难定论', self.rival('early', ago(120), **more), more)
            self.assertNotIn('moved to won', self.out)
        self.assertIn('没做起来的', self.rival('lost', ago(800), revenue='$50K', ceiling=False))         # past its first year the one who read about it decides
        self.assertIn('尚难定论', self.rival('early', None, revenue='$50K', ceiling=False))              # nor is an unknown launch a young one

    def test_an_app_older_than_a_year_is_not_too_new_to_tell(self):
        self.assertEqual(self.rival('early', ago(800)), '')
        self.assertEqual(self.code, 2)
        self.assertIn('Gamma [ios_9] launched %s, more than a year ago, so it is not "early"' % ago(800), self.err)
        self.assertIn('没做起来的', self.rival('lost', ago(800)))
        self.assertNotIn('moved from', self.out)

    def test_the_year_is_counted_to_the_day_and_an_unknown_launch_is_left_alone(self):
        tool = load_script('pain-points-report.py')

        class Day(datetime.date):
            @classmethod
            def today(cls):
                return cls(2027, 1, 2)
        with unittest.mock.patch.object(tool.datetime, 'date', Day):
            for launched, young in (('2026-01-03', True), ('2026-01-02', False), ('2026-01-01', False), ('2026-02', True), ('2025-12', False), ('2026-01', None), (None, None), ('', None), ('soon', None)):
                self.assertIs(tool.young(launched), young, launched)
        for launched in (None, ''):
            for side, words in (('lost', '没做起来的'), ('early', '尚难定论')):
                self.assertIn(words, self.rival(side, launched))

    def test_charts_from_numbers_and_from_the_saved_stars(self):
        page = self.chapter('```bars 人数\n没有共享清单 | 41 | 41 人\n同步 | 1,200\n```\n\n[[stars: ios_1 | 分布]]')
        for words in ('41 人', '>1,200<', '<figcaption>人数</figcaption>', '<figcaption>分布</figcaption>', '50%', '2 条'):
            self.assertIn(words, page)
        self.assertIn('2 charts', self.out)
        self.assertNotIn('run into each other', self.out)
        self.chapter('[[stars: play_a.b]]')                     # fetched star by star
        self.assertIn('their stars say nothing', self.err)
        self.chapter('```bars\nx | many\n```')
        self.assertIn('is no number', self.err)

    def test_blocks_inside_code_and_markup_stay_text(self):
        page = self.chapter('```\n[[review: r1 | x]]\n```\n\n<img src=x onerror=alert(1)>')
        self.assertIn('[[review: r1 | x]]', page)
        self.assertNotIn('<img src=x', page)

    def test_english(self):
        page = self.make(lang='en', sections=[{'heading': 'H', 'md': '[[review: r1]]\n\n```rivals\nwon | ios_1 | fast\n```'}])
        for words in ('What users ask for and nobody fixes', '7 found this helpful', 'Made it', 'est. $979K a month', 'its other apps make $250K a month'):
            self.assertIn(words, page)
        self.assertNotIn('without a translation', self.out)

    def test_what_is_wrong_is_said_in_its_own_name(self):
        self.make(title='')
        self.assertEqual(self.code, 2)
        self.assertIn('pain-points-report.py: pain-points.json needs fixing', self.err)

    def test_help_shows_every_field_and_block(self):
        done = subprocess.run([sys.executable, os.path.join(SCRIPTS, 'pain-points-report.py'), '--help'], capture_output=True, text=True, encoding='utf-8', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
        self.assertEqual((done.returncode, done.stderr), (0, ''))
        for words in list(self.BOARD) + ['[[review: ', '```rivals', '```bars', '[[stars: ', '[[fig: ', '[[compare: ', '```svg', '--no-open']:
            self.assertIn(words, done.stdout)


class TestSheet(unittest.TestCase):
    """tools/pain-points.md, its command and the scripts agree."""

    def setUp(self):
        self.text = read(SKILL, 'tools', 'pain-points.md')

    def test_every_command_on_the_sheet_exists_and_the_other_way_round(self):
        parser = load_script('pain-points.py').parser()
        commands = set(next(a for a in parser._actions if a.dest == 'cmd').choices)
        self.assertEqual(set(re.findall(r'`([a-z][a-z-]*) (?:"<|<)', self.text)), commands)

    def test_context_and_the_bar(self):
        self.assertTrue(self.text.startswith('# `/pain-points` — '))
        self.assertLessEqual(len(self.text.encode()), 3800)
        self.assertEqual(re.findall(r'^## .*$', self.text, re.M), ['## What you have', '## What we learned', '## The bar', '## Hand it over'])
        for words in ('which pain points are baseline table stakes, which are traps, and which 1–2 wedges are worth testing: real evidence, honest doubts, a judgement on each.', 'never that solving it pays', 'no opportunity scores',
                      '[../references/data-layer.md](../references/data-layer.md)', 'those that made it and those that didn', 'free and unlimited'):
            self.assertIn(words, self.text)
        self.assertNotRegex(self.text, r'(?m)^\d+\. |\bStep \d')        # context, not a procedure

    def test_nothing_points_at_a_private_place(self):
        for name in (('scripts', 'pain-points.py'), ('scripts', 'pain-points-report.py'), ('tools', 'pain-points.md')):
            self.assertNotRegex(read(SKILL, *name), r'(?i)komako\.(?:io|me)|openrouter')
        self.assertNotRegex(read(ROOT, 'commands', 'pain-points.md'), r'(?i)komako\.(?:io|me)')

    def test_the_command_is_the_copy_of_its_neighbour(self):
        body = lambda name: read(ROOT, 'commands', name + '.md').split('---\n', 2)[2].replace(name + '.md', '*')
        self.assertEqual(body('pain-points'), body('angle'))
        self.assertIn('disable-model-invocation: true', read(ROOT, 'commands', 'pain-points.md'))


if __name__ == '__main__':
    unittest.main()
