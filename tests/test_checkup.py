"""Offline regression tests for /checkup (checkup.py, checkup-report.py, tools/checkup.md). Standard library only."""
import argparse
import importlib.util
import io
import json
import os
import re
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'skills', 'stringers', 'scripts')
os.environ['STRINGERS_NO_OPEN'] = '1'


def load_script(name):
    spec = importlib.util.spec_from_file_location(re.sub(r'\W', '_', name[:-3]), os.path.join(SCRIPTS, name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ck = load_script('checkup.py')
rpt = load_script('checkup-report.py')

PNG_1X1 = (
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde'
    b'\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82'
)


class TestCheckupHelpers(unittest.TestCase):
    def test_parse_target_handles_urls_keys_and_numeric_ids(self):
        self.assertEqual(ck.parse_target('https://apps.apple.com/us/app/stringers/id6831580003'), ('ios', '6831580003', 'us'))
        self.assertEqual(ck.parse_target('https://apps.apple.com/cn/app/id6831580003?uo=4'), ('ios', '6831580003', 'cn'))
        self.assertEqual(ck.parse_target('https://play.google.com/store/apps/details?id=ai.nommie.app&hl=en'), ('play', 'ai.nommie.app', None))
        self.assertEqual(ck.parse_target('ios_6760958090'), ('ios', '6760958090', None))
        self.assertEqual(ck.parse_target('play_ai.nommie.app'), ('play', 'ai.nommie.app', None))
        self.assertEqual(ck.parse_target('6831580003'), ('ios', '6831580003', None))
        self.assertEqual(ck.parse_target('Nommie'), (None, None, None))

    def test_script_of_detects_scripts(self):
        self.assertEqual(ck.script_of('Stringers: Indie Startup Ideas'), 'Latin')
        self.assertEqual(ck.script_of('什么值得做-独立开发者出海选题'), 'Chinese')
        self.assertEqual(ck.script_of('習慣トラッカー'), 'Japanese')
        self.assertEqual(ck.script_of('습관 트래커'), 'Korean')

    def test_concise_error_compresses_429(self):
        msg = ck.concise_error('HTTP 429 今日免登录试查额度已用完...\nDaily trial limit...', 3)
        self.assertIn('https://stringers.io/start.html#key', msg)
        self.assertEqual(len(msg.splitlines()), 1)


class TestCheckupSelfAndFallbacks(unittest.TestCase):
    def test_self_survives_stringers_429_and_detects_diff_storefronts_and_play_twin(self):
        us_rec = {
            'trackId': 6760958090, 'trackName': 'Nommie - AI Calorie Tracker', 'bundleId': 'ai.nommie.app',
            'artistName': 'Kindly Robotics', 'artistId': 12345, 'version': '1.5.21',
            'releaseDate': '2026-04-01T00:00:00Z', 'currentVersionReleaseDate': '2026-12-30T00:00:00Z',
            'formattedPrice': 'Free', 'primaryGenreName': 'Health & Fitness', 'genres': ['Health & Fitness'],
            'languageCodesISO2A': ['EN'], 'sellerUrl': 'https://nommie.ai', 'userRatingCount': 289,
            'averageUserRating': 4.76, 'trackViewUrl': 'https://apps.apple.com/us/app/nommie/id6760958090',
            'artworkUrl512': 'https://example.com/icon.jpg',
            'screenshotUrls': ['https://example.com/us1.jpg', 'https://example.com/us2.jpg'],
            'description': 'Nommie is a calorie tracker with a pet.',
        }
        jp_rec = dict(us_rec, userRatingCount=0, averageUserRating=0, formattedPrice='無料',
                      screenshotUrls=['https://example.com/old1.jpg'],
                      description='Old calorie tracker description without pet.')
        us_html = '<p class="subtitle svelte-123">AI Food &amp; Macro Counter</p>"title":"In-App Purchases""leadingText":"Nommie Pro","trailingText":"$29.99""shouldAlwaysPresentExpanded"'

        def fake_store(call, what, url):
            if call == 'itunes.lookup' and 'apps of developer' in what:
                return json.dumps({'results': [{'kind': 'software', 'trackId': 6760958090, 'trackName': 'Nommie'}]})
            if call == 'itunes.lookup':
                return json.dumps({'results': [jp_rec if ', jp' in what else us_rec]})
            if call == 'apps.apple.com':
                return us_html
            return ''

        with tempfile.TemporaryDirectory() as tmp:
            ck.kit.OUT = tmp
            os.makedirs(os.path.join(tmp, 'data'), exist_ok=True)
            ck.kit.LOG = []
            args = argparse.Namespace(target='https://apps.apple.com/us/app/nommie/id6760958090',
                                      countries='us,jp', lang='zh', dir=tmp)
            with unittest.mock.patch.object(ck.kit, 'read_app', side_effect=SystemExit(3)), \
                 unittest.mock.patch.object(ck.kit, 'store', side_effect=fake_store), \
                 unittest.mock.patch.object(ck.kit, 'read_play', return_value={'installs': '5K+', 'iap_range': '$2.99 - $29.99'}), \
                 unittest.mock.patch.object(ck.kit, 'read_reviews', return_value={'items': [], 'glad': [], 'read': 0}), \
                 unittest.mock.patch.object(ck.kit, 'save_images', return_value=['evidence/self/icon.jpg', 'evidence/self/us-1.jpg', 'evidence/self/jp-1.jpg']):
                out = ck.cmd_self(args)
            self.assertIn('AI Food & Macro Counter', out)
            self.assertIn('diff (Latin)', out)
            self.assertIn('diff (1)', out)
            self.assertIn('Matching Google Play Twin [play_ai.nommie.app]', out)
            self.assertIn('Stringers DB lookup skipped', out)
            self.assertIn('HTTP 403 or temporary throttle', out)
            with open(os.path.join(tmp, 'data', 'self.json'), encoding='utf-8') as f:
                meta = json.load(f)
            self.assertEqual(meta['subtitle'], 'AI Food & Macro Counter')
            self.assertFalse(meta['in_stringers_db'])

    def test_aso_falls_back_to_apple_search_on_429_and_reports_self_rank(self):
        with tempfile.TemporaryDirectory() as tmp:
            ck.kit.OUT = tmp
            os.makedirs(os.path.join(tmp, 'data'), exist_ok=True)
            with open(os.path.join(tmp, 'data', 'self.json'), 'w', encoding='utf-8') as f:
                json.dump({'store': 'ios', 'id': '6760958090'}, f)
            ck.kit.LOG = []
            payload = json.dumps({'results': [
                {'trackId': 111, 'trackName': 'Cal AI', 'averageUserRating': 4.8, 'userRatingCount': 1000, 'formattedPrice': 'Free'},
                {'trackId': 6760958090, 'trackName': 'Nommie', 'averageUserRating': 4.76, 'userRatingCount': 289, 'formattedPrice': 'Free'},
            ]})
            args = argparse.Namespace(terms='ai calorie tracker', country='us', dir=tmp)
            with unittest.mock.patch.object(ck.ang, 'cmd_aso', side_effect=SystemExit(3)), \
                 unittest.mock.patch.object(ck.kit, 'store', return_value=payload):
                out = ck.cmd_aso_resilient(args)
            self.assertIn('Apple Search API top 2', out)
            self.assertIn('US / "ai calorie tracker": #2 (of 2 results)', out)

    def test_self_rank_lines_reports_lookup_failure_honestly_instead_of_top_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, 'data'), exist_ok=True)
            with open(os.path.join(tmp, 'data', 'self.json'), 'w', encoding='utf-8') as f:
                json.dump({'store': 'ios', 'id': '6760958090'}, f)
            with unittest.mock.patch.object(ck.kit, 'store', return_value=None), \
                 unittest.mock.patch.object(ck.time, 'sleep'):
                lines = ck.self_rank_lines(['calorie counter'], ['us'], tmp)
            text = '\n'.join(lines)
            self.assertIn('lookup failed', text)
            self.assertIn('does not mean unranked', text)
            self.assertNotIn('not in top 0', text)

    def test_parse_ios_page_shots_extracts_live_screenshots(self):
        blob = {'data': [{'data': {'shelfMapping': {'product_media_phone_': {'items': [
            {'screenshot': {'template': 'https://is1-ssl.mzstatic.com/image/thumb/PurpleSource221/1.png/{w}x{h}{c}.{f}', 'width': 1284, 'height': 2778, 'crop': 'bb'}},
        ]}}}}]}
        page = '<html><script id="serialized-server-data" type="application/json">%s</script></html>' % json.dumps(blob)
        shots = ck.parse_ios_page_shots(page)
        self.assertEqual(shots, ['https://is1-ssl.mzstatic.com/image/thumb/PurpleSource221/1.png/1284x2778bb.jpg'])

    def test_cmd_style_reports_directory_of_webps(self):
        with tempfile.TemporaryDirectory() as tmp:
            ck.kit.OUT = tmp
            os.makedirs(os.path.join(tmp, 'data'), exist_ok=True)

            def fake_run(*args):
                if args[:2] == ('styles', 'ref'):
                    out_p = args[args.index('-o') + 1]
                    os.makedirs(out_p, exist_ok=True)
                    with open(os.path.join(out_p, '01.webp'), 'wb') as f:
                        f.write(PNG_1X1)
                    return ''
                return '# Style brief'

            with unittest.mock.patch.object(ck, 'run_stringers', side_effect=fake_run):
                out = ck.cmd_style(argparse.Namespace(slug='peony-tablecloth', lang='zh', dir=tmp))
            self.assertIn('styles/peony-tablecloth.jpg/01.webp', out)


class TestCheckupReport(unittest.TestCase):
    def test_build_renders_score_scorecard_tool_modal_links_and_strangers_notice(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, 'evidence', 'self'), exist_ok=True)
            os.makedirs(os.path.join(tmp, 'evidence', 'peers'), exist_ok=True)
            os.makedirs(os.path.join(tmp, 'data'), exist_ok=True)
            for rel in ('self/icon.jpg', 'self/us-1.jpg', 'peers/ref-1.jpg'):
                with open(os.path.join(tmp, 'evidence', rel), 'wb') as f:
                    f.write(PNG_1X1)
            with open(os.path.join(tmp, 'data', 'self.json'), 'w', encoding='utf-8') as f:
                json.dump({
                    'name': 'Demo App', 'subtitle': 'Fast Tracker', 'icon': 'self/icon.jpg',
                    'meta': ['iOS · v1.0'], 'links': [{'label': 'App Store (US)', 'url': 'https://apps.apple.com/us/app/id123456789'}],
                }, f)
            board = {
                'lang': 'zh',
                'title': '核心底子过关，先补本地化',
                'score': 72,
                'score_note': '基于 4 项可见维度',
                'call': '先修短板',
                'tone': 'careful',
                'verdict': '主功能与界面已经达标，最明确的问题是非英语区未本地化。',
                'modules': [
                    {'name': '全球本地化', 'grade': 'D', 'tag': '明确硬伤', 'note': '非英语区仍显示旧版英文页', 'section': 1},
                    {'name': '界面质感', 'grade': 'A', 'tag': '优势项', 'note': '暖纸排版克制清晰', 'section': 1},
                    {'name': '引导与付费墙', 'grade': '-', 'tag': '公开不可见', 'note': '缺少首次打开录屏'},
                ],
                'facts': [{'label': '海外缺口', 'value': '7 国', 'note': '未本地化'}],
                'sections': [{
                    'heading': '一、本地化与对照',
                    'md': '对比同行截图：\n\n[[compare: self/us-1.jpg | 你的 App | peers/ref-1.jpg | 标杆 App | 首屏对比]]\n\n```svg 柱状对比\n<svg viewBox="0 0 760 80"><rect x="160" y="20" width="240" height="18" fill="#166534"/><text x="150" y="34" font-size="13" text-anchor="end" fill="#181715">Peer</text></svg>\n```',
                }],
                'next_tools': [
                    {'command': '/aso-localize', 'title': '补齐多语种商店页', 'why': '7 国本地词有热度但未覆盖'},
                ],
                'gaps': ['缺少 App Store Connect 转化漏斗数据'],
            }
            with open(os.path.join(tmp, 'checkup.json'), 'w', encoding='utf-8') as f:
                json.dump(board, f, ensure_ascii=False)
            buf = io.StringIO()
            with unittest.mock.patch.object(rpt.sys, 'argv', ['checkup-report.py', tmp, '--no-open']), redirect_stdout(buf):
                rpt.main()
            stdout = buf.getvalue()
            self.assertIn('link check skipped: no saved answers in data/*.txt', stdout)
            self.assertIn('2 pictures in place, 1 charts', stdout)
            with open(os.path.join(tmp, 'report.html'), encoding='utf-8') as f:
                html = f.read()
            self.assertIn('<strong>72</strong><span>/ 100</span>', html)
            self.assertIn('grade g-d', html)
            self.assertIn('grade g-a', html)
            self.assertIn('grade g-na', html)
            self.assertIn('href="#s1"', html)
            self.assertIn('href="https://stringers.io/toolbox/#aso-localize"', html)
            self.assertEqual(rpt.TOOLS_PAGE['en'], 'https://stringers.io/en/toolbox/')
            self.assertNotIn('copy-btn', html)

    def test_strangers_recognizes_pricing_and_storefront_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, 'data'), exist_ok=True)
            with open(os.path.join(tmp, 'data', 'pricing.txt'), 'w', encoding='utf-8') as f:
                f.write('1. ios:281941097 Bloomberg\n1. 6759285666 Empirio\n')
            board = {'sections': [{'heading': 'H', 'md': '[A](https://stringers.io/appdb/#app/ios_281941097) [B](https://stringers.io/appdb/#app/ios_6759285666) [C](https://stringers.io/appdb/#app/ios_999999999)'}]}
            odd, checked = rpt.checkup_strangers(board, tmp)
            self.assertTrue(checked)
            self.assertEqual(odd, ['ios_999999999'])


if __name__ == '__main__':
    unittest.main()
