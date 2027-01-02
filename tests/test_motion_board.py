import json
import os
import subprocess
import sys
import tempfile
import unittest

os.environ['STRINGERS_NO_OPEN'] = '1'

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'skills', 'stringers', 'scripts', 'build-motion-board.py')
CLI_DIR = os.path.join(ROOT, 'skills', 'stringers', 'scripts')


class TestMotionBoard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, manifest_path, out_dir=None, extra=()):
        cmd = [sys.executable, SCRIPT, manifest_path]
        if out_dir:
            cmd += ['-o', out_dir]
        cmd += list(extra)
        env = dict(os.environ, STRINGERS_NO_OPEN='1')
        return subprocess.run(cmd, capture_output=True, text=True, env=env, check=True)

    def test_builds_interactive_html_board_with_single_and_all_copy(self):
        before_path = os.path.join(self.dir, 'b1.html')
        after_path = os.path.join(self.dir, 'a1.html')
        with open(before_path, 'w', encoding='utf-8') as f:
            f.write('<!doctype html><body><button>Before</button></body>')
        with open(after_path, 'w', encoding='utf-8') as f:
            f.write('<!doctype html><body><button>After Spring</button></body>')

        manifest = {
            'lang': 'zh',
            'app': {'name': '测试 App', 'stack': 'Expo 54'},
            'summary': '挑了 2 处最值得加动效的地方。',
            'items': [
                {
                    'id': 'balance',
                    'name': '首页余额滚筒',
                    'short_name': '余额滚筒',
                    'recommended': True,
                    'freq': '变动时',
                    'hook': '数字不再硬跳。',
                    'specs': [['弹簧', 'stiffness=210 / damping=16.5']],
                    'why_title': '最推荐',
                    'why': '第一屏最有回响。',
                    'refs': [{'slug': '3d-drum-balance-pop-in', 'label': '3D 滚筒余额'}],
                    'before_html': 'b1.html',
                    'after_html': 'a1.html',
                    'files': 'MotionKit.tsx',
                },
                {
                    'id': 'swipe',
                    'name': '明细左滑操作',
                    'short_name': '明细左滑',
                    'hook': '单手左滑拉出编辑与删除。',
                    'refs': ['swipe-to-action-spring-row'],
                    'demo_html_content': '<!doctype html><body><div>Interactive Demo</div></body>',
                },
            ],
            'leave_alone': [['底栏', '已经够顺手']],
            'notes': ['网页试不出震动，最终以真机为准。'],
            'callout': '顺手提醒一句。',
        }
        mpath = os.path.join(self.dir, 'board.json')
        with open(mpath, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, ensure_ascii=False)

        out_dir = os.path.join(self.dir, 'out')
        res = self._run(mpath, out_dir)
        self.assertIn('opened: no', res.stdout)
        target = os.path.join(out_dir, 'index.html')
        self.assertIn(target, res.stdout)
        self.assertTrue(os.path.isfile(target))

        with open(target, encoding='utf-8') as f:
            html = f.read()
        self.assertIn('给「测试 App」加 2 处动效', html)
        self.assertIn('data-copy-one="balance"', html)
        self.assertIn('data-copy-one="swipe"', html)
        self.assertIn('data-copy-all', html)
        self.assertIn('3d-drum-balance-pop-in', html)
        self.assertIn('After Spring', html)
        self.assertIn('Interactive Demo', html)
        self.assertIn('顺手提醒一句', html)

    def test_builds_video_board_and_copies_local_videos(self):
        v1 = os.path.join(self.dir, 'demo-before.mp4')
        v2 = os.path.join(self.dir, 'demo-after.mp4')
        with open(v1, 'wb') as f:
            f.write(b'fake-mp4-before')
        with open(v2, 'wb') as f:
            f.write(b'fake-mp4-after')

        manifest = {
            'lang': 'en',
            'app': {'name': 'Ledger'},
            'items': [
                {
                    'id': 'send',
                    'name': 'Send button flight',
                    'before_video': 'demo-before.mp4',
                    'after_video': 'demo-after.mp4',
                    'refs': [{'slug': 'send-paper-plane-micro-flight', 'label': 'Paper Plane'}],
                }
            ],
        }
        mpath = os.path.join(self.dir, 'board.json')
        with open(mpath, 'w', encoding='utf-8') as f:
            json.dump(manifest, f)

        out_dir = os.path.join(self.dir, 'out-en')
        res = self._run(mpath, out_dir, extra=('--no-open',))
        self.assertIn('opened: no', res.stdout)
        self.assertTrue(os.path.isfile(os.path.join(out_dir, 'demo-before.mp4')))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, 'demo-after.mp4')))

        with open(os.path.join(out_dir, 'index.html'), encoding='utf-8') as f:
            html = f.read()
        self.assertIn('1 motion upgrades for Ledger', html)
        self.assertIn('data-video-card', html)
        self.assertIn('data-copy-one="send"', html)
        self.assertNotIn('class="btn all-lg"', html)  # single pick hides redundant "do all" button

    def test_motion_cli_helpers_classify_gpu_and_expand_intents(self):
        if CLI_DIR not in sys.path:
            sys.path.insert(0, CLI_DIR)
        import stringers

        self.assertEqual(
            stringers.motion_profile({'slug': 'particle-ring-score-reveal', 'category': 'feedback_celebration', 'tier': 'signature'}),
            ('gpu/shader', 'showcase'),
        )
        self.assertEqual(
            stringers.motion_profile({'slug': 'swipe-to-action-spring-row', 'category': 'menus_sheets', 'tier': 'essential'}),
            ('spring/geometry', 'widget'),
        )
        self.assertEqual(stringers.expand_motion_query('完成打卡'), 'confirm')
        self.assertEqual(stringers.expand_motion_query('loading submit'), 'confirm')
        self.assertEqual(stringers.expand_motion_query('首页余额'), 'drum')
        self.assertEqual(stringers.expand_motion_queries('balance roll'), ('drum', 'number'))

        src = (
            "import { Canvas } from '@shopify/react-native-skia';\n"
            "import * as Haptics from 'expo-haptics';\n"
            "const a = spring(t, 17, 0.78);\n"
            "withSpring(0, { stiffness: 305, damping: 28 });\n"
        )
        summary = stringers.extract_motion_summary(src)
        self.assertIn('Skia', summary['uses'])
        self.assertIn('Haptics', summary['uses'])
        self.assertTrue(any('17, 0.78' in s for s in summary['springs']))
        self.assertTrue(any('stiffness: 305' in s for s in summary['springs']))

    def test_missing_manifest_exits_cleanly_without_traceback(self):
        res = subprocess.run(
            [sys.executable, SCRIPT, '/nonexistent/board.json', '--no-open'],
            capture_output=True, text=True,
        )
        self.assertEqual(res.returncode, 1)
        self.assertIn('error:', res.stderr)
        self.assertNotIn('Traceback', res.stderr)


if __name__ == '__main__':
    unittest.main()
