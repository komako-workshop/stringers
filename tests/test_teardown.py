"""Tests of /teardown: tools/teardown.md, scripts/teardown.py and scripts/teardown-report.py. Standard library only, no network, no quota."""
import concurrent.futures
import contextlib
import importlib.machinery
import importlib.util
import io
import itertools
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
import unittest.mock
import urllib.error
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, 'skills', 'stringers')
SCRIPTS = os.path.join(SKILL, 'scripts')
KEY = 'wt_test_not_a_real_key'
os.environ['STRINGERS_NO_OPEN'] = '1'      # no test, and no script a test starts, opens a browser

# What social_lookup of the service takes, copied from ACTIONS in its social_lib.py: (parameters, the required ones). It refuses anything else.
ACTIONS = {
    'meta_ads_search': ('query country status search_type cursor', 'query'), 'meta_company_ads': ('page_id country status cursor', 'page_id'), 'meta_ad_detail': ('ad_id', 'ad_id'),
    'meta_ad_transcript': ('ad_id', 'ad_id'), 'tiktok_search': ('query sort_by cursor', 'query'), 'tiktok_profile': ('handle', 'handle'), 'tiktok_profile_videos': ('handle sort_by cursor', 'handle'),
    'tiktok_comments': ('url cursor', 'url'), 'tiktok_transcript': ('url', 'url'), 'youtube_search': ('query', 'query'), 'youtube_channel_shorts': ('handle channel_id cursor', ''),
    'youtube_comments': ('url cursor', 'url'), 'youtube_transcript': ('url', 'url'), 'reddit_search': ('query subreddit sort timeframe cursor', 'query'),
    'reddit_subreddit_posts': ('subreddit sort timeframe cursor', 'subreddit'), 'reddit_post': ('url', 'url'), 'ig_profile': ('handle', 'handle'),
}
ENUMS = {'status': ('ACTIVE', 'INACTIVE', 'ALL'), 'search_type': ('keyword_unordered', 'keyword_exact_phrase'), 'sort': ('relevance', 'hot', 'top', 'new', 'comments'), 'timeframe': ('all', 'year', 'month', 'week', 'day'),
         'sort_by': ('relevance', 'most-liked', 'date-posted', 'latest', 'popular')}
URLS = {'tiktok': r'https://www\.tiktok\.com/@[A-Za-z0-9_.]{1,30}/(video|photo)/\d{8,25}', 'youtube': r'https://www\.youtube\.com/watch\?v=[\w-]{11}', 'reddit': r'https://www\.reddit\.com/r/\w{2,24}/comments/[a-z0-9]{4,12}/'}

AD = {'ad_archive_id': '901', 'page_id': '12345', 'page_name': 'Dosewell', 'is_active': True, 'start_date': 1764547200, 'collation_count': 3, 'publisher_platform': ['INSTAGRAM'],
      'snapshot': {'title': 'Know your level', 'body': {'text': 'See the curve'}, 'cta_text': 'Install now', 'link_url': 'https://apps.apple.com/us/app/id111222333', 'cards': [], 'videos': [{'video_preview_image_url': 'https://cdn.test/ad.jpg'}]}}
CLIP = {'aweme_id': '7300000000000000001', 'desc': 'I use the Dosewell app #ad', 'create_time': 1764547200, 'is_ad': True, 'is_ads': False, 'is_paid_partnership': False, 'statistics': {'play_count': 50000, 'digg_count': 100, 'comment_count': 7, 'share_count': 1},
        'author': {'unique_id': 'maria', 'follower_count': 900}, 'video': {'duration': 15000, 'cover': {'url_list': ['https://cdn.test/tt.jpg']}}}
POST = {'id': 'abc123', 'author': 'ann', 'subreddit': 'dosewell', 'title': 'Dosewell refund', 'selftext': 'They refused.', 'ups': 40, 'num_comments': 12, 'created_at_iso': '2026-11-02T10:00:00Z', 'subreddit_subscribers': 321}
SHORT = {'id': 'abcdefghijk', 'title': 'Dosewell in 20 seconds', 'thumbnail': 'https://cdn.test/yt.jpg', 'viewCountInt': 900, 'likeCountInt': 9, 'publishDate': '2026-11-03T00:00:00Z'}
DATA = {
    'meta_ads_search': {'searchResults': [AD], 'searchResultsCount': 5}, 'meta_company_ads': {'results': [AD], 'searchResultsCount': 7},
    'tiktok_search': {'search_item_list': [{'aweme_info': CLIP}], 'cursor': 10, 'has_more': 1}, 'tiktok_profile_videos': {'aweme_list': [], 'has_more': 0},
    'youtube_search': {'videos': [dict(SHORT, id='kjihgfedcba', title='Dosewell app review', channel={'id': 'UC' + 'b' * 22, 'title': 'Reviewer', 'handle': 'rev'})], 'channels': [{'type': 'channel', 'id': 'UC' + 'a' * 22, 'channelName': 'Dosewell', 'handle': 'dosewell', 'subscriberCountInt': 55}]},
    'youtube_channel_shorts': {'shorts': [SHORT]}, 'reddit_search': {'posts': [POST], 'comments': [{'body': 'same here', 'votes': 3}]}, 'reddit_subreddit_posts': {'posts': [POST]},
    'reddit_post': {'post': POST, 'comments': [{'id': 'c1', 'author': 'bob', 'body': 'Same for me', 'ups': 9, 'is_submitter': False, 'replies': {'items': [{'body': 'And me', 'ups': 2, 'is_submitter': True}]}}]},
    'tiktok_comments': {'comments': [{'text': 'Android please', 'digg_count': 4, 'create_time': 1764547200}], 'total': 1, 'cursor': 20, 'has_more': 0},
    'youtube_comments': {'comments': [{'content': 'Too pricey', 'publishedTime': '2026-10-01T00:00:00Z', 'engagement': {'likes': 6, 'replies': 0}}]},
    'tiktok_transcript': {'id': '1', 'transcript_with_timestamp': [{'start': 3, 'text': 'hello there'}]}, 'youtube_transcript': {'transcript': [{'text': 'first words', 'startMs': '61000', 'endMs': '62000'}]},
    'meta_ad_transcript': {'transcript': 'Spoken in the ad', 'transcript_available': True},
    'ig_profile': {'data': {'user': {'username': 'dosewell', 'biography': 'Track it', 'edge_followed_by': {'count': 88}, 'edge_owner_to_timeline_media': {'count': 2, 'edges': [{'node': {'shortcode': 'Xy', 'edge_liked_by': {'count': 5}, 'taken_at_timestamp': 1764547200, 'edge_media_to_caption': {'edges': [{'node': {'text': 'new post'}}]}}}]}}}},
}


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


def member(key, name, since, revenue, plat, role='follower', capped=False):
    return {'k': key, 'n': name, 'rel': since, 'rv': revenue, 'fl': int(capped), 'plat': plat, 'role': role, 'removed': False}


MEMBERS = [member('play_com.dosewell.app', 'Dosewell: Shot Tracker', '2024-05', 49000, '安卓', 'leader'), member('play_app.rival', 'Rival: Shot Log', '2025-04', 183000, '安卓 + iOS'),
           member('ios_444', 'Solo Shot', '2026-01', 13000, 'iOS'), member('ios_555', 'Lost Twin: Doses', '2026-11', 6000, '安卓 + iOS')]
WAVE = {'k': 'play_com.dosewell.app', 'n': 'Dosewell', 'name': '打针记录', 'name_en': 'Shot trackers', 'dir_name': '健康', 'rel': '2024-05', 'span': 31, 'wsc': 64, 'all': 4, 'ne': 4, 'nc': 0, 'r3': 1, 'r3e': 1, 'toprv': 183000, 'captop': 0,
        'brief': '一段分析。', 'asof': '2026-12-22', 'title': '标题', 'url': 'https://stringers.io/appdb/#wave/play_com.dosewell.app', 'members': MEMBERS}


def app_page(key, revenue, store, wave=False):
    """An answer of get_app, cut to the parts the collector reads."""
    return '\n'.join(['# Dosewell: Shot Tracker(Dosewell Inc · %s)key=%s' % (store, key), '一句话:打针记录 · 品类 医疗健康', '', '## 核心指标', '月收入 %s(区间 $10K – $500K) · 月下载 9,102 · 近 30 天增长 +3%%' % revenue,
                      '上架 2024-05-29(945 天) · 评分 4.83(57,900 个,近 30 天新增 1,540) · 免费下载', '畅销榜:美国分类榜 #90(共 81 国在榜)', '', '## 赛道与跟进格局',
                      '所在赛道:打针记录(赛道 key=play_com.dosewell.app)' if wave else '不在任何赛道里', '', '## 调查稿', '一篇调查稿,写了 25 个试用者。', ''])


SEARCH = '\n\n'.join(['搜到这些', '1. Dosewell: Shot Tracker — 打针记录\n   医疗健康 · Google Play · 月入 $49K · 上架 744 天 · Dosewell Inc(名下 2 个) · key=play_com.dosewell.app · 详情 x',
                      '2. Dosewell: Shot Tracker — 打针记录\n   医疗健康 · App Store · 月入 $328K · 上架 945 天 · Dosewell Inc(名下 2 个) · key=ios_111222333 · 详情 x'])
RIVALS = {'Rival: Shot Log': '搜到\n\n1. Rival: Shot Log — 记录\n   健康 · App Store · 月入 $334K · 上架 628 天 · Other Maker · key=ios_777 · 详情 x', 'Lost Twin: Doses': '搜到\n\n1. Something Else — 别的\n   健康 · Google Play · 月入 $9K · key=play_other.app · 详情 x'}


def found(n, name, line, tagline='一句话'):
    return '%d. %s — %s\n   %s · 详情 x' % (n, name, tagline, line)


# search_apps on "Tipsy" as it answered on 2026-12-30: the small namesake comes first
NAMESAKES = '搜「Tipsy」\n\n' + '\n'.join([
    found(1, 'Tipsy: Cocktail Recipes', '菜谱 · App Store · 月入 $4.4K · 上架 883 天 · 近 30 天 +5% · 评分 4.66(337) · Tipsy App LLC · key=ios_6584513153', '鸡尾酒食谱与酒柜管理'),
    found(2, 'Tipsy: Live Your Story', 'AI陪伴角色聊天 · Google Play · 月入 $7.9M · 上架 708 天 · 近 30 天 +13% · 评分 3.83(73,950) · krachdev(名下 2 个) · 有调查稿 · key=play_com.tipsyturbo.app', 'AI故事和角色扮演') + '\n   走势:12-15 5700001 → 12-30 6024478',
    found(3, 'Tipsy - Wine App', '未分类 · App Store · 月入 $189 · 上架 206 天 · Jonathan Clendenon · key=ios_6757205984'),
    found(4, 'Tipsyland Casino', '游戏 · App Store · 月入 $20M · 评分 4.5(900,000) · Other Maker · key=ios_5550001'),
    found(5, 'Tripsy: Travel Planner', '旅行出行 · App Store · 月入 $35K · 评分 4.66(17,494) · Tripsy LLC · key=ios_1429967544')]) + (
    '\n\n另有 28 个名字或开发者对得上、但近两周没上过榜的:\n1. Tipsy: Cocktail Recipes & Bar\n   美食佳饮 · Google Play · 未上榜,暂无收入估算 · 累计安装 23,322 · 上架 772 天 · 评分 4.54(144) · Tipsy App LLC · key=play_com.davidharrell.tipsy_f2023 · 详情 x')

# search_apps on a word no app has, as it answered on 2026-12-30: it always finds something
NONSENSE = 'zzzxxyyynonexistentapp999'
STRANGERS = '搜「%s」:相关的约 1990 个,按相关度排\n\n' % NONSENSE + '\n'.join([
    found(1, 'DesireLand: Anonymous Dating', '约会交友 · Google Play · 月入 $434K · 上架 1,004 天 · 评分 2.12(15,122) · Santosh Software Technologies · key=play_com.santech.desireapp', '匿名约会与调情应用'),
    found(2, 'Xena - Group Voice Party', '直播社交 · Google Play · 月入 $2M · 上架 979 天 · 评分 3.67(68,178) · 在投 69 条广告 · Gmancal Studio(名下 3 个) · key=play_com.xparty.androidapp', '语音派对社交平台'),
    found(3, 'Text Number:Phone Text for Now', '社交通讯 · Google Play · 月入 $355K · 上架 288 天 · 评分 4.59(6,728) · Text Number Free text App · 有调查稿 · key=play_com.text.number.text.for.now.burner.phone.number.free', '提供第二号码的免费通话短信'),
    found(4, '了了 - 四象限待办清单', '效率 · App Store · 未上榜,暂无收入估算 · 博 王 · key=ios_6773716152', '了了待办是一款极简手势待办')])
NOT_THERE = 'App 库里没有 %s。key 形如 ios_<App Store 数字 id> 或 play_<包名>,也可以直接给商店链接或 App 名字;不确定名字就先 search_apps(query=\'它是做什么的\')。'
# get_app on the two stores of one app, as it answered on 2026-12-30: Android has no estimate, and its maker line names an amount all the same
COCKTAILS = {
    'play_com.davidharrell.tipsy_f2023': '''# Tipsy: Cocktail Recipes & Bar(Tipsy App LLC · Google Play)key=play_com.davidharrell.tipsy_f2023
商店分类 美食佳饮

## 核心指标
未上榜,暂无收入和月下载估算(是没有数据,不是 0)。商店累计安装 23,322。评分取自 US 区,截至 2026-12-31。
上架 2024-11-19(772 天) · 评分 4.54(144 个) · 免费下载
畅销榜:近两周没上过榜
开发者:Tipsy App LLC,名下月入过 $1K 的 App 1 个,合计月入 $4.4K
商店页 https://play.google.com/store/apps/details?id=com.davidharrell.tipsy_f2023 · 站内页 https://stringers.io/appdb/#app/play_com.davidharrell.tipsy_f2023

## 赛道与跟进格局
不在我们归出的任何一条赛道里,也不是早鸟新苗子。找同类用 search_apps。
''',
    'ios_6584513153': '''# Tipsy: Cocktail Recipes(Tipsy App LLC · App Store)key=ios_6584513153
一句话:鸡尾酒食谱与酒柜管理 · 品类 菜谱

## 核心指标
月收入 $4.4K(区间 $1.8K – $26K) · 月下载 5,646 · 近 30 天增长 +5%
上架 2024-07-30(883 天) · 评分 4.66(337 个,近 30 天新增 16) · 免费下载
畅销榜:美国分类榜 #172(共 23 国在榜)
支持语言:CS,DA,NL,EN,FI,FR,DE,EL 等26种(含中文) · 库内评论:6条(1-2星差评 3条)
开发者:Tipsy App LLC,名下月入过 $1K 的 App 1 个,合计月入 $4.4K
商店页 https://apps.apple.com/us/app/tipsy-cocktail-recipes/id6584513153 · 站内页 https://stringers.io/appdb/#app/ios_6584513153

## 赛道与跟进格局
不在我们归出的任何一条赛道里,也不是早鸟新苗子。找同类用 search_apps。
'''}


class Harness(unittest.TestCase):
    """The collector against a made-up service that is as strict as the real one, and made-up stores."""
    has_key = True

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home)
        self.out = os.path.join(self.home, 'run')
        env = unittest.mock.patch.dict(os.environ, {'HOME': self.home, 'STRINGERS_CACHE_DIR': os.path.join(self.home, 'cache')})
        env.start()
        self.addCleanup(env.stop)
        self.kit = load_script('teardown.py')
        for name in self.kit.birds.stringers.KEY_ENV:
            os.environ.pop(name, None)
        if self.has_key:
            os.environ['STRINGERS_API_KEY'] = KEY
        self.calls, self.lookups, self.answers, self.guard = [], [], {}, threading.Lock()
        self.pages, self.found, self.searches = {}, '', []         # answers of get_app by key, one answer for every search, what was searched for
        self.kit.birds.download = self.download
        self.kit.fetch_bytes = self.fetch_bytes
        self.kit.read_play_reviews = lambda *a: []
        self.kit.waves.read_icons = lambda keys: {}
        rest = unittest.mock.patch.object(self.kit.time, 'sleep')      # the pause before a second try
        rest.start()
        self.addCleanup(rest.stop)
        self.kit.OUT = self.out
        os.makedirs(self.out)
        self.kit.BOOK = self.kit.Budget()

    def fetch_bytes(self, url, headers=None, timeout=0):
        if 'itunes.apple.com/lookup' in url:
            if 'entity=software' in url:
                return b'{"results": []}'
            return json.dumps({'results': [{'artistId': 9, 'trackId': 111222333, 'releaseDate': '2024-05-29T00:00:00Z', 'artworkUrl512': 'https://cdn.test/icon.png', 'screenshotUrls': ['https://cdn.test/s1.png'], 'averageUserRating': 4.8, 'userRatingCount': 50}]}).encode()
        if 'customerreviews' in url:
            return json.dumps({'feed': {'entry': [{'im:rating': {'label': '1'}, 'title': {'label': 'Lost'}, 'content': {'label': 'It lost all my shots.'}, 'updated': {'label': '2026-12-01T00:00:00'}}]}}).encode()
        return png() if url.startswith('https://cdn.test/') else b'<html></html>'

    def download(self, url, timeout=0, payload=None, key=None, seen=None):
        tool, args = payload['tool'], payload['args']
        self.assertEqual((url, key), (self.kit.birds.API, KEY) if self.has_key else (self.kit.birds.TRIAL, None))
        with self.guard:
            self.calls.append(tool)
        if tool == 'social_lookup':
            return self.lookup(dict(args))
        if seen is not None and not key:
            seen['x-trial-used'] = '%d/50' % len(self.calls)
        if tool == 'get_app' and args['key'] in self.pages:
            return self.pages[args['key']]
        if tool == 'search_apps':
            self.searches.append(args['query'])
            return self.found if self.found else NAMESAKES if args['query'].lower().startswith('tipsy') else RIVALS.get(args['query'], SEARCH)
        if tool == 'get_app':
            return app_page(args['key'], '$49K', 'Google Play', True) if args['key'].startswith('play_') else app_page(args['key'], '$328K', 'App Store')
        return json.dumps(WAVE) if tool == 'get_wave' else '{"results": {}}' if tool == 'lookup_app_ads' else '没有命中'

    def lookup(self, args):
        """social_lookup: refuses what the real one refuses, then answers in its envelope."""
        action, form = args.pop('action'), args.pop('format')
        self.assertEqual(form, 'json')
        allowed, needed = (x.split() for x in ACTIONS[action])
        self.assertLessEqual(set(args), set(allowed), action)
        self.assertLessEqual(set(needed), set(args), action)
        for k, v in args.items():
            self.assertIsInstance(v, str)
            if k in ENUMS:
                self.assertIn(v, ENUMS[k])
            if k == 'url':
                self.assertRegex(v, '^%s$' % URLS[action.split('_')[0]])
        if action == 'youtube_channel_shorts':
            self.assertEqual(len({'handle', 'channel_id'} & set(args)), 1)
        with self.guard:
            self.lookups.append((action, args))
            made = self.answers.get(action, {})
            made = made.pop(0) if isinstance(made, list) else made
        if isinstance(made, Exception):
            raise made
        status = made.get('status', 'ok')
        cached = made.get('cached', False)
        env = {'status': status, 'action': action, 'params': args, 'cached': cached, 'fetched_at': '2026-12-30T10:00:00+08:00', 'credits_used': made.get('credits', 0 if cached or status == 'error' else 1),
               'user_daily_used': len(self.lookups), 'user_daily_limit': 50, 'next_cursor': None}
        if status == 'error':
            env['error'] = dict({'code': made['code'], 'message': 'told: ' + made['code']}, **({'http': made['http']} if made.get('http') else {}))
        return json.dumps(dict(env, data=None if status == 'error' else made.get('data', DATA[action])), ensure_ascii=False)

    def run_script(self, *args):
        out, err, code = io.StringIO(), io.StringIO(), 0
        self.kit.LOG.clear(), self.kit.GAPS.clear(), self.kit.SEEN.clear()
        self.kit.PHASE = 'base'
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['teardown.py', *args, '--out', self.out]):
            try:
                self.kit.main()
            except SystemExit as exc:
                code = exc.code
        return out.getvalue(), err.getvalue(), code

    def base(self):
        result = self.run_script('Dosewell')
        self.assertEqual(result[2], 0, result[1])
        return result

    def raw(self):
        return json.loads(read(self.out, 'raw.json'))

    def budget(self):
        return json.loads(read(self.out, 'budget.json'))


class TestSocialLookup(Harness):
    def test_first_run_asks_the_stringers_api_only_and_maps_every_channel(self):
        self.base()
        asked = {(a, tuple(sorted(p.items()))) for a, p in self.lookups}
        for want in (('meta_ads_search', {'query': 'Dosewell', 'search_type': 'keyword_exact_phrase', 'status': 'ACTIVE'}), ('meta_company_ads', {'page_id': '12345', 'status': 'ACTIVE'}), ('meta_company_ads', {'page_id': '12345', 'status': 'ACTIVE', 'country': 'US'}),
                     ('tiktok_search', {'query': 'Dosewell Shot Tracker', 'sort_by': 'most-liked'}), ('youtube_search', {'query': 'Dosewell Shot Tracker'}), ('youtube_channel_shorts', {'channel_id': 'UC' + 'a' * 22}),
                     ('reddit_search', {'query': 'Dosewell'}), ('reddit_subreddit_posts', {'subreddit': 'dosewell', 'sort': 'top', 'timeframe': 'year'}), ('reddit_search', {'subreddit': 'dosewell', 'query': self.kit.NEWS, 'sort': 'top', 'timeframe': 'year'})):
            self.assertIn((want[0], tuple(sorted(want[1].items()))), asked)
        raw = self.raw()
        ad, clip = raw['meta']['creatives'][0], raw['tiktok']['videos'][0]
        self.assertEqual((raw['meta']['running'], ad['title'], ad['body'], ad['format'], ad['landings'], ad['versions']), (7, 'Know your level', 'See the curve', 'video', ['App Store'], 3))
        self.assertEqual((clip['plays'], clip['like_rate'], clip['promoted'], clip['author'], clip['seconds']), (50000, .2, True, 'maria', 15))
        self.assertEqual((raw['youtube']['channel']['subscribers'], raw['youtube']['shorts'][0]['plays'], raw['youtube']['months'][0]['month']), (55, 900, '2026-11'))
        self.assertEqual((raw['reddit']['home'], raw['reddit']['members'], raw['reddit']['posts'][0]['ups']), ('dosewell', 321, 40))
        for x in (ad, clip, raw['youtube']['shorts'][0]):
            self.assertTrue(os.path.exists(os.path.join(self.out, x['file'])))

    def test_no_other_service_and_no_other_key_is_named_anywhere(self):
        for path in (os.path.join(SCRIPTS, 'teardown.py'), os.path.join(SCRIPTS, 'teardown-report.py'), os.path.join(SKILL, 'tools', 'teardown.md')):
            self.assertNotRegex(read(path), r'(?i)scrape ?creators')

    def test_every_dig_maps_and_reads_its_answer(self):
        self.base()
        video, tube = 'https://tiktok.com/@maria/video/7300000000000000001?lang=en', 'https://youtu.be/abcdefghijk?si=x'
        for args, action, asked, words in (
                (('meta-ads', '--country', 'us', '--status', 'ALL'), 'meta_company_ads', {'page_id': '12345', 'country': 'US', 'status': 'ALL'}, 'Know your level'),
                (('tiktok-search', '--q', 'dose'), 'tiktok_search', {'query': 'dose', 'sort_by': 'most-liked'}, '1 videos'),
                (('tiktok-comments', '--url', video), 'tiktok_comments', {'url': 'https://www.tiktok.com/@maria/video/7300000000000000001'}, 'Android please'),
                (('youtube-comments', '--url', tube), 'youtube_comments', {'url': 'https://www.youtube.com/watch?v=abcdefghijk'}, 'Too pricey'),
                (('reddit-search', '--q', 'refund', '--sort', 'new'), 'reddit_search', {'query': 'refund', 'subreddit': 'dosewell', 'sort': 'new', 'timeframe': 'all'}, 'Dosewell refund'),
                (('reddit-search', '--q', 'refund', '--subreddit', 'all'), 'reddit_search', {'query': 'refund'}, 'all of Reddit'),
                (('reddit-post', '--url', 'https://old.reddit.com/r/dosewell/comments/abc123/long_title/'), 'reddit_post', {'url': 'https://www.reddit.com/r/dosewell/comments/abc123/'}, 'by the author of the post: And me'),
                (('transcript', '--url', video), 'tiktok_transcript', {'url': 'https://www.tiktok.com/@maria/video/7300000000000000001'}, '[0:03] hello there'),
                (('transcript', '--url', 'https://m.youtube.com/shorts/abcdefghijk'), 'youtube_transcript', {'url': 'https://www.youtube.com/watch?v=abcdefghijk'}, '[1:01] first words'),
                (('transcript', '--url', 'https://www.facebook.com/ads/library/?id=901'), 'meta_ad_transcript', {'ad_id': '901'}, 'Spoken in the ad'),
                (('ig-profile', '--handle', '@dosewell'), 'ig_profile', {'handle': 'dosewell'}, '88 followers')):
            with self.subTest(dig=args[0], action=action):
                out, err, code = self.run_script('--dig', *args, '--by', 'growth')
                self.assertEqual((code, err), (0, ''))
                self.assertEqual(self.lookups[-1], (action, asked))
                self.assertIn(words, out)
        self.assertEqual(len(self.raw()['digs']), 11)
        self.assertEqual(len(os.listdir(os.path.join(self.out, 'evidence', 'dig'))), 11)

    def test_a_failed_lookup_is_never_told_as_nothing_found(self):
        self.answers['tiktok_search'] = {'status': 'error', 'code': 'timeout'}
        self.base()
        self.assertEqual([a for a, _ in self.lookups].count('tiktok_search'), 2)          # two searches, a timeout is not asked again
        self.assertIn('told: timeout', read(self.out, 'dossier.txt'))
        out, err, code = self.run_script('--dig', 'tiktok-search', '--q', 'x')
        self.assertEqual(code, 2)
        self.assertIn('does not mean there is nothing', err)

    def test_a_free_hiccup_is_asked_again_and_a_charged_one_is_not(self):
        self.answers['youtube_search'] = [{'status': 'error', 'code': 'incomplete'}, {}]
        self.assertEqual(len(self.kit.social('youtube_search', query='x')['videos']), 1)
        self.answers['youtube_search'] = [{'status': 'error', 'code': 'incomplete', 'credits': 1}, {}]
        self.assertEqual(self.kit.social('youtube_search', query='x'), {})
        self.assertEqual((len(self.lookups), self.budget()['used'], self.budget()['held']), (3, 2, []))

    def test_a_used_up_day_ends_a_dig_with_exit_code_3(self):
        self.base()
        for made in ({'status': 'error', 'code': 'user_limit'}, urllib.error.HTTPError('u', 429, 'no', None, io.BytesIO('今天用完了'.encode())), urllib.error.HTTPError('u', 401, 'no', None, io.BytesIO(b'bad key'))):
            self.answers['reddit_search'] = [made]
            out, err, code = self.run_script('--dig', 'reddit-search', '--q', 'x')
            self.assertEqual(code, 3, err)

    def test_what_is_gone_is_an_answer(self):
        self.base()
        self.answers['youtube_comments'] = {'status': 'error', 'code': 'not_found', 'http': 404}
        out, err, code = self.run_script('--dig', 'youtube-comments', '--url', 'https://youtu.be/abcdefghijk')
        self.assertEqual(code, 0)
        self.assertIn('comments are switched off', out)

    def test_the_key_reaches_no_file(self):
        self.base()
        for folder, _, names in os.walk(self.home):
            for name in names:
                with open(os.path.join(folder, name), 'rb') as f:
                    self.assertNotIn(KEY.encode(), f.read(), name)


class TestWhichApp(Harness):
    def look(self, *args):
        out, err, code = io.StringIO(), io.StringIO(), 0
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), unittest.mock.patch.object(sys, 'argv', ['teardown.py', *args]):
            try:
                self.kit.main()
            except SystemExit as exc:
                code = exc.code
        return out.getvalue(), err.getvalue(), code

    def test_a_lookup_lists_the_candidates_biggest_first(self):
        for args in (('Tipsy', '--lookup'), ('--lookup', 'Tipsy')):
            out, err, code = self.look(*args)
            self.assertEqual((code, err), (0, ''))
            rows = [x for x in out.splitlines() if re.match(r'\d\. ', x)]
            self.assertEqual(rows[0], '1. play_com.tipsyturbo.app | Tipsy: Live Your Story | Android | krachdev | $7.9M | 3.83 (73,950 ratings) | AI故事和角色扮演')
            self.assertEqual(rows[1], '2. ios_6584513153 | Tipsy: Cocktail Recipes | iOS | Tipsy App LLC | $4.4K | 4.66 (337 ratings) | 鸡尾酒食谱与酒柜管理')
            self.assertIn('play_com.davidharrell.tipsy_f2023 | Tipsy: Cocktail Recipes & Bar | Android | Tipsy App LLC | no estimate | 4.54 (144 ratings) | -', out)
            self.assertLessEqual(len(rows), self.kit.CANDIDATES)

    def test_a_lookup_costs_no_credit_and_writes_no_folder(self):
        shutil.rmtree(self.out)
        before = set(os.listdir(os.getcwd()))
        self.assertEqual(self.look('Tipsy', '--lookup', '--out', self.out)[2], 0)
        self.assertEqual((self.calls, self.lookups), (['search_apps'], []))
        self.assertFalse(os.path.exists(self.out))
        self.assertEqual(set(os.listdir(os.getcwd())), before)

    def test_a_lookup_of_a_link_shows_that_app_alone(self):
        out, _, code = self.look('--lookup', 'https://apps.apple.com/us/app/x/id111222333')
        self.assertEqual((code, len(re.findall(r'(?m)^\d\. ', out))), (0, 1))
        self.assertIn('1. ios_111222333 | Dosewell: Shot Tracker | iOS | Dosewell Inc | $328K | 4.83 (57,900 ratings)', out)

    def test_a_lookup_of_a_key_nobody_has_says_so(self):
        with unittest.mock.patch.object(self.kit, 'stringers', return_value='没有这个 App'), unittest.mock.patch.object(self.kit, 'fetch_bytes', return_value=b'{"results": []}'):
            out, err, code = self.look('--lookup', 'ios_99999999999')
        self.assertEqual((out, code), ('', 1))
        self.assertIn('no such app: ios_99999999999', err)

    def test_everything_else_still_needs_a_folder(self):
        for args in (('Tipsy',), ('--dig', 'meta-ads'), ('--lookup',), ('Tipsy', '--lookup', '--dig', 'meta-ads')):
            self.assertEqual(self.look(*args)[2], 2)
        self.assertEqual(self.calls, [])

    def test_a_failed_search_is_not_told_as_no_such_app(self):
        with unittest.mock.patch.object(self.kit, 'stringers', return_value=None), unittest.mock.patch.object(self.kit, 'GAPS', ['search_apps Tipsy could not be read (URLError)']):
            out, err, code = self.look('Tipsy', '--lookup')
        self.assertEqual((out, code), ('', 2))
        self.assertIn('could not be read (URLError)', err)

    def test_a_name_means_the_biggest_of_its_namesakes(self):
        first = lambda query: self.kit.identify(query)[0][0]['key']
        self.assertEqual(first('Tipsy'), 'play_com.tipsyturbo.app')
        self.assertEqual(first('tipsy'), 'play_com.tipsyturbo.app')
        self.assertEqual(first('Tipsy: Cocktail Recipes'), 'ios_6584513153')             # the full name: that app, however small

    def test_a_key_or_a_link_means_that_app(self):
        for query, key in (('ios_6584513153', 'ios_6584513153'), ('https://apps.apple.com/us/app/tipsy-cocktail-recipes/id6584513153?l=es', 'ios_6584513153'), ('https://itunes.apple.com/app/id6584513153', 'ios_6584513153'),
                           ('https://apps.apple.com/us/app/tool-id2/id6584513153', 'ios_6584513153'), ('https://play.google.com/store/apps/details?hl=en&id=com.davidharrell.tipsy_f2023', 'play_com.davidharrell.tipsy_f2023')):
            with self.subTest(query=query), unittest.mock.patch.object(self.kit, 'read_app', lambda key: {'key': key, 'name': 'Tipsy', 'developer': ''}):
                self.assertEqual(self.kit.identify(query)[0][0]['key'], key)

    def test_what_makes_an_app_the_bigger_one(self):
        row = lambda name, revenue=None, ratings=None, ceiling=False: {'name': name, 'revenue': revenue, 'ratings': ratings, 'ceiling': ceiling}
        names = lambda query, *rows: [r['name'] for r in self.kit.ranked(query, list(rows))]
        self.assertEqual(names('Signal', row('Signal: Stock Tips', '$2K', 50), row('Signal - Private Messenger', None, 900000))[0], 'Signal - Private Messenger')       # free, and a giant
        self.assertEqual(names('Bear', row('Bearable', '$300K'), row('Bear: Notes', '$90K')), ['Bear: Notes', 'Bearable'])                                          # whole words before parts of words
        self.assertEqual(names('Dose', row('Dose A', '$50K', 1, True), row('Dose B', '$2K')), ['Dose B', 'Dose A'])                                               # a ceiling is no income
        self.assertEqual(names('美图', row('修图王', '$9M'), row('美图王', '$1K'), row('美图秀秀', '$2M')), ['美图秀秀', '美图王', '修图王'])
        self.assertEqual(names('sleep sounds', row('Rain', '$1K'), row('Waves', '$9M')), ['Rain', 'Waves'])                                                        # no such name: the order of the search
        self.assertEqual(names('Shotsi', row('Rain', '$9M'), row('Shotsy GLP-1 Tracker', '$1K')), ['Shotsy GLP-1 Tracker', 'Rain'])                                # a slip: the near one before the stranger

    def test_a_word_no_app_has_finds_no_app(self):
        shutil.rmtree(self.out)
        self.found = STRANGERS
        for query in (NONSENSE, 'xkcdvbnm app', '滴答清单', '不存在的应用名字', '!!!'):
            for args in ((query, '--lookup'), (query, '--out', self.out)):
                with self.subTest(args=args):
                    out, err, code = self.look(*args)
                    self.assertEqual((out, code), ('', 1))
                    self.assertIn('未找到匹配 App', err)
                    self.assertIn('store link', err)
        self.assertEqual(set(self.calls), {'search_apps'})
        self.assertFalse(os.path.exists(self.out))
        self.found = '搜「x」:没有命中'
        self.assertEqual(self.look(NONSENSE, '--lookup')[2], 1)

    def test_what_counts_as_related(self):
        row = lambda name, key='ios_1', developer='', tagline='': {'name': name, 'key': key, 'developer': developer, 'tagline': tagline}
        cal, cat = row('Cal AI - Calorie Tracker', 'ios_6480417616', 'Viral Development', 'AI拍照追踪卡路里'), row('猫箱 - 和心动 AI 探索剧情宇宙', 'ios_6475000292', 'Beijing Chuntian', '与虚拟AI角色聊天互动')
        for query, app in (('Tipsy', row('Tipsy: Live Your Story')), ('Tispy', row('Tipsy: Live Your Story')), ('Nova', row('Nova')), ('Cal AI', cal), ('calai', cal), ('Cal AI calorie tracker', cal), ('卡路里', cal), ('猫箱', cat), ('猫箱 AI', cat),
                           ('Shotsy', row('Shotsy GLP-1 Tracker')), ('X', row('X')), ('Y/n', row('Y/n')), ('OOC', row('OOC: The Playable Anime')), ('what sapp', row('WhatsApp')), ('크랙', row('크랙 - 내가 주인공인 웹소설')), ('Pokemon', row('Play! Pokémon Access')),
                           ('krachdev', row('Tipsy: Live Your Story', developer='krachdev')), ('tipsyturbo', row('Live Your Story', 'play_com.tipsyturbo.app')), ('the Duolingo app', row('Duolingo: Learn Languages'))):
            self.assertTrue(self.kit.related(query, app), query)
        for query, app in (('多邻国', row('比邻回国加速器', tagline='海外华人回国加速器')), ('play', row('Rain', 'play_com.rain')), ('some app', row('Rain App', 'play_com.app.rain')), ('OOC', row('Chooch')), ('qwertyuiopzxcv', row('Cute Bow Cat Super Theme', tagline='粉色主题键盘')), ('', row('Rain'))):
            self.assertFalse(self.kit.related(query, app), query)

    def test_a_key_nobody_has_ends_the_run_without_a_folder(self):
        shutil.rmtree(self.out)
        self.found = STRANGERS
        fetch = self.kit.fetch_bytes

        def nothing(url, *a, **k):
            if 'play.google.com' in url:
                raise urllib.error.HTTPError(url, 404, 'Not Found', None, io.BytesIO(b''))
            return b'{"results": []}' if 'itunes.apple.com' in url else fetch(url, *a, **k)
        self.kit.fetch_bytes = nothing
        for query, key in (('play_com.nope.nothing.zzz', 'play_com.nope.nothing.zzz'), ('https://play.google.com/store/apps/details?id=com.nope.nothing.zzz', 'play_com.nope.nothing.zzz'), ('ios_99999999999', 'ios_99999999999'), ('https://apps.apple.com/us/app/x/id99999999999', 'ios_99999999999')):
            self.pages[key] = NOT_THERE % key
            for args in ((query, '--lookup'), (query, '--out', self.out)):
                with self.subTest(args=args):
                    self.kit.SEEN.clear()
                    out, err, code = self.look(*args)
                    self.assertEqual((out, code), ('', 1))
                    self.assertIn('no such app: ' + key, err)
        self.assertEqual((self.searches, self.lookups), ([], []))              # a key is no word to search for
        self.assertFalse(os.path.exists(self.out))

    def test_a_store_that_cannot_be_read_is_not_told_as_no_such_app(self):
        shutil.rmtree(self.out)
        self.pages['play_com.nope'] = NOT_THERE % 'play_com.nope'
        self.kit.fetch_bytes = unittest.mock.Mock(side_effect=urllib.error.URLError('down'))
        out, err, code = self.look('play_com.nope', '--out', self.out)
        self.assertEqual((out, code), ('', 2))
        self.assertIn('try again', err)
        self.assertFalse(os.path.exists(self.out))

    def test_an_app_only_its_store_knows_goes_by_its_real_name(self):
        for key, name, page in (('play_com.new.app', 'Brand & New', b'<meta property="og:title" content="Brand &amp; New - Apps on Google Play"><a href="/store/apps/developer?id=Some+Maker"><span>Some Maker</span></a>'),
                                ('ios_99999999999', 'Newer & Better', b'{"results": [{"kind": "software", "trackId": 99999999999, "trackName": "Newer & Better", "artistName": "Some Maker"}]}')):
            with self.subTest(key=key):
                self.pages[key], self.searches[:] = NOT_THERE % key, []
                self.kit.fetch_bytes = lambda url, *a, **k: page
                apps, _ = self.kit.identify(key)
                self.assertEqual((apps, self.searches), ([{'key': key, 'name': name, 'developer': 'Some Maker'}], [name]))
                self.assertEqual(self.kit.read_app(key)['name'], name)              # so says the dossier
                self.assertIn('1. %s | %s | ' % (key, name), self.look(key, '--lookup')[0])


class TestFigures(Harness):
    def test_the_amount_in_the_maker_line_is_not_the_revenue_of_the_app(self):
        self.pages = COCKTAILS
        android, ios = self.kit.read_app('play_com.davidharrell.tipsy_f2023'), self.kit.read_app('ios_6584513153')
        self.assertEqual((android['revenue'], android['revenue_range'], android['ceiling'], android['downloads']), (None, [], False, None))
        self.assertEqual((android['maker'], android['ratings']), ('Tipsy App LLC,名下月入过 $1K 的 App 1 个,合计月入 $4.4K', 144))
        self.assertEqual((ios['revenue'], ios['revenue_range'], ios['ceiling'], ios['downloads']), ('$4.4K', ['$1.8K', '$26K'], False, 5646))

    def test_no_made_up_amount_reaches_the_board(self):
        self.pages = COCKTAILS
        _, err, code = self.run_script('ios_6584513153')
        self.assertEqual(code, 0, err)
        self.assertEqual([(a['key'], a['revenue']) for a in self.raw()['apps']], [('ios_6584513153', '$4.4K'), ('play_com.davidharrell.tipsy_f2023', None)])
        page = make_board(self.out)
        tiles = re.search(r'<dl class="facts[^"]*">(.*?)</dl>', page, re.S).group(1)
        self.assertIn('$4.4K', tiles)
        self.assertNotIn('$1K', tiles)
        self.assertNotIn('Android 月估收', tiles)

    def test_every_way_the_revenue_line_is_written(self):
        lines = (('月收入 $1.2K(区间 $215 – $1.2K) · 月下载 —', ('$1.2K', False)), ('月入 ≤$5K · 月下载 10', ('$5K', True)), ('月收入上限 $5K · 月下载 10', ('$5K', True)), ('月收入 — · 月下载 —', (None, False)),
                 ('未上榜,暂无收入和月下载估算(是没有数据,不是 0)。', (None, False)))
        makers = ('Lucive,名下月入过 $1K 的 App 6 个,合计月入 $637K', 'Kanja Games,名下没有月入过 $1K 的 App')
        for n, ((line, want), maker) in enumerate(itertools.product(lines, makers)):
            with self.subTest(line=line, maker=maker):
                key = 'ios_%d' % n                       # answers are kept by key
                self.pages[key] = '# X(Y · App Store)key=%s\n\n## 核心指标\n%s\n上架 2024-05-29(945 天)\n开发者:%s\n' % (key, line, maker)
                app = self.kit.read_app(key)
                self.assertEqual((app['revenue'], app['ceiling']), want)


class TestBudget(Harness):
    def test_the_shared_cache_costs_nothing_and_is_counted_apart(self):
        self.answers = {a: {'cached': True} for a in ACTIONS}
        out, _, _ = self.base()
        b = self.budget()
        self.assertEqual((b['used'], b['left'], b['cache_hits']), (0, 25, len(self.lookups)))
        self.assertTrue(all(c['credits'] == 0 and c['cached'] for c in b['calls']))
        self.assertEqual(self.raw()['usage']['cache_hits'], len(self.lookups))
        self.assertIn('命中缓存，不扣点', out)

    def test_only_what_was_charged_is_used(self):
        self.answers['reddit_post'] = [{}, {'cached': True}, {'status': 'empty', 'credits': 0}, {}]
        for _ in range(4):
            self.kit.social('reddit_post', url='https://www.reddit.com/r/dosewell/comments/abc123/')
        b = self.budget()
        self.assertEqual((b['used'], b['cache_hits'], b['left'], [c['credits'] for c in b['calls']]), (2, 1, 23, [1, 0, 0, 1]))

    def test_60_at_once_stop_at_25(self):
        with concurrent.futures.ThreadPoolExecutor(20) as ex:
            got = list(ex.map(lambda n: self.kit.social('youtube_search', query='q%d' % n), range(60)))
        self.assertEqual((len(self.lookups), sum(bool(x) for x in got)), (25, 25))
        b = self.budget()
        self.assertEqual((b['used'], b['left'], b['held'], len(b['calls'])), (25, 0, [], 25))
        self.assertTrue(any('budget of 25 credits is spent' in g for g in self.kit.GAPS))

    def test_the_lock_holds_between_processes(self):
        code = textwrap.dedent('''
            import importlib.util, sys
            spec = importlib.util.spec_from_file_location('t', sys.argv[1]); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
            t.OUT = sys.argv[2]; book = t.Budget(); won = 0
            for i in range(12):
                ticket = book.hold('youtube_search')
                if ticket:
                    won += 1; book.settle(ticket, 'youtube_search', 'x', 1)
            print(won)''')
        runs = [subprocess.Popen([sys.executable, '-B', '-c', code, os.path.join(SCRIPTS, 'teardown.py'), self.out], stdout=subprocess.PIPE, text=True) for _ in range(4)]
        self.assertEqual(sum(int(p.communicate(timeout=60)[0]) for p in runs), 25)
        self.assertEqual((self.budget()['used'], self.budget()['left']), (25, 0))


class TestWithoutKey(Harness):
    has_key = False

    def test_the_base_is_whole_and_the_free_key_is_named(self):
        out, err, code = self.base()
        self.assertNotIn('social_lookup', self.calls)
        paper, raw = read(self.out, 'dossier.txt'), self.raw()
        for text in (err, paper):
            self.assertIn('实时 Meta 广告库、TikTok、YouTube、Reddit 深挖需 30 秒免费领取 STRINGERS_API_KEY（https://stringers.io/start.html#key）', text)
        self.assertEqual([a['revenue'] for a in raw['apps']], ['$328K', '$49K'])          # the bigger store first
        self.assertTrue(raw['store']['shots'] and raw['store']['reviews']['items'] and raw['wave'])
        self.assertIsNone(raw['meta'])
        self.assertIn('It lost all my shots.', paper)
        self.assertEqual(raw['usage']['trial_used'], len(self.calls))
        self.assertFalse(os.path.exists(os.path.join(self.out, 'budget.json')))

    def test_a_dig_asks_for_the_key_with_exit_code_3(self):
        self.base()
        for before in (True, False):                    # with a first run in the folder and without one
            out, err, code = self.run_script('--dig', 'reddit-search', '--q', 'x')
            self.assertEqual(code, 3)
            self.assertIn('https://stringers.io/start.html#key', err)
            os.path.exists(os.path.join(self.out, 'raw.json')) and os.remove(os.path.join(self.out, 'raw.json'))
        self.assertEqual(self.lookups, [])

    def test_the_board_is_made_without_the_live_channels(self):
        self.base()
        page = make_board(self.out)
        self.assertIn('$328K', page)
        self.assertNotIn('undefined', page)


def make_board(folder, **more):
    board = dict({'lang': 'zh', 'title': '标题在这', 'verdict': '**值得**跟', 'sections': [{'heading': '第一章', 'md': '正文\n\n[[niche]]'}, {'heading': '收尾', 'md': '1. 先做一件事'}], 'pain_points': [], 'loves': [], 'gaps': ['看不到续订率']}, **more)
    with open(os.path.join(folder, 'teardown.json'), 'w', encoding='utf-8') as f:
        json.dump(board, f, ensure_ascii=False)
    kit = load_script('teardown-report.py')
    out = io.StringIO()
    with contextlib.redirect_stdout(out), unittest.mock.patch.object(sys, 'argv', ['teardown-report.py', folder]):
        kit.main()
    make_board.said = out.getvalue()
    return read(folder, 'report.html')


def rows_of(page):
    """{name: words of its row} of the niche table."""
    table = page[page.index('row who head'):]
    rows = re.findall(r'<(a|div) class="row who(?: own)?"[^>]*>(.*?)</\1>', table[:table.index('</div><p class="note">')], re.S)
    return {re.search(r'<b>(.*?)</b>', r).group(1): re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', r)).strip() for _, r in rows}


class TestNicheTable(Harness):
    def test_every_row_names_its_store_and_apps_on_both_are_added_up(self):
        self.base()
        page = make_board(self.out)
        rows = rows_of(page)
        self.assertRegex(rows['Dosewell'], r'双端 本 App .*Android \$49K 双端合计 \$377K')
        self.assertRegex(rows['Rival'], r'双端 .*Android \$183K 双端合计 \$517K')           # a rival is added up the same way, or ours looks bigger than it
        self.assertRegex(rows['Solo Shot'], r'^\S* ?Solo Shot iOS 2026-01 \$13K$')
        self.assertRegex(rows['Lost Twin'], r'双端 .*iOS \$6K$')                              # its other store was not found: the row says which one is counted
        self.assertIn('双端合计约 $377K（iOS $328K + Android $49K）', page)
        self.assertIn('没写「双端合计」的，另一端的收入没有算进来', page)
        self.assertRegex(make_board(self.out, lang='en'), r'both stores \$377K')

    def test_the_longest_bar_belongs_to_the_biggest_total(self):
        self.base()
        page = make_board(self.out)
        bars = [tuple(map(float, x)) for x in re.findall(r'--w:([\d.]+)%;--all:([\d.]+)%', page)]
        self.assertEqual(max(b[1] for b in bars), 100)
        self.assertIn((round(49 / 517 * 100, 1), round(377 / 517 * 100, 1)), bars)

    def test_the_writer_is_told_too(self):
        self.base()
        paper = read(self.out, 'dossier.txt')
        self.assertIn('Dosewell: Shot Tracker: $49K on Android, $377K on both stores', paper)
        self.assertIn('Rival: Shot Log: $183K on Android, $517K on both stores', paper)
        self.assertIn('Lost Twin: Doses: $6K on iOS, also sold on the other store, not looked up', paper)

    def test_a_ceiling_is_never_added_as_income(self):
        add = self.kit.board.both_stores
        self.assertEqual(add([('$328K', False), ('$49K', False)]), ('$377K', 377000))
        self.assertEqual(add([('$328K', False), ('$5K', True)]), ('$328K–$333K', 333000))
        self.assertEqual(add([('$4K', True), ('$5K', True)]), ('≤$9K', 9000))
        self.assertEqual(add([('$1.5M', False), ('$2.6M', False)])[0], '$4.1M')
        self.assertEqual(add([('$328K', False), (None, False)]), ('', 0))

    def test_an_older_raw_json_without_the_second_store_still_draws(self):
        self.base()
        raw = self.raw()
        for p in raw['wave']['shown']:
            p.pop('twin', None)
        with open(os.path.join(self.out, 'raw.json'), 'w', encoding='utf-8') as f:
            json.dump(raw, f)
        self.assertRegex(rows_of(make_board(self.out))['Rival'], r'双端 .*Android \$183K$')


class TestBoard(Harness):
    def setUp(self):
        super().setUp()
        self.base()
        for name in ('flows/01.png', 'flows/02.png', 'ads/a.png'):
            os.makedirs(os.path.dirname(os.path.join(self.out, 'evidence', name)), exist_ok=True)
            with open(os.path.join(self.out, 'evidence', name), 'wb') as f:
                f.write(png())

    def page(self, md):
        return make_board(self.out, sections=[{'heading': '第一章', 'md': md}])

    def test_no_copy_button_and_no_leftovers(self):
        for lang in ('zh', 'en'):
            page = make_board(self.out, lang=lang)
            for gone in ('复制给 Agent', 'Copy for Agent', '已复制', 'clipboard', 'execCommand', 'id="request"', 'class="btn"', '.btn', 'i-copy'):
                self.assertNotIn(gone, page)
            top = page[page.index('<header class="top">'):page.index('</header>')]
            self.assertEqual(top.count('<button'), 1)                       # the outline switch, then the breadcrumb, nothing else
            self.assertIn('class="crumbs"', top)
        self.assertNotRegex(read(SKILL, 'tools', 'teardown.md'), r'(?i)复制给|copy for agent|copy button')

    def facts(self, change, lang='zh'):
        raw = self.raw()
        raw['apps'][1:], raw['wave'], raw['meta'] = [], None, None
        change(raw)
        with open(os.path.join(self.out, 'raw.json'), 'w', encoding='utf-8') as f:
            json.dump(raw, f)
        page = make_board(self.out, lang=lang, sections=[{'heading': '第一章', 'md': '正文'}])
        return page, *re.search(r'<dl class="(facts[^"]*)">(.*?)</dl>', page, re.S).groups()

    def test_five_figures_stand_in_one_row(self):
        page, css, tiles = self.facts(lambda raw: raw['apps'][0].update(grossing='美国总榜 #26'))
        self.assertEqual((tiles.count('<dt>'), css), (5, 'facts n5'))
        self.assertRegex(page, r'@media\(min-width:761px\)\{\.facts\.n5,\.facts\.n6\{display:grid;grid-template-columns:repeat\(5,minmax\(0,1fr\)\)\}')
        _, css, tiles = self.facts(lambda raw: raw['apps'][0].update(grossing=None))
        self.assertEqual((tiles.count('<dt>'), css), (4, 'facts'))

    def test_growth_says_what_it_counts(self):
        for store, zh, en in (('ios', '近 30 天评分数增速', 'Rating count growth, 30 days'), ('play', '近 30 天安装量增速', 'Install growth, 30 days')):
            for lang, words in (('zh', zh), ('en', en)):
                _, _, tiles = self.facts(lambda raw: raw['apps'][0].update(store=store), lang)
                self.assertIn('<dt>%s</dt><dd><em>+3%%</em></dd>' % words, tiles)

    def test_growth_of_two_stores_names_both_measures(self):
        for lang, words in (('zh', 'iOS 按评分数，Android 按安装量'), ('en', 'iOS by ratings, Android by installs')):
            self.assertIn(words, make_board(self.out, lang=lang))

    def test_pictures_in_the_text(self):
        page = self.page('前文 [[fig: flows/01.png, evidence/flows/02.jpg, nope.png | 两张**图**]] 后文')
        self.assertEqual(page.count('class="zoom"'), 2)
        self.assertIn('<figcaption>两张<b>图</b></figcaption>', page)
        self.assertIn('no such picture in evidence/, left out: nope.png', make_board.said)
        self.assertNotIn('<figure', self.page('[[fig: ../raw.json | x]]\n\n[[fig: /etc/passwd | x]]').split('<main>')[1])

    def test_two_pictures_against_each_other(self):
        page = self.page('[[compare: ads/a.png | 广告里说的 | flows/01.png | 打开看到的 | 说明]]')
        self.assertEqual(page.count('<div class="half">'), 2)
        self.assertNotIn('class="half"', self.page('[[compare: ads/a.png | 左 | gone.png | 右 | 说明]]'))

    def test_a_drawing_is_cleaned_before_it_is_shown(self):
        evil = ('<svg viewBox="0 0 600 200" onload="alert(1)"><style>.a{fill:#166534;background:url(http://x.test/)}</style><script>alert(2)</script><foreignObject><div>x</div></foreignObject><image href="http://x.test/y.png"/>'
                '<a href="javascript:alert(3)"><text x="1" y="1">l</text></a><rect id="r" class="a" width="10" height="10" onclick="x()"/><use href="http://x.test#a"/><use href="#r"/><text x="20" y="50" font-size="14">R&D 25</text></svg>')
        page = self.page('```svg 图注\n%s\n```' % evil)
        drawn = page[page.index('<div class="draw"'):]
        drawn = drawn[:drawn.index('</svg>')].lower()
        for bad in ('script', 'onload', 'onclick', 'foreignobject', 'javascript', 'x.test', '<image', '<style', '<a '):
            self.assertNotIn(bad, drawn)
        self.assertIn('fill="#166534"', drawn)
        self.assertIn('r&amp;d 25', drawn)
        self.assertIn('<figcaption>图注</figcaption>', page)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.page('```svg\n<svg><rect></svg>\n```')

    def test_the_agents_words_cannot_become_markup(self):
        page = self.page('<img src=x onerror=alert(1)> [x](javascript:alert(1))')
        self.assertNotIn('<img src=x', page)
        self.assertNotIn('href="javascript', page)

    def test_the_outline_follows_the_agents_chapters(self):
        page = self.page('### 小标题甲\n\n正文\n\n### 小标题乙\n\n正文')
        outline = page[page.index('<nav class="side"'):page.index('</nav>')]
        for words in ('第一章', '小标题甲', '小标题乙'):
            self.assertIn(words, outline)

    def test_it_opens_on_a_desktop_and_says_so(self):
        kit = load_script('teardown-report.py')
        make_board(self.out)
        for args, opens, said, tried in (([self.out], True, 'opened: yes', 1), ([self.out], False, 'opened: no', 1), ([self.out, '--no-open'], True, 'opened: no', 0)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), unittest.mock.patch.object(sys, 'argv', ['teardown-report.py', *args]), unittest.mock.patch.object(kit.base, 'open_page', return_value=opens) as opener:
                kit.main()
            self.assertEqual(opener.call_count, tried)
            self.assertEqual(out.getvalue().strip().splitlines()[-2:], ['report.html: ' + os.path.join(self.out, 'report.html'), said])


class TestContract(unittest.TestCase):
    def setUp(self):
        self.text = read(SKILL, 'tools', 'teardown.md')

    def test_sizes(self):
        self.assertLessEqual(os.path.getsize(os.path.join(SKILL, 'SKILL.md')), 5500)
        self.assertLessEqual(os.path.getsize(os.path.join(SKILL, 'tools', 'teardown.md')), 8000)

    def test_the_sheet_and_the_scripts_agree(self):
        kit, report = load_script('teardown.py'), load_script('teardown-report.py')
        named = set(re.findall(r'`([a-z]+(?:-[a-z]+)*) ?(?:\[?--[^`]*)`', self.text)) & set(kit.DIGS)
        self.assertEqual(named, set(kit.DIGS))
        self.assertLessEqual(set(re.findall(r'`\[\[([a-z]+)\]\]`', self.text)), set(report.BLOCKS))
        self.assertIn('%d credits' % kit.BUDGET, self.text)

    def test_an_unclear_name_is_settled_with_the_user_first(self):
        start = self.text[self.text.index('## 1. Pull the base'):]
        self.assertLess(start.index('teardown.py --lookup "<query>"'), start.index('--out <new folder>'))
        self.assertIn('Let the user pick one', start)

    def test_four_specialists_at_once_and_the_board_first(self):
        for words in ('Start four subagents in one message', '**`product`**', '**`growth`**', '**`monetization`**', '**`community`**', 'The board (`report.html`) is the real deliverable', '`opened: yes|no`', 'drawing them into the board rather than replacing it'):
            self.assertIn(words, self.text)

    def test_what_needs_the_key_is_said(self):
        self.assertIn('need no login', self.text)
        self.assertIn('need the free Stringers key and no other account', self.text)
        self.assertIn('exit code 3', self.text)


if __name__ == '__main__':
    unittest.main()
