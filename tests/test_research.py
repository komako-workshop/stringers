"""Regression tests for the Stringers Playbooks track (references/research.md + scripts/research.py).

The track and the script keep the name `research` for existing callers; they serve the 54 playbooks
via the unified Stringers API (`search_playbooks` / `read_playbook` on POST /mcp/call or /mcp/trial/call).
Standard library only and fully offline against a local mock API server.
"""
import difflib
import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, 'skills', 'stringers')
SCRIPT = os.path.join(SKILL, 'scripts', 'research.py')
UNREACHABLE = 'http://127.0.0.1:9'

PREFIX = {'zh': '/playbooks/', 'en': '/en/playbooks/'}
PLAYBOOKS = [
    ('subscription-app-pricing-tiers',
     ('变现与付费墙', '订阅 App 怎么定价：周卡、月卡、年卡和买断怎么搭',
      '照着 166 款真机付费墙的价格结构，定出自己的周卡、年卡与买断组合。', '订阅定价 周卡 年卡 买断 价格档位'),
     ('Monetization & Paywalls', 'How to Price a Subscription App: Mixing Weekly, Monthly, Annual, and Lifetime Plans',
      'Set your own plan mix from the price structures of 166 real-device paywalls.',
      'subscription pricing, weekly plan, annual plan, lifetime, price tiers')),
    ('hard-vs-soft-paywall-placement',
     ('变现与付费墙', '付费墙放第几步、硬墙还是软墙怎么选',
      '基于 166 款真机实采付费墙流程，10 分钟定下自己的付费墙方案。', '付费墙 硬墙 软墙 付费墙位置 第几步 转化'),
     ('Monetization & Paywalls', 'Hard vs. Soft Paywalls—and Which Step to Put Yours On',
      'Does a hard paywall really make 8× more money? Decide placement from 166 real-device flows.',
      'paywall, hard paywall, soft paywall, paywall placement, freemium')),
    ('quiz-onboarding-length-guide',
     ('产品设计', '长问卷引导页怎么设计：几屏转化高、几屏开始招骂',
      '拆解赚钱 App 的长问卷引导，找到转化与差评的分界线。', '长问卷 引导页 屏数 转化 招骂'),
     ('Product Design', 'Designing Long Quiz Onboarding: How Many Screens Convert—and When Users Turn on You',
      'How long a questionnaire can run before the hard paywall behind it starts to cost you reviews.',
      'onboarding funnel, questionnaire length, screens, conversion')),
    ('niche-calorie-diet-fitness-apps',
     ('热门赛道切入指南', '饮食热量、减脂和健康打卡 App，新人怎么切出差异化',
      '老产品拿走大半收入之后，新人还能切的三个细分切口。', '饮食热量 减脂 健康打卡 拍照算热量'),
     ('Vertical Niches', 'How Newcomers Can Differentiate in Calorie, Weight-Loss, and Health-Tracking Apps',
      'Three wedges still open after incumbents took most of the downloads.',
      'calorie tracker, diet, weight loss, AI food scanner')),
    ('evergreen-meta-video-ads-guide',
     ('获客与增长', '怎么拍出能连投半年以上的 Meta 信息流买量视频',
      '拆解连投 180 天以上的常青素材，照着拍第一条。', '常青素材 买量视频 信息流 投放'),
     ('Growth & Acquisition', 'How to Make Evergreen Meta Video Ads That Run for 6+ Months',
      'Tear down creatives that stayed live for 180+ days and shoot your first one.',
      'Meta ads, evergreen creatives, video ads, UA')),
]
SLUG = 'hard-vs-soft-paywall-placement'
PLAYBOOK_ZH = '''---
title: "付费墙放第几步、硬墙还是软墙怎么选"
slug: hard-vs-soft-paywall-placement
lang: zh-CN
category: "变现与付费墙"
published_at: 2026-12-17
url: https://stringers.io/playbooks/hard-vs-soft-paywall-placement/
alternate: https://stringers.io/en/playbooks/hard-vs-soft-paywall-placement/
cover: https://stringers.io/playbooks/covers/hard-vs-soft-paywall-placement.jpg
summary: "基于 166 款真机实采付费墙流程，10 分钟定下自己的付费墙方案。"
keywords: "付费墙 硬墙 软墙 / paywall, hard paywall, soft paywall"
publisher: Stringers
---
# 付费墙放第几步、硬墙还是软墙怎么选

- 规范链接：https://stringers.io/playbooks/hard-vs-soft-paywall-placement/
- 所属板块：变现与付费墙（Stringers 指南）

## 核心要点

> 基于 166 款真机实采付费墙流程，10 分钟定下自己的付费墙方案。

- 硬墙的收费差评占比中位数高达 **44.8%**，是先用后付的三倍多。

**本文结构**：
1. 先把三种墙分清
2. 硬墙还是软墙

## 正文

导语正文。

## 01 · 先把三种墙分清，再把「钱」和「骂声」拆开看

三种墙正文。

#### 图 01 · 硬墙与软墙的每安装收入

图表说明。

## 02 · 硬墙还是软墙？先答 5 题定位

每安装收入几乎持平（$1.34 对 $1.30）。

### 5 题快速选型

子章节正文。

## 03 · 上线前查什么

土耳其店面的关闭按钮同样不能藏。
'''
PLAYBOOK_EN = PLAYBOOK_ZH.replace('## 02 · 硬墙还是软墙？先答 5 题定位', '## 02 · Hard or Soft Paywall? Answer 5 Questions')


def build_playbook_items(lang, include_alt=True):
    items = []
    for slug, zh, en in PLAYBOOKS:
        cat, title, summary, keywords = zh if lang == 'zh' else en
        alt_cat, alt_title, alt_summary, alt_keywords = en if lang == 'zh' else zh
        desc = ('%s 关键词：%s；%s' if lang == 'zh' else '%s Keywords: %s; %s') % (summary, keywords, alt_keywords)
        alt_desc = ('%s Keywords: %s; %s' if lang == 'zh' else '%s 关键词：%s；%s') % (alt_summary, alt_keywords, keywords)
        items.append({
            'slug': slug,
            'published_date': '2026-12-17',
            'category': cat,
            'alt_category': alt_cat if include_alt else '',
            'title': title,
            'alt_title': alt_title if include_alt else '',
            'description': desc,
            'alt_description': alt_desc if include_alt else '',
            'url': 'https://stringers.io%s%s/' % (PREFIX[lang], slug),
        })
    return items


class ResearchCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = self._tmp.name
        self.requests = requests = []
        self.include_alt = True
        self.contents = {('zh', SLUG): PLAYBOOK_ZH, ('en', SLUG): PLAYBOOK_EN}
        case = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append(('GET', self.path, self.headers.get('User-Agent', ''), self.headers.get('Authorization'), None))
                self.send_response(404)
                self.end_headers()

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                requests.append(('POST', self.path, self.headers.get('User-Agent', ''), self.headers.get('Authorization'), body))
                tool = body.get('tool')
                args = body.get('args') or {}
                lang = args.get('lang') or 'zh'
                if tool == 'search_playbooks':
                    items = build_playbook_items(lang, include_alt=case.include_alt)
                    out = {'total': len(items), 'matched': len(items), 'items': items}
                elif tool == 'read_playbook':
                    slug = args.get('slug') or ''
                    md = case.contents.get((lang, slug))
                    if md is not None:
                        out = {'slug': slug, 'lang': lang, 'url': 'https://stringers.io%s%s/' % (PREFIX[lang], slug), 'content': md}
                    else:
                        known = [p[0] for p in PLAYBOOKS]
                        close = difflib.get_close_matches(slug, known, n=3, cutoff=0.5)
                        for p in PLAYBOOKS:
                            if len(close) >= 3:
                                break
                            words = [w for w in slug.split('-') if len(w) >= 4]
                            if any(w in p[0] for w in words) and p[0] not in close:
                                close.append(p[0])
                        out = {'error': 'playbook not found: %s' % slug, 'total': len(PLAYBOOKS), 'suggestions': close}
                else:
                    out = {'error': 'unknown tool'}
                raw = json.dumps(out, ensure_ascii=False).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%d' % self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self._tmp.cleanup()

    def run_script(self, *argv, **env):
        clean = {k: v for k, v in os.environ.items()
                 if k not in ('STRINGERS_PLAYBOOKS_BASE', 'STRINGERS_RESEARCH_BASE', 'STRINGERS_BASE_URL', 'STRINGERS_API_KEY', 'STRINGER_KEY')}
        clean.update(HOME=self.home, STRINGERS_RESEARCH_BASE=self.base, PYTHONUTF8='1')
        clean.update(env)
        return subprocess.run([sys.executable, SCRIPT] + list(argv), capture_output=True, text=True,
                              encoding='utf-8', env=clean)

    def ranked(self, *argv):
        out = self.run_script('grep', *argv)
        self.assertEqual(out.returncode, 0, out.stderr)
        return re.findall(r'^\d+\. (\S+)', out.stdout, re.M)


class TestResearchScript(ResearchCase):
    def test_compiles_is_executable_and_prints_help(self):
        with open(SCRIPT, encoding='utf-8') as f:
            source = f.read()
        compile(source, SCRIPT, 'exec')
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        self.assertTrue(source.startswith('#!/usr/bin/env python3\n'))
        out = self.run_script('--help')
        self.assertEqual(out.returncode, 0, out.stderr)
        for word in ('grep', 'list', 'read', '54 Stringers Playbooks'):
            self.assertIn(word, out.stdout)

    def test_imports_only_the_standard_library(self):
        with open(SCRIPT, encoding='utf-8') as f:
            modules = set(re.findall(r'^(?:import|from) ([a-z_]+)', f.read(), re.M))
        self.assertLessEqual(modules, {'argparse', 'difflib', 'json', 'math', 'os', 're', 'shutil', 'ssl',
                                       'subprocess', 'sys', 'urllib'})

    def test_uses_unified_api_with_non_default_user_agent(self):
        with open(SCRIPT, encoding='utf-8') as f:
            source = f.read()
        self.assertIn('/mcp/call', source)
        self.assertIn('/mcp/trial/call', source)
        self.assertRegex(source, r"USER_AGENT = 'stringers-skill/\d+\.\d+ ")
        self.assertNotIn('/research/index.tsv', source)
        self.assertNotIn('index.tsv', source)


class TestGrep(ResearchCase):
    def test_chinese_english_and_regex_queries_rank_the_right_playbook_first(self):
        for query, slug in (('周卡 年卡 买断', 'subscription-app-pricing-tiers'),
                            ('周卡|年卡|pricing', 'subscription-app-pricing-tiers'),
                            ('weekly annual lifetime', 'subscription-app-pricing-tiers'),
                            ('硬墙 软墙 第几步', SLUG),
                            ('HARD PAYWALL freemium', SLUG),
                            ('饮食热量', 'niche-calorie-diet-fitness-apps'),
                            ('(calorie|diet) tracker', 'niche-calorie-diet-fitness-apps')):
            for lang in ('zh', 'en'):
                with self.subTest(query=query, lang=lang):
                    self.assertEqual(self.ranked(query, '--lang', lang)[0], slug)

    def test_title_and_slug_hits_outrank_description_hits(self):
        self.assertEqual(self.ranked('quiz')[0], 'quiz-onboarding-length-guide')
        self.assertEqual(self.ranked('hard paywall')[:2], [SLUG, 'quiz-onboarding-length-guide'])

    def test_output_carries_both_titles_the_description_and_both_links(self):
        out = self.run_script('grep', '硬墙').stdout
        self.assertIn('1. %s  [变现与付费墙 / Monetization & Paywalls]' % SLUG, out)
        self.assertIn('付费墙放第几步、硬墙还是软墙怎么选 | Hard vs. Soft Paywalls—and Which Step to Put Yours On', out)
        self.assertIn('关键词：付费墙 硬墙 软墙 付费墙位置 第几步 转化；paywall, hard paywall', out)
        self.assertIn('zh: %s/playbooks/%s/\n' % (self.base, SLUG), out)
        self.assertIn('en: %s/en/playbooks/%s/\n' % (self.base, SLUG), out)
        self.assertNotIn('/research/', out)

    def test_lang_en_prints_the_english_index_first(self):
        out = self.run_script('grep', 'paywall placement', '--lang', 'en').stdout
        self.assertIn('1. %s  [Monetization & Paywalls / 变现与付费墙]' % SLUG, out)
        self.assertIn('Hard vs. Soft Paywalls—and Which Step to Put Yours On | 付费墙放第几步', out)
        self.assertIn('Keywords: paywall, hard paywall', out)

    def test_plain_words_match_from_their_start_and_plurals_match_singular(self):
        self.assertEqual(self.ranked('ads'), ['evergreen-meta-video-ads-guide'])
        self.assertEqual(self.ranked('paywalls')[0], SLUG)

    def test_cat_and_limit(self):
        self.assertEqual(self.ranked('app', '--cat', 'vertical'), ['niche-calorie-diet-fitness-apps'])
        self.assertEqual(self.ranked('app', '--cat', 'verticals'), ['niche-calorie-diet-fitness-apps'])
        self.assertEqual(self.ranked('App', '--cat', '热门赛道'), ['niche-calorie-diet-fitness-apps'])
        self.assertEqual(len(self.ranked('app', '--limit', '2')), 2)
        out = self.run_script('grep', 'app', '--cat', 'nope')
        self.assertEqual(out.returncode, 2)
        self.assertIn('热门赛道切入指南 / Vertical Niches', out.stderr)

    def test_unbroken_chinese_phrase_falls_back_to_known_pieces(self):
        out = self.run_script('grep', '周卡年卡哪个好')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('matched its pieces: 周卡 年卡', out.stdout)
        self.assertIn('1. subscription-app-pricing-tiers', out.stdout)

    def test_no_match_exits_1_with_a_hint(self):
        out = self.run_script('grep', 'zzzqqq')
        self.assertEqual(out.returncode, 1)
        self.assertIn('No playbook matches', out.stdout)

    def test_invalid_regex_is_searched_literally(self):
        self.assertEqual(self.run_script('grep', '8×(').returncode, 1)
        self.assertEqual(self.ranked('8× More')[0], SLUG)

    def test_one_language_index_is_enough(self):
        self.include_alt = False
        out = self.run_script('grep', '硬墙 paywall')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stderr, '')
        self.assertIn('1. %s  [变现与付费墙]' % SLUG, out.stdout)
        self.assertIn('\n   付费墙放第几步、硬墙还是软墙怎么选\n', out.stdout)


class TestList(ResearchCase):
    def test_overview_counts_categories_in_both_languages(self):
        out = self.run_script('list')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('5 Stringers playbooks, 4 categories', out.stdout)
        self.assertRegex(out.stdout, r'2\s+变现与付费墙 / Monetization & Paywalls')
        self.assertRegex(out.stdout, r'1\s+热门赛道切入指南 / Vertical Niches')
        self.assertRegex(self.run_script('list', '--lang', 'en').stdout, r'2\s+Monetization & Paywalls / 变现与付费墙')

    def test_cat_lists_titles_and_slugs(self):
        out = self.run_script('list', '--cat', 'monetization')
        self.assertIn('2 playbooks in "monetization"', out.stdout)
        self.assertIn('%s\n   付费墙放第几步、硬墙还是软墙怎么选 | Hard vs. Soft Paywalls' % SLUG, out.stdout)


class TestRead(ResearchCase):
    def test_default_is_key_takeaways_plus_outline_plus_page_link(self):
        out = self.run_script('read', SLUG)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(out.stdout.startswith('Stringers Playbook | 变现与付费墙 | 2026-12-17 | %s\n' % SLUG))
        self.assertIn('## 核心要点', out.stdout)
        self.assertIn('44.8%', out.stdout)
        self.assertNotIn('导语正文', out.stdout)
        self.assertNotIn('三种墙正文', out.stdout)
        self.assertIn('02 · 硬墙还是软墙？先答 5 题定位\n  5 题快速选型', out.stdout)
        self.assertNotIn('图 01', out.stdout)
        self.assertNotIn('title:', out.stdout)
        self.assertIn('link this in your answer): %s/playbooks/%s/\n' % (self.base, SLUG), out.stdout)
        self.assertIn('English: %s/en/playbooks/%s/\n' % (self.base, SLUG), out.stdout)

    def test_section_prefers_chapter_headings_and_includes_subsections(self):
        out = self.run_script('read', SLUG, '--section', '硬墙')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('## 02 · 硬墙还是软墙？先答 5 题定位', out.stdout)
        self.assertIn('$1.34 对 $1.30', out.stdout)
        self.assertIn('子章节正文', out.stdout)
        self.assertNotIn('图表说明', out.stdout)
        self.assertNotIn('## 03', out.stdout)

    def test_section_falls_back_to_body_text_then_to_the_outline(self):
        out = self.run_script('read', SLUG, '--section', '土耳其')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('showing the section that mentions it most', out.stdout)
        self.assertIn('## 03 · 上线前查什么', out.stdout)
        out = self.run_script('read', SLUG, '--section', 'zzzqqq')
        self.assertEqual(out.returncode, 1)
        self.assertIn('No section mentions "zzzqqq"', out.stdout)
        self.assertIn('01 · 先把三种墙分清', out.stdout)

    def test_lang_en_reads_the_english_playbook_and_links_the_en_page(self):
        out = self.run_script('read', SLUG, '--lang', 'en', '--section', 'hard or soft')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('## 02 · Hard or Soft Paywall?', out.stdout)
        self.assertIn('link this in your answer): %s/en/playbooks/%s/\n' % (self.base, SLUG), out.stdout)
        self.assertIn('中文版: %s/playbooks/%s/\n' % (self.base, SLUG), out.stdout)

    def test_full_outline_and_pasted_urls(self):
        full = self.run_script('read', SLUG, '--full').stdout
        for needle in ('导语正文', '图表说明', '土耳其'):
            self.assertIn(needle, full)
        for pasted in ('https://stringers.io/playbooks/%s/' % SLUG,
                       'https://stringers.io/en/playbooks/%s/index.md' % SLUG):
            outline = self.run_script('read', pasted, '--outline')
            self.assertEqual(outline.returncode, 0, outline.stderr)
            self.assertIn('01 · 先把三种墙分清', outline.stdout)
            self.assertNotIn('44.8%', outline.stdout)

    def test_unknown_slug_suggests_the_closest_one(self):
        out = self.run_script('read', 'hard-vs-soft-paywal')
        self.assertEqual(out.returncode, 2)
        self.assertIn('Did you mean: %s' % SLUG, out.stderr)
        self.assertEqual(out.stdout, '')

    def test_retired_research_slug_points_to_the_playbook_that_replaced_it(self):
        out = self.run_script('read', 'https://stringers.io/research/app-subscription-pricing/')
        self.assertEqual(out.returncode, 2)
        self.assertIn('research-report slugs were retired', out.stderr)
        self.assertIn('Did you mean: subscription-app-pricing-tiers', out.stderr)


class TestApiTransport(ResearchCase):
    def test_uses_trial_without_key_and_bearer_with_key_and_zero_static_gets(self):
        self.assertEqual(self.ranked('硬墙 软墙')[0], SLUG)
        self.assertEqual(len(self.requests), 1)
        method, path, agent, auth, body = self.requests[0]
        self.assertEqual((method, path, auth), ('POST', '/mcp/trial/call', None))
        self.assertRegex(agent, r'^stringers-skill/\d+\.\d+')
        self.assertEqual(body['tool'], 'search_playbooks')

        out = self.run_script('read', SLUG, STRINGERS_API_KEY='wt_test_1234567890')
        self.assertEqual(out.returncode, 0, out.stderr)
        method2, path2, _agent2, auth2, body2 = self.requests[-1]
        self.assertEqual((method2, path2, auth2), ('POST', '/mcp/call', 'Bearer wt_test_1234567890'))
        self.assertEqual(body2['tool'], 'read_playbook')
        self.assertEqual([r for r in self.requests if r[0] == 'GET'], [])

    def test_unreachable_api_is_a_clear_error(self):
        out = self.run_script('grep', '周卡', STRINGERS_RESEARCH_BASE=UNREACHABLE)
        self.assertEqual(out.returncode, 2)
        self.assertIn('cannot reach', out.stderr)
        self.assertNotIn('Traceback', out.stderr)

    def test_the_new_base_variable_wins_over_the_legacy_one(self):
        out = self.run_script('list', STRINGERS_PLAYBOOKS_BASE=self.base, STRINGERS_RESEARCH_BASE=UNREACHABLE)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('5 Stringers playbooks', out.stdout)


class TestResearchTrackDoc(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(SKILL, 'references', 'research.md'), encoding='utf-8') as f:
            self.text = f.read()

    def test_documents_the_two_step_flow_with_the_bundled_script(self):
        for needle in ('python3 <skill-dir>/scripts/research.py grep ',
                       'python3 <skill-dir>/scripts/research.py read ',
                       '--section', '--lang en',
                       'https://stringers.io/playbooks/<slug>/',
                       'https://stringers.io/en/playbooks/<slug>/',
                       'search_playbooks',
                       '54 bilingual'):
            self.assertIn(needle, self.text, needle)
        self.assertNotIn('stringers.io/research/', self.text.replace('`https://stringers.io/research/` now redirects', ''))
        self.assertNotIn('84', self.text)

    def test_draws_the_line_against_the_live_market_track(self):
        self.assertIn('[market.md](market.md)', self.text)
        self.assertIn('This track first', self.text)
        self.assertIn('One specific app or competitor right now', self.text)

    def test_category_counts_add_up_to_54(self):
        counts = [int(n) for n in re.findall(r'^\| [^|]+ \| (\d+) \|', self.text, re.M)]
        self.assertEqual(len(counts), 6)
        self.assertEqual(sum(counts), 54)

    def test_example_slugs_are_real_playbooks(self):
        for slug in re.findall(r'research\.py read ([a-z0-9-]+)', self.text):
            self.assertIn(slug, ('hard-vs-soft-paywall-placement', 'app-store-screenshots-conversion',
                                 'find-app-opportunities-from-reviews', 'subscription-app-pricing-tiers'), slug)


if __name__ == '__main__':
    unittest.main()
