"""Tests for skills/stringers/scripts/stringers.py against a local mock of stringers.io. Standard library only."""
import ast
import http.server
import importlib.util
import io
import json
import os
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
import urllib.parse
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'skills', 'stringers', 'scripts', 'stringers.py')
KEY = 'wt_TestKey0123456789abcdefg'
JPG = b'\xff\xd8\xff\xe0fake-jpeg'


def tsv(*rows):
    return '\n'.join('\t'.join(row) for row in rows) + '\n'


def app(app_id, title, sub, cat, rev, one='', plays=()):
    return {'id': app_id, 'title': title, 'sub': sub, 'cat': cat, 'rev': rev, 'rat': 4.7, 'ratn': 1200, 'one': one,
            'tone': 'dark', 'plays': list(plays)}


def aso(cats):
    return json.dumps({'patterns': [{'id': 'DO-NOT-PRINT'}], 'apps': [
        app('111', 'Calm Nights', 'Relax and rest', cats[0], 900000, 'opens on a sleep score'),
        app('222', 'Sleep Tracker', 'Sleep sounds', cats[0], 500000, 'one', ['outcome-first-hero']),
        app('333', 'Budget Book', 'Money planner', cats[1], 100000)]})


def report(base):
    return ('<!-- Slide 1-3 URLs: %s | %s | %s -->\n\n# Sleep Tracker teardown\n'
            % tuple('https://is1-ssl.mzstatic.com/s%d.jpg/600x1300bb.jpg' % n for n in (1, 2, 3)))


def skills_archive():
    card = ('# Paper Shaders (`paper-shaders`)\n- Tier: S\n- Category: motion\n- Stars: 2k | Compare: gpu60 | License: MIT\n'
            '- Keywords: 液态玻璃, liquid glass\n\n## Avoid\n- plain pages\n')
    files = {
        'index.tsv': tsv(('slug', 'tier', 'cat', 'stars', 'compare', 'stack', 'summary', 'caveat'),
                         ('paper-shaders', 'S', 'motion', '2k', 'gpu60', 'react', 'Shader kit', 'heavy'),
                         ('slide-maker', 'A', 'print', '1k', 'image', 'web-any', 'Makes slides', 'none')),
        'excluded.md': '# list\n\n## Old Kit (`old-kit`)\n- 为什么被排除: archived\n\n## Other (`other`)\n- x\n',
        'cards/paper-shaders.md': card,
        'cards/slide-maker.md': '# Slide Maker (`slide-maker`)\n- Flags: 需自备 API\n- Keywords: slides, PPT\n',
    }
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w:gz') as tar:
        for name, text in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(text.encode())
            tar.addfile(info, io.BytesIO(text.encode()))
    return out.getvalue()


PLAYBOOK = ('---\ntitle: "T"\n---\n# Hard or soft paywall\n\nIntro.\n\n## Key takeaways\n\nAsk at step 5.\n\n'
            '## Steps\n\nDo this.\n\n### Pick the wall\n\nMeasure first.\n\n## Sources\n\nretention tables\n')
PB_HEAD = ('slug', 'published_date', 'category', 'title', 'description', 'url', 'md_url')
FILES = {
    '/aso/aso_1000_slim.json': aso(('健康健美', '财务')),
    '/en/aso/aso_1000_slim.json': aso(('Health & Fitness', 'Finance')),
    '/aso/reports/222.md': report(''),
    '/en/aso/reports/222.md': report(''),
    '/aso/reports/333.md': '# no slides here\n',
    '/flows/index.tsv': tsv(
        ('slug', 'name', 'category_en', 'mrr_usd', 'ads', 'screens', 'main_paywall', 'backlash_pct', 'flags', 'pricing', 'card_url'),
        ('bigfit', 'Big Fit', 'Fitness', '800000', '1', '9', '7', '61.0', 'free_trial', '$9.99/wk', 'u'),
        ('kindfit', 'Kind Fit', 'Fitness', '200000', '0', '6', '5', '12.5', 'exit_offer', '$29.99/yr', 'u'),
        ('nowall', 'No Wall Fit', 'Fitness', '100000', '0', '4', '', '', '', '', 'u'),
        ('scanly', 'Scanly', 'Business & Scanner', '90000', '0', '4', '3', '20.0', '', '', 'u')),
    '/flows/cards/kindfit.md': '# Kind Fit FLOW\n| 01 | Hook |\n',
    '/pricing/index.tsv': tsv(
        ('key', 'store', 'app_id', 'name', 'genre', 'category', 'rev_usd', 'confidence', 'sources',
         'week', 'month', 'year', 'lifetime', 'iap_count', 'iap_min', 'iap_max', 'backlash_pct', 'flows_flags', 'flows_slug', 'raw_top3'),
        ('ios:1', 'ios', '1', 'Big Fit', 'Health & Fitness', '健身', '800000', 'verified_flows', 'flows,store_iap',
         '9.99', '14.99', '59.99', '', '4', '9.99', '59.99', '61.0', 'free_trial', 'bigfit', ''),
        ('ios:2', 'ios', '2', 'Kind Fit', 'Health & Fitness', '健身', '200000', 'verified_appres', 'appres_v4',
         '', '9.99', '39.99', '79.99', '0', '', '', '', '', '', ''),
        ('ios:3', 'ios', '3', 'Steady Fit', 'Health & Fitness', '健身', '150000', 'explicit_iap_title', 'store_iap',
         '4.99', '11.99', '49.99', '', '3', '4.99', '49.99', '', '', '', ''),
        ('ios:4', 'ios', '4', 'Coin Fit', 'Health & Fitness', '健身', '50000', 'raw_iap_only', 'store_iap',
         '', '', '', '', '2', '0.99', '9.99', '', '', '', '100 Coins=$0.99')),
    '/flows/img/kindfit/05.jpg': JPG,
    '/flows/img/kindfit/06.jpg': '<html>not an image</html>',
    '/styles/index.tsv': tsv(
        ('slug', 'tier', 'mode', 'variants', 'accent', 'skeleton', 'mood', 'material', 'typeface', 'reskin_fits'),
        ('spine-still', 'S', 'light', 'light+dark', '#1C1C1C', 'editorial-list,timeline-tracker', 'editorial,bold', 'paper', 'condensed', 'poster still + condensed title + dated schedule list'),
        ('cinder-wall', 'S', 'dark', 'light+dark', '#0B0C0E', 'atmosphere-media', 'bold,warm', 'photo-poster', 'condensed', 'dimmed cover-wall backdrop + shouted headline'),
        ('honeyglass-rings', 'A', 'dark', 'dark', '#FDB751', 'data-console,hero-metric', 'warm,technical', 'glass', 'mono', 'spatial zone blobs with levels + preset switcher'),
        ('native', 'S', 'light', 'light+dark', '#007AFF', 'editorial-list', 'calm', 'native', 'sans', 'stock ios')),
    '/styles/cards/spine-still.md': '# Spine Still DESIGN.md\nCanvas `#FAF9F5`\n',
    '/styles/refs/spine-still.jpg': JPG + b'spine',
    '/styles/assets/cinder-wall-cover.webp': b'RIFF0000WEBPVP8 cover',
    '/styles/assets/cinder-wall-feed.webp': b'RIFF0000WEBPVP8 feed',
    '/styles/assets/cinder-wall-stats.webp': b'RIFF0000WEBPVP8 stats',
    '/styles/assets/cinder-wall-detail.webp': b'RIFF0000WEBPVP8 detail',
    '/brands/index.md': '# 品牌\n\n### 开发 & AI\n\nLinear (`linear`)、Fly.io (`fly-io`)\n\n### 生活\n\nAesop (`aesop`)\n',
    '/en/brands/index.md': '# Brands\n\n### Dev & AI\n\nLinear (`linear`), Fly.io (`fly-io`)\n\n### Living\n\nAesop (`aesop`)\n',
    '/brands/md/linear.md': 'zh spec', '/brands/md-en/linear.md': 'en spec', '/brands/md/aesop.md': 'only spec',
    '/brands/refs-zh/linear.jpg': JPG + b'zh', '/brands/refs/linear.jpg': JPG + b'en',
    '/playbooks/index.tsv': tsv(PB_HEAD,
                                ('hard-vs-soft', '2026-12-01', '变现与付费墙', '硬墙还是软墙', '付费墙放第几步', 'u', 'm'),
                                ('first-users', '2026-12-01', '获客与增长', '冷启动', '零预算 downloads 获客', 'u', 'm')),
    '/en/playbooks/index.tsv': tsv(PB_HEAD,
                                   ('hard-vs-soft', '2026-12-01', 'Monetization', 'Hard or soft paywall', 'Where it goes', 'u', 'm'),
                                   ('first-users', '2026-12-01', 'Growth', 'First users', 'No budget', 'u', 'm')),
    '/playbooks/hard-vs-soft/index.md': PLAYBOOK, '/en/playbooks/hard-vs-soft/index.md': PLAYBOOK.replace('Intro', 'English intro'),
    '/motion/index.tsv': tsv(
        ('slug', 'tier', 'category', 'interactive', 'gesture', 'title', 'en', 'stacks', 'swiftui_code', 'expo_code'),
        ('drum-roll', 'essential', 'numbers_pricing', '1', 'drag', '滚筒数字', 'Drum Roll', 'swiftui,expo',
         '/motion/code/swiftui/drum-roll.swift', '/motion/code/expo/drum-roll.tsx'),
        ('orb', 'signature', 'ai_orb_living', '0', 'ambient', '光球', 'Living Orb', 'swiftui', '/motion/code/swiftui/orb.swift', '')),
    '/motion/code/swiftui/drum-roll.swift': 'struct Drum {}\n', '/motion/code/expo/drum-roll.tsx': 'export {}\n',
    '/motion/code/swiftui/orb.swift': 'struct Orb {}\n', '/motion/posters/drum-roll.webp': b'RIFF0000WEBPVP8 ',
    '/skills/data/skills-cards.tar.gz': skills_archive(),
    '/ads/reports/o_9.md': 'static teardown',
}


class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self, status, body):
        body = body if isinstance(body, bytes) else body.encode('utf-8')
        self.send_response(status)
        if status == 302:
            self.send_header('Location', self.server.redirect)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def record(self, body=None):
        self.server.log.append({'method': self.command, 'path': self.path, 'body': body,
                                'agent': self.headers.get('User-Agent'), 'auth': self.headers.get('Authorization')})

    def do_GET(self):
        self.record()
        self.reply(*((200, FILES[self.path]) if self.path in FILES else (404, 'nope')))

    def do_POST(self):
        self.record(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
        self.reply(self.server.status, self.server.answer)

    def log_message(self, *args):
        pass


class CliCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=cls.server.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True).start()
        cls.base = 'http://127.0.0.1:%d' % cls.server.server_address[1]
        spec = importlib.util.spec_from_file_location('stringers_cli', SCRIPT)
        cls.cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.cli)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.server.log, self.server.status, self.server.answer, self.server.redirect = [], 200, 'live answer', ''
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.cache = os.path.join(tmp.name, 'cache')
        env = {k: v for k, v in os.environ.items() if k not in ('STRINGERS_API_KEY', 'STRINGER_KEY')}
        env.update(HOME=tmp.name, STRINGERS_CACHE_DIR=self.cache)
        for patch in (mock.patch.dict(os.environ, env, clear=True), mock.patch.object(self.cli, 'BASE', self.base)):
            patch.start()
            self.addCleanup(patch.stop)

    def run_cli(self, *argv, code=0):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch('sys.stdout', out), mock.patch('sys.stderr', err):
            got = self.cli.main(list(argv))
        self.assertEqual(got, code, out.getvalue() + err.getvalue())
        return out.getvalue() + err.getvalue()

    def save_key(self, text=KEY, mode=0o600):
        path = os.path.join(self.dir, '.config', 'stringers', 'key')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        os.chmod(path, mode)

    def posts(self):
        return [r for r in self.server.log if r['method'] == 'POST']

    def gets(self):
        return [r['path'] for r in self.server.log if r['method'] == 'GET']


class TestScript(unittest.TestCase):
    def test_is_executable_and_uses_only_the_standard_library(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        with open(SCRIPT, encoding='utf-8') as f:
            tree = ast.parse(f.read())
        names = {a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertLessEqual(names, set(getattr(sys, 'stdlib_module_names', names)))

    def test_help_lists_every_library(self):
        out = subprocess.run([sys.executable, SCRIPT, '--help'], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        for name in ('auth', 'aso', 'flows', 'styles', 'brands', 'playbooks', 'motion', 'ads', 'skills', 'market'):
            self.assertRegex(out.stdout, r'(?m)^    %s\s' % name)

    def test_every_command_in_the_docs_parses(self):
        spec = importlib.util.spec_from_file_location('stringers_docs', SCRIPT)
        cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli)
        with open(os.path.join(ROOT, 'skills', 'stringers', 'references', 'data-layer.md'), encoding='utf-8') as f:
            rows = [line for line in f if line.startswith('| ') and '`' in line]
        import shlex
        checked = 0
        for command in re.findall(r'`([a-z]+ [^`]+)`', '\n'.join(rows)):
            command = re.sub(r'\[(.*?)\]', r'\1', command).replace('…', 'x')
            cli.build_parser().parse_args(shlex.split(re.sub(r'<[^>]+>', '7', command)))
            checked += 1
        self.assertGreater(checked, 20)


class TestAccess(CliCase):
    def test_no_key_uses_the_trial_and_a_key_switches_to_the_full_door(self):
        self.run_cli('market', 'waves', '--limit', '3')
        self.save_key()
        self.run_cli('market', 'waves')
        trial, formal = self.posts()
        self.assertEqual((trial['path'], trial['auth']), ('/mcp/trial/call', None))
        self.assertEqual(trial['body'], {'tool': 'list_waves', 'args': {'limit': 3}})
        self.assertEqual((formal['path'], formal['auth']), ('/mcp/call', 'Bearer ' + KEY))

    def test_key_sources_and_whole_mcp_addresses(self):
        self.save_key('https://stringers.io/mcp/%s/\n' % KEY)
        self.assertEqual(self.cli.find_key(), (KEY, '~/.config/stringers/key'))
        os.environ['STRINGER_KEY'] = 'wt_second_name_0000'
        self.assertEqual(self.cli.find_key(), ('wt_second_name_0000', 'env STRINGER_KEY'))
        os.environ['STRINGERS_API_KEY'] = '"wt_first_name_00000"'
        self.assertEqual(self.cli.find_key(), ('wt_first_name_00000', 'env STRINGERS_API_KEY'))

    def test_status_never_prints_the_key_and_makes_no_call_unless_asked(self):
        self.assertIn('trial', self.run_cli('auth', 'status'))
        self.save_key(mode=0o644)
        out = self.run_cli('auth', 'status')
        self.assertIn('formal', out)
        self.assertIn('chmod 600', out)
        self.assertNotIn(KEY, out)
        self.assertEqual(self.server.log, [])
        self.assertIn('Connection: ok', self.run_cli('auth', 'status', '--check'))
        self.assertEqual(len(self.posts()), 1)

    def test_a_key_echoed_by_the_server_is_hidden_everywhere(self):
        for key in (KEY, 'legacy-secret-value'):
            self.save_key(key)
            for status, code in ((200, 0), (401, 3), (403, 3), (429, 3), (500, 2)):
                self.server.status, self.server.answer = status, 'you sent %s' % key
                self.assertNotIn(key, self.run_cli('market', 'feed', code=code))

    def test_a_malformed_key_is_reported_without_showing_it(self):
        self.save_key('abc def\nghi')
        out = self.run_cli('market', 'feed', code=3)
        self.assertIn('malformed', out)
        self.assertNotIn('abc', out)
        self.assertEqual(self.posts(), [])

    def test_a_redirect_does_not_carry_the_key_along(self):
        self.save_key()
        self.server.status, self.server.redirect = 302, self.base + '/flows/index.tsv'
        self.run_cli('market', 'feed')
        self.assertEqual([r['auth'] for r in self.server.log], ['Bearer ' + KEY, None])

    def test_walls_explain_how_to_get_a_key_in_both_languages(self):
        for status in (401, 403, 429):
            self.server.status = status
            out = self.run_cli('market', 'sql', 'select 1', code=3)
            for needle in ('https://stringers.io/start.html#key', 'https://stringers.io/en/start.html#key',
                           '~/.config/stringers/key', 'chmod 600', '不要把 key 贴进聊天', 'never paste it into the chat'):
                self.assertIn(needle, out)

    def test_per_minute_limit_is_not_mistaken_for_the_daily_one(self):
        self.server.status, self.server.answer = 429, 'Too many calls, slow down'
        out = self.run_cli('market', 'feed', code=3)
        self.assertIn('wait a minute', out)
        self.assertNotIn('chmod', out)

    def test_every_request_names_the_skill_as_user_agent(self):
        self.run_cli('market', 'feed')
        self.run_cli('flows', 'search')
        self.run_cli('brands', 'ref', 'linear', '-o', os.path.join(self.dir, 'x.jpg'))
        self.assertEqual({r['agent'] for r in self.server.log}, {'stringers-skill/1.0'})


class TestCache(CliCase):
    def test_index_is_downloaded_once_until_refresh_or_a_day_later(self):
        self.run_cli('flows', 'search')
        self.run_cli('flows', 'search', 'fit')
        self.assertEqual(self.gets(), ['/flows/index.tsv'])
        self.run_cli('flows', 'search', '--refresh')
        self.assertEqual(len(self.gets()), 2)
        cached = os.path.join(self.cache, os.listdir(self.cache)[0])
        os.utime(cached, (time.time() - 90000,) * 2)
        self.run_cli('flows', 'search')
        self.assertEqual(len(self.gets()), 3)

    def test_offline_uses_the_old_copy_and_says_so(self):
        self.run_cli('flows', 'search')
        with mock.patch.object(self.cli, 'BASE', 'http://127.0.0.1:9'):
            self.assertIn('Using the copy cached', self.run_cli('flows', 'search', '--refresh'))
            self.assertIn('Cannot reach', self.run_cli('motion', 'search', code=2))

    @unittest.skipUnless(hasattr(os, 'getuid'), 'POSIX only')
    def test_a_default_cache_folder_that_is_not_ours_is_not_used(self):
        del os.environ['STRINGERS_CACHE_DIR']
        os.mkdir(os.path.join(self.dir, 'elsewhere'))
        os.symlink(os.path.join(self.dir, 'elsewhere'), os.path.join(self.dir, 'stringers-cache'))
        real = os.path.join
        with mock.patch.object(self.cli.os.path, 'join', lambda *p: real(self.dir, *p[1:]) if p[0] == '/tmp' else real(*p)):
            path = self.cli.cache_dir()
        self.assertTrue(path.endswith('stringers-cache-%d' % os.getuid()))
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o700)


class TestLibraries(CliCase):
    def test_aso_search_ranks_titles_first_and_stays_compact(self):
        out = self.run_cli('aso', 'search', 'sleep', '--limit', '1')
        self.assertIn('2 of 3 apps match "sleep", showing 1', out)
        self.assertIn('222  $500,000/mo est.  [健康健美]', out)
        self.assertNotIn('Calm Nights', out)
        self.assertNotIn('DO-NOT-PRINT', out)

    def test_aso_category_works_in_either_language(self):
        self.assertIn('Budget Book', self.run_cli('aso', 'search', '--cat', 'finance'))
        self.assertIn('Budget Book', self.run_cli('aso', 'search', '--cat', '财务', '--lang', 'en'))
        self.assertIn('Categories:', self.run_cli('aso', 'search', '--cat', 'boats', code=2))
        self.assertRegex(self.run_cli('aso', 'categories', '--lang', 'en'), r'2  Health & Fitness')

    def test_aso_get_opens_with_the_direct_link(self):
        self.assertTrue(self.run_cli('aso', 'get', '222').startswith(
            'Store page with all screenshots: https://stringers.io/aso/?app=222\n'))
        self.assertIn('https://stringers.io/en/aso/?app=222', self.run_cli('aso', 'get', 'ios_222', '--lang', 'en'))
        self.assertIn('market app ios_999', self.run_cli('aso', 'get', '999', code=2))
        self.run_cli('aso', 'get', '../x', code=2)

    def test_aso_images_saves_three_slides(self):
        asked, real = [], self.cli.http

        def fake(url, *args, **kwargs):
            if 'mzstatic' in url:
                asked.append(url)
                return JPG
            return real(url, *args, **kwargs)
        folder = os.path.join(self.dir, 'refs')
        with mock.patch.object(self.cli, 'http', fake):
            self.run_cli('aso', 'images', '222', '-o', folder)
        self.assertEqual(sorted(os.listdir(folder)), ['slide_1.jpg', 'slide_2.jpg', 'slide_3.jpg'])
        self.assertEqual(len(asked), 3)
        self.assertIn('no slide images', self.run_cli('aso', 'images', '333', code=2))

    def test_aso_keywords_sends_one_live_call(self):
        self.run_cli('aso', 'keywords', 'sleep tracker, snore', '--country', 'GB')
        self.assertEqual(self.posts()[0]['body'], {'tool': 'check_aso_keywords', 'args': {
            'terms': 'sleep tracker,snore', 'country': 'gb', 'lang': 'zh'}})
        self.run_cli('aso', 'keywords', 'a,b,c,d,e,f', code=2)
        self.assertEqual(len(self.posts()), 1)

    def test_flows_filters(self):
        clean = self.run_cli('flows', 'search', 'fit', '--max-backlash', '25')
        self.assertIn('kindfit', clean)
        for other in ('bigfit', 'nowall'):                     # too high, and unknown is not "low"
            self.assertNotIn(other, clean)
        self.assertIn('bigfit', self.run_cli('flows', 'search', '--min-backlash', '45'))
        self.assertNotIn('nowall', self.run_cli('flows', 'search', '--has-paywall'))
        self.assertNotIn('scanly', self.run_cli('flows', 'search', '--has-pricing'))
        self.assertIn('scanly', self.run_cli('flows', 'search', '--cat', 'scanner'))
        out = self.run_cli('flows', 'search', 'fitness')
        self.assertLess(out.index('bigfit'), out.index('kindfit'))          # equal match: higher revenue first
        self.assertIn('No flow matches', self.run_cli('flows', 'search', 'zebra', code=1))

    def test_flows_get_and_img(self):
        self.assertIn('Kind Fit FLOW', self.run_cli('flows', 'get', 'https://stringers.io/flows/kindfit/'))
        self.assertIn('Did you mean: kindfit', self.run_cli('flows', 'get', 'kindfitt', code=2))
        path = os.path.join(self.dir, 'shot.jpg')
        self.run_cli('flows', 'img', 'kindfit', '5', '-o', path)
        with open(path, 'rb') as f:
            self.assertEqual(f.read(), JPG)
        self.assertIn('did not return an image', self.run_cli('flows', 'img', 'kindfit', '06', '-o', path, code=2))
        self.assertIn('No screenshot 07', self.run_cli('flows', 'img', 'kindfit', '07', '-o', path, code=2))
        with open(path, 'rb') as f:
            self.assertEqual(f.read(), JPG)                    # a failed download leaves the old file alone

    def test_styles(self):
        out = self.run_cli('styles', 'search', 'schedule')
        self.assertIn('1 of 3 styles match "schedule"', out)
        self.assertIn('spine-still  [S · light (light+dark) · #1C1C1C]', out)
        self.assertNotIn('native', self.run_cli('styles', 'search'))
        self.assertIn('honeyglass-rings', self.run_cli('styles', 'search', '--skeleton', 'data-console', '--mode', 'dark', '--tier', 'A', '--material', 'glass'))
        self.assertIn('Unknown skeleton', self.run_cli('styles', 'search', '--skeleton', 'bogus', code=2))
        self.assertIn('# Spine Still DESIGN.md', self.run_cli('styles', 'get', 'spine-still'))
        design = os.path.join(self.dir, 'DESIGN.md')
        self.run_cli('styles', 'get', 'spine-still', '-o', design)
        self.assertIn('Did you mean: spine-still', self.run_cli('styles', 'get', 'spine-stil', '-o', design, code=2))
        with open(design, encoding='utf-8') as f:
            self.assertIn('# Spine Still', f.read())                    # failed lookup never clobbers DESIGN.md
        ref = os.path.join(self.dir, 'spine.jpg')
        self.assertIn('https://stringers.io/en/styles/?s=spine-still', self.run_cli('styles', 'ref', 'spine-still', '--lang', 'en', '-o', ref))
        with open(ref, 'rb') as f:
            self.assertEqual(f.read(), JPG + b'spine')
        quad_dir = os.path.join(self.dir, 'cinder-quad')
        self.assertIn('cinder-wall-cover.webp', self.run_cli('styles', 'ref', 'cinder-wall', '-o', quad_dir))
        self.assertTrue(os.path.isfile(os.path.join(quad_dir, 'cinder-wall-detail.webp')))
        sheet_dir = os.path.join(self.dir, 'sheet')
        sheet_out = self.run_cli('styles', 'sheet', 'spine-still,cinder-wall', '--no-png', '--lang', 'en', '-o', sheet_dir)
        self.assertIn('https://stringers.io/en/styles/?pick=spine-still,cinder-wall', sheet_out)
        self.assertTrue(os.path.isfile(os.path.join(sheet_dir, 'sheet.html')))
        self.assertTrue(os.path.isfile(os.path.join(sheet_dir, 'refs', 'spine-still.jpg')))
        self.assertTrue(os.path.isfile(os.path.join(sheet_dir, 'refs', 'cinder-wall-feed.webp')))
        with open(os.path.join(sheet_dir, 'sheet.html'), encoding='utf-8') as f:
            sheet_html = f.read()
        self.assertIn('cinder-wall', sheet_html)
        self.assertIn('data:image/webp;base64,', sheet_html)
        self.assertIn('Did you mean: cinder-wall', self.run_cli('styles', 'sheet', 'cinder-wal', code=2))

    def test_brands(self):
        self.assertIn('1. linear  Linear  [开发 & AI / Dev & AI]', self.run_cli('brands', 'search', 'linear'))
        self.assertIn('fly-io', self.run_cli('brands', 'search', 'fly'))
        self.assertIn('zh spec', self.run_cli('brands', 'get', 'linear'))
        self.assertIn('en spec', self.run_cli('brands', 'get', 'linear', '--lang', 'en'))
        self.assertIn('only spec', self.run_cli('brands', 'get', 'aesop', '--lang', 'en'))
        design = os.path.join(self.dir, 'DESIGN.md')
        self.run_cli('brands', 'get', 'linear', '-o', design)
        self.assertIn('Did you mean: linear', self.run_cli('brands', 'get', 'linearr', '-o', design, code=2))
        with open(design, encoding='utf-8') as f:
            self.assertEqual(f.read(), 'zh spec')
        for lang in ('zh', 'en'):
            path = os.path.join(self.dir, lang + '.jpg')
            self.run_cli('brands', 'ref', 'linear', '--lang', lang, '-o', path)
            with open(path, 'rb') as f:
                self.assertEqual(f.read(), JPG + lang.encode())

    def test_playbooks(self):
        self.assertIn('变现与付费墙 (1)', self.run_cli('playbooks', 'list'))
        for words in ('paywall', '付费墙', '硬墙软墙怎么选'):         # either language, or an unbroken phrase
            self.assertIn('1. hard-vs-soft', self.run_cli('playbooks', 'grep', words))
        self.run_cli('playbooks', 'grep', 'loads', code=1)     # not the middle of "downloads"
        digest = self.run_cli('playbooks', 'read', 'hard-vs-soft')
        self.assertIn('Ask at step 5.', digest)
        self.assertNotIn('Measure first.', digest)
        self.assertIn('  Pick the wall', digest)
        self.assertIn('https://stringers.io/playbooks/hard-vs-soft/', digest)
        self.assertIn('Measure first.', self.run_cli('playbooks', 'read', 'hard-vs-soft', '--section', 'steps'))
        self.assertIn('mentions it most', self.run_cli('playbooks', 'read', 'hard-vs-soft', '--section', 'retention'))
        self.run_cli('playbooks', 'read', 'hard-vs-soft', '--section', 'zebra', code=1)
        english = self.run_cli('playbooks', 'read', 'hard-vs-soft', '--full', '--lang', 'en')
        self.assertIn('English intro', english)
        self.assertIn('https://stringers.io/en/playbooks/hard-vs-soft/', english)

    def test_motion(self):
        out = self.run_cli('motion', 'search', 'orb', '--lang', 'en')
        self.assertIn('Living Orb', out)
        self.assertIn('https://stringers.io/en/motion/?m=orb', out)
        self.run_cli('motion', 'get', 'drum-roll', '-o', self.dir)
        for name in ('drum-roll.swift', 'drum-roll.tsx', 'drum-roll.webp'):
            self.assertTrue(os.path.isfile(os.path.join(self.dir, name)), name)
        self.assertNotIn('Expo source', self.run_cli('motion', 'get', 'orb', '-o', self.dir))

    def test_skills_search_reads_card_keywords_and_names_rejected_ones(self):
        out = self.run_cli('skills', 'search', '液态玻璃')
        self.assertIn('paper-shaders  [motion · Tier S · 2k★ · MIT]', out)
        self.assertNotIn('slide-maker', out)
        self.assertIn('slide-maker', self.run_cli('skills', 'search', '--cat', 'print'))
        self.assertIn('## Avoid', self.run_cli('skills', 'get', 'paper-shaders'))
        rejected = self.run_cli('skills', 'get', 'old-kit')
        self.assertIn('NOT recommended', rejected)
        self.assertNotIn('Other', rejected)
        self.run_cli('skills', 'get', 'made-up-skill', code=2)

    def test_skills_search_names_an_excluded_skill_however_it_is_spaced(self):
        for query in ('old-kit', 'is Old Kit any good', 'oldkit'):
            self.assertIn('! old-kit: ', self.run_cli('skills', 'search', query), query)
        self.assertNotIn('!', self.run_cli('skills', 'search', 'slides'))
        self.run_cli('skills', 'search', 'kitten', code=1)

    def test_skills_hard_limits(self):
        self.assertNotIn('paper-shaders', self.run_cli('skills', 'search', '--stack', 'vue'))         # a React Skill
        self.assertIn('slide-maker', self.run_cli('skills', 'search', '--stack', 'vue'))              # web-any fits any web stack
        self.assertIn('paper-shaders', self.run_cli('skills', 'search', '--stack', 'NextJS,tailwind'))
        self.run_cli('skills', 'search', '--stack', 'swiftui', code=1)
        self.assertNotIn('slide-maker', self.run_cli('skills', 'search', '--commercial'))             # no license on its card
        self.assertNotIn('slide-maker', self.run_cli('skills', 'search', '--free'))                   # needs an API key
        self.assertNotIn('slide-maker', self.run_cli('skills', 'search', '--gpu60'))
        self.assertNotIn('paper-shaders', self.run_cli('skills', 'search', '--tier', 'a'))
        self.assertNotIn('paper-shaders', self.run_cli('skills', 'search', '--without', 'react'))
        self.run_cli('skills', 'search', '--tier', 'Z', code=2)

    def test_skills_stack_and_license_rules(self):
        fits = lambda tags, stack: self.cli.fits_stack(set(tags.split()), set(stack.split()))
        for tags, stack in (('react tailwind', 'next.js'), ('web-any', 'react'), ('html css', 'svelte'), ('ios', 'swiftui'),
                            ('mobile-any', 'flutter'), ('expo', 'react-native'), ('react remotion', 'remotion'), ('pptx', 'pptx')):
            self.assertTrue(fits(tags, stack), (tags, stack))
        for tags, stack in (('vue tailwind', 'react tailwind'), ('react', 'swiftui'), ('swiftui ios', 'expo'), ('web-any', 'swiftui'),
                            ('react', 'react-native'), ('pptx', 'react')):
            self.assertFalse(fits(tags, stack), (tags, stack))
        for name in ('MIT', 'Apache-2.0', 'BSD-3-Clause', 'CC-BY-4.0', 'CC0-1.0'):
            self.assertTrue(self.cli.COMMERCIAL_OK.match(name), name)
        for name in ('AGPL-3.0', 'GPL-3.0', 'CC-BY-NC-4.0', 'CC-BY-SA-4.0', '未检出', '自定义协议(实测报告记为 MIT)', ''):
            self.assertFalse(self.cli.COMMERCIAL_OK.match(name), name)

    def test_skills_get_takes_several_and_reports_the_unknown_one(self):
        out = self.run_cli('skills', 'get', 'paper-shaders,slide-maker', 'old-kit')
        for part in ('# Paper Shaders', '# Slide Maker', 'NOT recommended', 'archived'):
            self.assertIn(part, out)
        out = self.run_cli('skills', 'get', 'paper-shaders,slide-makr', code=2)
        self.assertIn('# Paper Shaders', out)
        self.assertIn('Did you mean: slide-maker?', out)

    def test_skills_excluded_lists_and_looks_up(self):
        out = self.run_cli('skills', 'excluded')
        self.assertIn('2 of 2 excluded', out)
        self.assertIn('- old-kit: archived', out)
        self.assertIn('为什么被排除: archived', self.run_cli('skills', 'excluded', 'old kit'))
        self.run_cli('skills', 'excluded', 'paper-shaders', code=1)

    def board(self, *argv, code=0):
        return self.run_cli('skills', 'board', '--title', '给 SaaS 做落地页', '--summary', '先装 #1，再叠 #2。', *argv, code=code)

    def test_skills_board_link_round_trips_every_field(self):
        reasons = ('理由 A：「引号」& 100% #1 a=b', 'reason B / with spaces?')
        out = self.board('--pick', 'slide-maker=' + reasons[0], '--pick', 'paper-shaders=' + reasons[1], '--tags', 'Next.js 15,React 19')
        url = out.splitlines()[0]
        self.assertTrue(url.startswith(self.cli.BASE + '/skills/?pick=slide-maker,paper-shaders&q='), url)
        self.assertRegex(url.split('?', 1)[1], r'^[A-Za-z0-9%&=,._~-]+$')
        fields = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query, strict_parsing=True)
        self.assertEqual(fields['w'][0].split('|'), list(reasons))
        self.assertEqual((fields['q'], fields['s'], fields['tags']), (['给 SaaS 做落地页'], ['先装 #1，再叠 #2。'], ['Next.js 15,React 19']))
        self.assertIn('#2 paper-shaders · Tier S · 2k★ · MIT', out)
        english = self.board('--pick', 'slide-maker=x', '--lang', 'en').splitlines()[0]
        self.assertTrue(english.startswith(self.cli.BASE + '/en/skills/?pick=slide-maker&q='), english)
        self.assertNotIn('tags=', english)
        facts = self.board('--pick', 'slide-maker=x', '--lang', 'en').split('\n\n', 1)[1]
        self.assertIn('bring your own API key', facts)
        self.assertEqual(self.cli.in_english('未检出(仓库根目录无标准 LICENSE,商用前须自查)'), 'no license file found')
        self.assertEqual(self.cli.in_english('AGPL-3.0(copyleft,商用须开源衍生作)'), 'AGPL-3.0')

    def test_skills_board_refuses_what_the_page_would_drop_or_cut(self):
        for picks, why in ((['old-kit=x'], 'was tested and excluded (archived)'), (['made-up=x'], 'No Skill "made-up"'),
                           (['slide-maker'], 'needs a reason'), (['slide-maker=a|b'], 'needs a reason'),
                           (['slide-maker=a', 'slide-maker=b'], 'picked twice'), (['slide-maker=' + 'x' * 141], '141 characters'),
                           (['slide-maker=x'] * 13, 'at most 12')):
            out = self.board(*[a for p in picks for a in ('--pick', p)], code=2)
            self.assertIn(why, out)
            self.assertNotIn('?pick=', out)
        self.assertIn('at most 6', self.board('--pick', 'slide-maker=x', '--tags', 'a,b,c,d,e,f,g', code=2))

    def test_pricing_search_benchmarks_and_categories(self):
        out = self.run_cli('pricing', 'search', 'fitness')
        self.assertIn('4 of 4 apps', out)
        self.assertIn('3 with explicit billing period', out)
        self.assertIn('Monthly  (n=  3): P25 $10.99 · Median $11.99 · P75 $13.49', out)
        self.assertIn('Annual   (n=  3): P25 $44.99 · Median $49.99 · P75 $54.99', out)
        self.assertIn('Annual/Monthly multiple (n=3): Median 4.0x', out)
        self.assertIn('Big Fit', out)
        self.assertIn('raw IAPs ($0.99–$9.99)', out)
        exp_only = self.run_cli('pricing', 'search', 'fitness', '--explicit-only')
        self.assertNotIn('Coin Fit', exp_only)
        cats = self.run_cli('pricing', 'categories')
        self.assertIn('健身', cats)
        self.assertIn('$11.99/mo · $49.99/yr', cats)


class TestLiveTools(CliCase):
    def sent(self, *argv):
        self.server.log.clear()
        self.assertIn('live answer', self.run_cli(*argv))
        return self.posts()[0]['body']['tool'], self.posts()[0]['body']['args']

    def test_ads(self):
        self.assertEqual(self.sent('ads', 'search', 'sleep', '--platform', 'tiktok', '--track', 'ads', '--boost-only', '--limit', '2'),
                         ('search_ad_plays', {'q': 'sleep', 'platform': 'tiktok', 'track': 'ads', 'boost_only': True,
                                              'limit': 2, 'lang': 'zh'}))
        self.assertEqual(self.sent('ads', 'get', 'o_9', '--lang', 'en'), ('get_ad_teardown', {'ad_id': 'o_9', 'lang': 'en'}))
        self.run_cli('ads', 'get', '../../x', code=2)

    def test_ad_teardown_falls_back_to_the_free_file_when_the_quota_is_gone(self):
        self.server.status = 429
        self.assertIn('static teardown', self.run_cli('ads', 'get', 'o_9'))
        self.assertIn('start.html#key', self.run_cli('ads', 'get', 'o_404', code=3))

    def test_market_aliases_send_the_documented_tools_and_arguments(self):
        for argv, expected in (
            (('search', 'sleep sounds', '--rev-min', '1000', '--age-max', '365', '--small-team'),
             ('search_apps', {'query': 'sleep sounds', 'rev_min': 1000.0, 'age_max_days': 365, 'small_team': True})),
            (('list', '--category', 'x', '--sort', 'rev', '--limit', '4'), ('list_apps', {'category': 'x', 'sort': 'rev', 'limit': 4})),
            (('app', 'ios_1', '--sections', 'ads'), ('get_app', {'key': 'ios_1', 'sections': 'ads'})),
            (('waves', 'recipe'), ('list_waves', {'q': 'recipe'})),
            (('wave', 'ios_1'), ('get_wave', {'key': 'ios_1'})),
            (('early',), ('list_early_apps', {})),
            (('feed', '--day', '2026-12-24'), ('feed', {'day': '2026-12-24'})),
            (('plays', '--case-q', 'reddit'), ('plays', {'case_q': 'reddit'})),
            (('reviews', 'ios_1,ios_2', 'ios_3', '--max-rating', '2'), ('get_reviews', {'keys': ['ios_1', 'ios_2', 'ios_3'], 'max_rating': 2})),
            (('compare', 'ios_1', 'ios_2'), ('compare_apps', {'keys': ['ios_1', 'ios_2']})),
            (('sql', 'select 1'), ('query_sql', {'sql': 'select 1'})),
            (('call', 'any_tool', '{"a": [1]}'), ('any_tool', {'a': [1]})),
        ):
            with self.subTest(argv=argv):
                self.assertEqual(self.sent('market', *argv), expected)

    def test_bad_json_is_caught_before_any_call(self):
        self.assertIn('not valid JSON', self.run_cli('market', 'call', 'feed', '{bad', code=2))
        self.run_cli('market', 'call', 'feed', '[1]', code=2)
        self.assertEqual(self.posts(), [])

    def test_an_argument_error_shows_the_servers_own_hint(self):
        self.server.status, self.server.answer = 400, '没有参数 zzz。能用的:day、q'
        self.assertIn('能用的:day、q', self.run_cli('market', 'call', 'feed', '{"zzz":1}', code=2))


if __name__ == '__main__':
    unittest.main()
