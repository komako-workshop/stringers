"""Unit tests for /growth-map report compiler (skills/stringers/scripts/growth-map-report.py)."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, 'skills', 'stringers', 'scripts', 'growth-map-report.py')
os.environ['STRINGERS_NO_OPEN'] = '1'


def load_mod():
    spec = importlib.util.spec_from_file_location('growth_map_report', SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SAMPLE_MD = """---
title: AI 晚餐计划获量拆解
direction: AI 晚餐计划
asof: 2026-12-30
lang: zh
---

> **问卷即脚本。** 头部千万播放视频几乎都在拍填引导问卷。

## 引擎一：短视频矩阵

### 播放与收入分布

| App | 平台 | 月下载 | 估算月入 |
|---|---:|---:|---:|
| [Potto](https://stringers.io/appdb/#app/ios_6778760884) | iOS | 10万 | $65K |
| NeatEat | 安卓 | 16万 | $404K |

![2,935万播 · 8.9K粉｜Potto：6步引导即剧本](https://stringers.io/ads-media/om/7654996077086510349.mp4?v=3)
![疑投流 · 152.9万播｜TapCook：60刀预算揭晓58.85](https://stringers.io/ads-media/om/7696733543405276429.mp4?v=3)
![图文 215万播｜mochii：吐槽竞品轮播](https://stringers.io/ads-media/oc/7624847290846432542/slide_01.jpg)

## 数据边界

- 收入均为第三方估算，`CPI` 未公开。
"""


class TestGrowthMapReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_mod()

    def test_build_renders_folding_outline_tables_and_media(self):
        out = self.mod.build(SAMPLE_MD)
        self.assertIn('lang="zh-CN"', out)
        self.assertIn('AI 晚餐计划获量拆解', out)
        self.assertIn('class="verdict"', out)
        # 2-level folding TOC built from ## and ### headings
        self.assertIn('href="#s-1"', out)
        self.assertIn('href="#s-1-1"', out)
        self.assertIn('href="#s-2"', out)
        self.assertIn('class="tw"', out)
        # Playable video with #t=0.5 first-frame hint and image card in 3-col grid
        self.assertIn('class="mgrid"', out)
        self.assertIn('src="https://stringers.io/ads-media/om/7654996077086510349.mp4?v=3#t=0.5"', out)
        self.assertIn('class="pin warn"', out)
        self.assertIn('<img src="https://stringers.io/ads-media/oc/7624847290846432542/slide_01.jpg"', out)
        # Table + inline code + link
        self.assertIn('<table>', out)
        self.assertIn('<code>CPI</code>', out)
        self.assertIn('href="https://stringers.io/appdb/#app/ios_6778760884"', out)

    def test_english_without_frontmatter_uses_h1_title(self):
        md = '# How Meal Planners Acquire Users\n\n> Main takeaway.\n\n## Paid Ads\n\nBody text.\n'
        out = self.mod.build('---\nlang: en\n---\n' + md)
        self.assertIn('lang="en"', out)
        self.assertIn('How Meal Planners Acquire Users', out)
        self.assertIn('Copy for Agent', out)

    def test_escapes_html_and_rejects_javascript_links(self):
        md = '# Title <script>alert(1)</script>\n\n[bad](javascript:alert(1)) and **<b>bold</b>**\n'
        out = self.mod.build(md)
        self.assertNotIn('<script>alert(1)</script>', out)
        self.assertNotIn('javascript:alert(1)', out)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', out)

    def test_cli_end_to_end_and_no_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, 'report.md'), 'w', encoding='utf-8') as f:
                f.write(SAMPLE_MD)
            proc = subprocess.run([sys.executable, SCRIPT, tmp, '--no-open'], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = os.path.join(tmp, 'report.html')
            self.assertTrue(os.path.isfile(report))
            self.assertIn('report.html: ' + os.path.abspath(report), proc.stdout)
            self.assertIn('opened: no', proc.stdout)

    def test_cli_fails_cleanly_when_report_md_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run([sys.executable, SCRIPT, tmp, '--no-open'], capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn('missing', proc.stderr)

    def test_article_has_top_spacing_above_verdict(self):
        out = self.mod.build(SAMPLE_MD)
        self.assertIn('.article{margin-top:20px}', out)

    def test_copy_prompt_includes_verdict_and_chapters(self):
        import json, re
        out = self.mod.build(SAMPLE_MD)
        m = re.search(r'<script type="application/json" id="board-data">(.*?)</script>', out, re.S)
        self.assertIsNotNone(m)
        payload = json.loads(m.group(1))
        self.assertIn('问卷即脚本', payload['prompt'])
        self.assertIn('引擎一：短视频矩阵', payload['prompt'])
        self.assertIn('数据边界', payload['prompt'])
        self.assertNotIn('text-wrap:balance', out)

    def test_stringers_cli_exposes_keywords_scope_and_case_key(self):
        import io, urllib.error
        from unittest import mock
        cli_path = os.path.join(ROOT, 'skills', 'stringers', 'scripts', 'stringers.py')
        spec = importlib.util.spec_from_file_location('stringers_cli_gm', cli_path)
        cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli)
        parser = cli.build_parser()
        args = parser.parse_args(['market', 'list', '--keywords', 'calorie|卡路里,photo', '--scope', 'meta', '--rev-min', '10000'])
        self.assertEqual(args.keywords, 'calorie|卡路里,photo')
        self.assertEqual(args.scope, 'meta')
        self.assertEqual(args.rev_min, 10000.0)
        pargs = parser.parse_args(['market', 'plays', 'calorie', '--case-key', 'ios_123', '--offset', '20'])
        self.assertEqual(pargs.q, 'calorie')
        self.assertEqual(pargs.case_key, 'ios_123')
        self.assertEqual(pargs.offset, 20)

        # Transient HTTP 502 retries cleanly and succeeds
        calls = {'n': 0}
        class FakeResp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'ok'
        def flaky_urlopen(req, timeout=30):
            calls['n'] += 1
            if calls['n'] == 1:
                raise urllib.error.HTTPError(req.full_url, 502, 'Bad Gateway', {}, io.BytesIO(b'502'))
            return FakeResp()
        with mock.patch.object(cli.urllib.request, 'urlopen', side_effect=flaky_urlopen), \
             mock.patch.object(cli.time, 'sleep'):
            self.assertEqual(cli.http('https://stringers.io/test'), b'ok')
            self.assertEqual(calls['n'], 2)


if __name__ == '__main__':
    unittest.main()
