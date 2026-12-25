"""Regression tests for the on-demand tool commands (skills/stringers/tools/). Standard library only.

A tool command (`/preflight`, `/paywall`, ...) is one markdown file that is read only when the user calls it.
These tests keep the suite cheap and honest: the always-on skill description does not grow, SKILL.md routes
every tool with a few lines, each tool file stays small and points at the track it reuses instead of copying
it, no link is dead, and the bundled scanner really runs offline and read-only the way `/preflight` calls it.
"""
import hashlib
import importlib.machinery
import importlib.util
import json
import os
import re
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, 'skills', 'stringers')
TOOLS = os.path.join(SKILL, 'tools')
SCANNER = os.path.join(SKILL, 'scripts', 'stringer-preflight')

MIN_LINES, MAX_LINES = 60, 110       # one tool file: enough for a contract, too short to restate a track
MAX_TOOL_BYTES = 8000
MAX_ROUTING_LINES = 15               # the whole Tool Commands block in SKILL.md: one line per stage, not per tool
MAX_ROUTING_BYTES_PER_TOOL = 90      # one entry: `[/name](tools/name.md) a few words`
MAX_SKILL_BYTES = 5500               # read in full on every trigger; 33 tools at ~70 bytes still fit
LINK_RE = re.compile(r'\]\(([^)#\s]+)(?:#[^)]*)?\)')


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def tool_names():
    return sorted(n[:-3] for n in os.listdir(TOOLS) if n.endswith('.md') and n != 'README.md')


def routing_block():
    m = re.search(r'^## Tool Commands[^\n]*\n(.*?)(?=^## )', read(os.path.join(SKILL, 'SKILL.md')), re.M | re.S)
    return m.group(0) if m else ''


def route(name):
    return '[/%s](tools/%s.md)' % (name, name)


def relative_links(path):
    return [t for t in LINK_RE.findall(read(path)) if not re.match(r'[a-z]+:', t)]


class TestToolRouting(unittest.TestCase):
    def setUp(self):
        self.skill = read(os.path.join(SKILL, 'SKILL.md'))
        self.block = routing_block()

    def test_skill_has_a_tool_commands_section_before_the_restraint_rules(self):
        self.assertTrue(self.block, 'SKILL.md has no "## Tool Commands" section')
        order = ['## Tool Commands', '## Data Warehouse & Live API', '## Non-negotiable restraint']
        self.assertEqual(re.findall(r'^## .*$', self.skill, re.M), order)      # two layers and the restraint, nothing else

    def test_skill_stays_small(self):
        self.assertLessEqual(len(self.skill.encode('utf-8')), MAX_SKILL_BYTES)

    def test_first_tools_exist(self):
        for name in ('preflight', 'paywall', 'onboarding', 'pricing', 'validate',
                     'ui-inspire', 'brand-style', 'screenshots', 'de-slop', 'icon', 'motion', 'appeal', 'privacy'):
            self.assertIn(name, tool_names())
        for folded in ('review-notes', 'security-audit'):
            self.assertNotIn(folded, tool_names())

    def test_every_tool_file_is_routed_and_every_route_resolves(self):
        routed = set(re.findall(r'\]\(tools/([a-z0-9-]+)\.md\)', self.block)) - {'README'}
        self.assertEqual(set(tool_names()), routed)
        for name in tool_names():
            self.assertIn(route(name), self.block, 'the entry for %s does not name its slash command' % name)
            row = next(line for line in self.block.splitlines() if route(name) in line)
            self.assertRegex(row, r'^- \*\*[^*]+:\*\* ', 'list %s under a stage' % name)

    def test_routing_covers_slash_commands_and_website_short_instructions(self):
        for trigger in ('用 Stringers 的 /preflight', 'Use Stringers /paywall', '`/stringers paywall`', 'in their own words'):
            self.assertIn(trigger, self.block)
        self.assertIn('(tools/README.md)', self.block)
        self.assertRegex(self.block, r'read that one file')      # load one tool on demand, not the whole folder

    def test_routing_block_stays_a_few_lines(self):
        lines = [line for line in self.block.splitlines() if line.strip()]
        self.assertLessEqual(len(lines), MAX_ROUTING_LINES)
        entries = [e for line in lines if line.startswith('- **') for e in line.split(':** ', 1)[1].split(' · ')]
        self.assertEqual(len(entries), len(tool_names()))
        for entry in entries:
            self.assertLessEqual(len(entry.encode('utf-8')), MAX_ROUTING_BYTES_PER_TOOL, entry)

    def test_readme_index_lists_every_tool(self):
        index = read(os.path.join(TOOLS, 'README.md'))
        self.assertEqual(set(tool_names()), set(re.findall(r'\]\(([a-z0-9-]+)\.md\)', index)))
        for name in tool_names():
            self.assertIn('`/%s`' % name, index)
        self.assertLessEqual(len(index.splitlines()), 40)


class TestNoAlwaysOnBloat(unittest.TestCase):
    def test_there_is_still_exactly_one_skill(self):
        # Every SKILL.md puts its description into the system prompt of every session. Tools must not add one.
        found = [os.path.relpath(os.path.join(d, n), ROOT) for d, _, names in os.walk(os.path.join(ROOT, 'skills'))
                 for n in names if n.lower() == 'skill.md']
        self.assertEqual(found, [os.path.join('skills', 'stringers', 'SKILL.md')])

    def test_tool_files_have_no_frontmatter(self):
        for name in tool_names() + ['README']:
            self.assertFalse(read(os.path.join(TOOLS, name + '.md')).startswith('---'), name)

    def test_description_does_not_carry_the_tool_commands(self):
        desc = re.search(r'^description: "(.*)"$', read(os.path.join(SKILL, 'SKILL.md')), re.M).group(1)
        for name in tool_names():
            # a slash command, not a word joined by a slash ("paywalls/onboarding" is the track list, and stays)
            self.assertNotRegex(desc, r'(?<!\w)/%s\b' % name)

    def test_tool_files_are_between_60_and_110_lines_and_small(self):
        for name in tool_names():
            path = os.path.join(TOOLS, name + '.md')
            text = read(path)
            with self.subTest(tool=name):
                self.assertGreaterEqual(len(text.splitlines()), MIN_LINES)
                self.assertLessEqual(len(text.splitlines()), MAX_LINES)
                self.assertLessEqual(os.path.getsize(path), MAX_TOOL_BYTES)
                self.assertTrue(text.startswith('# `/%s`' % name))

    def test_tool_files_do_not_copy_their_reference(self):
        # A tool adds the command's contract; the track's own rules stay in references/. Any long line that
        # appears verbatim in both is a copy that will drift.
        references = os.path.join(SKILL, 'references')
        long_lines = {}
        for n in os.listdir(references):
            for line in read(os.path.join(references, n)).splitlines():
                line = line.strip()
                if len(line) >= 80 and not line.startswith(('curl ', 'python3 ', '|')):
                    long_lines[line] = n
        for name in tool_names():
            for line in read(os.path.join(TOOLS, name + '.md')).splitlines():
                self.assertNotIn(line.strip(), long_lines, '%s.md copies a line from references/' % name)


class TestToolLinks(unittest.TestCase):
    def test_no_dead_relative_links(self):
        files = [os.path.join(TOOLS, n) for n in os.listdir(TOOLS) if n.endswith('.md')]
        for path in files:
            for target in relative_links(path):
                resolved = os.path.normpath(os.path.join(os.path.dirname(path), target))
                self.assertTrue(os.path.exists(resolved), '%s -> %s' % (os.path.relpath(path, ROOT), target))
        for target in re.findall(r'\]\((tools/[^)#\s]+)\)', routing_block()):
            self.assertTrue(os.path.isfile(os.path.join(SKILL, target)), target)

    def test_every_tool_reuses_an_existing_track(self):
        for name in tool_names():
            refs = [t for t in relative_links(os.path.join(TOOLS, name + '.md')) if t.startswith('../references/')]
            self.assertTrue(refs, '%s.md does not point at a references/ track' % name)

    def test_finalized_tools_fetch_stringers_data_through_the_cli(self):
        # The other tools still carry raw URLs while they are being iterated on; move them here as they switch.
        for name in ('screenshots', 'brand-style', 'ui-inspire', 'preflight', 'privacy', 'appeal', 'paywall', 'onboarding'):
            text = read(os.path.join(TOOLS, name + '.md'))
            self.assertNotRegex(text, r'curl[^\n]*stringers\.io', name)
            self.assertNotRegex(text, r'stringers\.io/mcp', name)

    def test_skill_dir_paths_named_in_tools_exist(self):
        for name in tool_names():
            for rel in re.findall(r'<skill-dir>/([\w./-]+)', read(os.path.join(TOOLS, name + '.md'))):
                self.assertTrue(os.path.exists(os.path.join(SKILL, rel)), '%s.md names <skill-dir>/%s' % (name, rel))


class TestPreflightToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'preflight.md'))
        self.reference = read(os.path.join(SKILL, 'references', 'preflight.md'))

    def test_reuses_the_track_and_both_bundled_scanners(self):
        self.assertIn('(../references/preflight.md)', self.text)
        self.assertIn('python3 <skill-dir>/scripts/stringer-preflight .', self.text)
        self.assertIn('python3 <skill-dir>/scripts/stringer-security .', self.text)
        self.assertIn('--metadata', self.text)
        self.assertIn('fastlane/metadata', self.text)
        self.assertRegex(self.text, r'(?i)never download a scanner')
        self.assertIn('never make requests to the live app, its database, or its API', self.text)

    def test_report_contract_and_outside_scan_limit(self):
        self.assertIn('Verdict: BLOCKED', self.text)
        self.assertRegex(self.text, r'Scanned \d+ files in \d+ms')
        positions = [self.text.index(s) for s in ('CRITICAL (', 'HIGH (', 'WARN (')]
        self.assertEqual(positions, sorted(positions))
        for anchor in ('Rule ids', 'guideline numbers', 'Minimal fix', '**Complete.**', '**Strict boundary.**',
                       'Outside the scan (at most 3)', 'preflight-ignore', '5 manual checks', 'all five',
                       'Reply in the language'):
            self.assertIn(anchor, self.text)

    def test_folded_security_red_lines_keep_secrets_out_of_chat(self):
        scan = read(os.path.join(SKILL, 'scripts', 'stringer-security'))
        self.assertIn('**Never open a file that holds secrets**', self.text)
        for part in ('READ THESE', 'CLEARED', 'NOT SEEN'):
            self.assertIn('`%s`' % part, self.text)
            self.assertIn("'%s (" % part, scan)
        for anchor in ('Security red lines', 'Checked, fine', 'Only you can do', 'changing code does not un-leak them',
                       'never edit a Supabase migration that may have run', 'never rewrite git history'):
            self.assertIn(anchor, self.text)

    def test_folded_review_notes_contract_and_unwired_stub_warning(self):
        for heading in ('## What the app does', '## Test account', '## How to reach each feature', '## Permissions',
                        '## Purchases & subscriptions', '## AI & third-party data', '## Anything unusual'):
            self.assertIn(heading, self.reference)
            self.assertNotIn(heading, self.text)
        for placeholder in ('<DEMO_ACCOUNT_EMAIL>', '<DEMO_ACCOUNT_PASSWORD>'):
            self.assertIn(placeholder, self.reference)
            self.assertNotIn(placeholder, self.text)
        for anchor in ('4,000 characters', 'TODO(you)', 'demo credentials always stay literal placeholders',
                       'git status --porcelain', 'passes the static scan, but the feature is not live'):
            self.assertIn(anchor, self.text)

    def test_manual_checks_are_carried_over_from_the_scanner_not_restated(self):
        scanner = read(SCANNER)
        checks = re.search(r'MANUAL_CHECKS = \[(.*?)\]', scanner, re.S).group(1)
        for check in re.findall(r"'((?:[^'\\]|\\.)+)'", checks):
            self.assertNotIn(check[:40], self.text)

    def test_stops_and_waits_before_any_edit(self):
        stop = self.text[self.text.index('## 3. Stop and ask'):self.text.index('## After the user answers')]
        self.assertIn('which findings to fix', stop)
        self.assertIn('Then wait', stop)
        self.assertRegex(stop, r'Do not edit, create, or delete any file')
        after = self.text[self.text.index('## After the user answers'):]
        self.assertIn('Step 2', after)
        self.assertIn('only the approved findings', after)

    def test_never_rewrites_ui_or_payment_architecture(self):
        self.assertRegex(self.text, r'redesign, a new navigation structure, or a payment-provider migration plan is not')


class TestPaywallToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'paywall.md'))

    def test_reuses_flows_track_cli_and_board_builder(self):
        self.assertIn('(../references/flows.md)', self.text)
        self.assertIn('python3 <skill-dir>/scripts/stringers.py', self.text)
        self.assertIn('S flows search', self.text)
        self.assertIn('S flows get <slug>', self.text)
        self.assertIn('S flows img <slug> <NN>', self.text)
        self.assertIn('<skill-dir>/scripts/build-paywall-board.py', self.text)

    def test_two_round_five_option_board_then_one_shot_build(self):
        order = ['## Tools you have', '## Round 1: research, design 5 options, and open the picker board',
                 '## Round 2: implement the chosen option in one shot']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('5 genuinely distinct', self.text)
        self.assertIn('390×844', self.text)
        self.assertIn('/tmp/stringers-paywall/board/index.html', self.text)
        self.assertIn('Leave project files untouched in Round 1', self.text)
        self.assertIn('in one shot', self.text)
        self.assertIn('(preflight.md)', self.text)

    def test_board_stays_focused_without_third_party_screenshots(self):
        self.assertIn('without cluttering the page with third-party reference screenshots', self.text)
        self.assertIn('StoreKit 2 or RevenueCat', self.text)
        self.assertIn('only you can do', self.text)


class TestBuildPaywallBoard(unittest.TestCase):
    SCRIPT = os.path.join(SKILL, 'scripts', 'build-paywall-board.py')

    def _make_png_1x1(self, path):
        # Minimal valid 1x1 PNG
        raw = b'\x00\xff\x00\x00'
        def chunk(tag, data):
            return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
        png = (b'\x89PNG\r\n\x1a\n' +
               chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)) +
               chunk(b'IDAT', zlib.compress(raw)) +
               chunk(b'IEND', b''))
        with open(path, 'wb') as f:
            f.write(png)

    def test_builds_offline_five_option_board_with_inlined_images_and_direct_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._make_png_1x1(os.path.join(tmp, 'hero.png'))
            options = []
            for i in range(1, 6):
                opt_html = f'<!doctype html><html><body><img src="hero.png"><button>Plan {i}</button></body></html>'
                with open(os.path.join(tmp, f'option-{i}.html'), 'w', encoding='utf-8') as f:
                    f.write(opt_html)
                options.append({
                    'n': i,
                    'name': f'方案名称 {i}',
                    'recommended': i == 1,
                    'one_liner': f'一句话说明 {i}',
                    'pricing': ['$39.99/年 含 7 天免费试用', '$9.99/月'],
                    'strategy': ['先免费用 3 次', '随时可关'],
                    'reasons': [['理由一', '具体说明一'], ['理由二', '具体说明二'], ['理由三', '具体说明三']],
                    'html': f'option-{i}.html',
                })
            manifest = os.path.join(tmp, 'board.json')
            with open(manifest, 'w', encoding='utf-8') as f:
                json.dump({'lang': 'zh', 'app': {'name': 'PurrScan', 'subtitle': '猫粮成分扫描'}, 'options': options}, f)
            out_dir = os.path.join(tmp, 'board')
            res = subprocess.run([sys.executable, self.SCRIPT, manifest, '-o', out_dir], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            out_file = os.path.join(out_dir, 'index.html')
            self.assertTrue(os.path.isfile(out_file))
            html = read(out_file)
            self.assertEqual(html.count('<article class="set"'), 5)
            self.assertEqual(html.count('data-copy="'), 5)
            self.assertIn('复制这套方案', html)
            self.assertIn('data:image/png;base64,', html)
            self.assertIn('sandbox="allow-scripts"', html)
            self.assertNotIn('class="bar"', html)
            self.assertNotIn('放大看屏', html)
            self.assertNotIn('真机原图', html)

    def test_english_board_chrome(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = os.path.join(tmp, 'board.json')
            with open(manifest, 'w', encoding='utf-8') as f:
                json.dump({
                    'lang': 'en',
                    'app': {'name': 'PurrScan'},
                    'options': [{
                        'n': 1, 'name': 'Value Anchor', 'recommended': True,
                        'one_liner': 'Lead with the scan score.',
                        'pricing': ['$39.99/yr (7-day trial)', '$9.99/mo'],
                        'strategy': ['3 free scans first', 'Dismissible'],
                        'reasons': [['Lead with value', 'Shows real score first.']],
                        'html_content': '<!doctype html><html><body>OK</body></html>',
                    }],
                }, f)
            res = subprocess.run([sys.executable, self.SCRIPT, manifest], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            html = read(os.path.join(tmp, 'board', 'index.html'))
            self.assertIn('<html lang="en">', html)
            self.assertIn('Pick a paywall', html)
            self.assertIn('Copy this option', html)
            self.assertIn('Why this design works', html)


class TestOnboardingToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'onboarding.md'))

    def test_is_routed_by_slash_command_and_stringers_prefix(self):
        self.assertIn(route('onboarding'), routing_block())

    def test_reuses_flows_cli_playbooks_and_board_builder(self):
        self.assertIn('(../references/flows.md)', self.text)
        self.assertIn('python3 <skill-dir>/scripts/stringers.py', self.text)
        self.assertIn('S flows search', self.text)
        self.assertIn('S flows get <slug>', self.text)
        self.assertIn('S flows img <slug> <NN>', self.text)
        for slug in ('onboarding-first-60-seconds', 'quiz-onboarding-length-guide',
                     'permission-rating-prompt-timing', 'guest-first-vs-login-onboarding'):
            self.assertIn('S playbooks read %s' % slug, self.text)
        self.assertIn('<skill-dir>/scripts/build-onboarding-board.py', self.text)

    def test_two_round_five_flow_board_and_paywall_boundary(self):
        order = ['## Tools you have', '## Round 1: map the current start, design 5 flows, and open the picker board',
                 '## Round 2: implement the chosen flow in one shot']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('belongs to [paywall.md](paywall.md)', self.text)
        self.assertIn('without changing the paywall\'s own plans, prices, copy, or purchase calls', self.text)
        self.assertIn('/tmp/stringers-onboarding/board/index.html', self.text)
        self.assertIn('Leave project files untouched in Round 1', self.text)
        self.assertIn('keep third-party reference screenshots off the board', self.text)
        self.assertIn('(preflight.md)', self.text)


class TestBuildOnboardingBoard(unittest.TestCase):
    SCRIPT = os.path.join(SKILL, 'scripts', 'build-onboarding-board.py')

    def test_builds_offline_five_flow_horizontal_board(self):
        with tempfile.TemporaryDirectory() as tmp:
            options = []
            for i in range(1, 6):
                screens = []
                for s in range(1, 4 if i != 2 else 6):
                    fn = f'opt{i}_{s}.html'
                    with open(os.path.join(tmp, fn), 'w', encoding='utf-8') as f:
                        f.write(f'<!doctype html><html><body>Opt {i} Step {s}</body></html>')
                    screens.append({'label': f'步骤 {s}', 'html': fn})
                options.append({
                    'n': i,
                    'name': f'引导方案 {i}',
                    'recommended': i == 1,
                    'one_liner': f'一句话总结 {i}',
                    'wall_bridge': '看完首果',
                    'specs': {'steps': f'{len(screens)} 屏', 'first_value': '第 1 屏', 'perm_account': '免登录'},
                    'reasons': [['理由 1', '细节 1'], ['理由 2', '细节 2']],
                    'screens': screens,
                })
            manifest = os.path.join(tmp, 'board.json')
            with open(manifest, 'w', encoding='utf-8') as f:
                json.dump({'lang': 'zh', 'app': {'name': '什么值得做', 'subtitle': '独立开发者出海选题'}, 'options': options}, f)
            out_dir = os.path.join(tmp, 'board')
            res = subprocess.run([sys.executable, self.SCRIPT, manifest, '-o', out_dir], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            html = read(os.path.join(out_dir, 'index.html'))
            self.assertEqual(html.count('<article class="set"'), 5)
            self.assertEqual(html.count('data-copy="'), 5)
            self.assertIn('复制这套方案', html)
            self.assertIn('strip tight', html)   # 5-screen option gets tight layout
            self.assertIn('进入付费墙', html)
            self.assertNotIn('class="bar"', html)
            self.assertNotIn('放大看屏', html)
            self.assertNotIn('真机原图', html)

    def test_english_onboarding_board(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = os.path.join(tmp, 'board.json')
            with open(manifest, 'w', encoding='utf-8') as f:
                json.dump({
                    'lang': 'en',
                    'app': {'name': 'Stringers'},
                    'options': [{
                        'n': 1, 'name': 'Value First', 'recommended': True,
                        'one_liner': 'Show a live spike on Screen 1.',
                        'specs': {'steps': '3 screens', 'first_value': 'Screen 1', 'perm_account': 'Guest first'},
                        'reasons': [['Lead with signal', 'Real numbers hook indie builders.']],
                        'screens': [
                            {'label': 'Hook', 'html_content': '<!doctype html><html><body>1</body></html>'},
                            {'label': 'Ask', 'html_content': '<!doctype html><html><body>2</body></html>'},
                        ],
                    }],
                }, f)
            res = subprocess.run([sys.executable, self.SCRIPT, manifest], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            html = read(os.path.join(tmp, 'board', 'index.html'))
            self.assertIn('<html lang="en">', html)
            self.assertIn('Pick an onboarding flow', html)
            self.assertIn('Copy this flow', html)
            self.assertIn('Paywall', html)


class TestPricingToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'pricing.md'))

    def test_reuses_the_paywall_library_and_the_playbook_reader(self):
        for link in ('(../references/flows.md)', '(../references/research.md)'):
            self.assertIn(link, self.text)
        for call in ('curl -s https://stringers.io/flows/index.tsv', 'curl -s https://stringers.io/flows/cards/<slug>.md',
                     'python3 <skill-dir>/scripts/research.py read subscription-app-pricing-tiers',
                     'python3 <skill-dir>/scripts/research.py read hard-vs-soft-paywall-placement',
                     'python3 <skill-dir>/scripts/research.py read subscription-app-real-net-margin'):
            self.assertIn(call, self.text)
        self.assertIn('Skip the live API', self.text)      # the zero-login sources are enough; trial quota stays the user's

    def test_steps_come_in_contract_order(self):
        order = ['## 1. What they sell today', '## 2. Pull the evidence', '## 3. Report', '## 4. Stop and ask',
                 '## After the user answers']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('No project:', self.text)             # an idea with no code is a first-class case

    def test_peers_need_real_pricing_and_anchors_are_looked_at(self):
        self.assertIn('non-empty `pricing`', self.text)
        self.assertIn('Aim for 5–8', self.text)
        self.assertIn('`backlash_pct >= 45`', self.text)
        self.assertIn('visible only on the screen', self.text)

    def test_never_invents_conversion_ltv_or_a_forecast(self):
        honest = self.text[self.text.index('Keeping the numbers honest'):self.text.index('## 3. Report')]
        self.assertRegex(honest, r'no conversion rate, retention curve or LTV per plan')
        self.assertIn('Do not produce one', honest)
        self.assertIn('revenue projection', honest)
        self.assertIn('exactly as printed', honest)
        self.assertIn('not a refund rate', honest)
        self.assertRegex(honest, r'not as a forecast for this app')
        self.assertIn('shown with its arithmetic', honest)

    def test_report_gives_a_verdict_per_plan_and_says_what_it_cannot_tell(self):
        for part in ('**Verdict**', '**What comparable apps charge**', '**Recommended ladder**',
                     '**Weekly, annual, lifetime: one verdict each**', '**Hard wall or freemium**',
                     '**What a download is worth**', '**What this does not tell you**', '**Today vs. recommended**',
                     '`file:line`', 'Reply in the language'):
            self.assertIn(part, self.text)

    def test_stops_before_any_change_and_keeps_round_two_to_pricing(self):
        stop = self.text[self.text.index('## 4. Stop and ask'):self.text.index('## After the user answers')]
        self.assertIn('Then wait', stop)
        self.assertRegex(stop, r'no file is edited, created or deleted in this turn')
        after = self.text[self.text.index('## After the user answers'):]
        for anchor in ('**They want something different**', 'it is their product', '**A partial yes**',
                       '**With a project**', '**Without a project**', 'write no file unless asked',
                       'never typed into the UI', 'App Store Connect product table'):
            self.assertIn(anchor, after)
        # /pricing does not redesign the paywall or change the wall: that job belongs to /paywall
        self.assertRegex(after, r'Leave layout, copy, onboarding and the wall type alone')
        self.assertIn('(paywall.md)', after)


class TestAppealToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'appeal.md'))

    def test_reuses_the_preflight_track_and_the_bundled_guideline_reader(self):
        self.assertIn('(../references/preflight.md)', self.text)
        self.assertIn('python3 <skill-dir>/scripts/apple-guideline.py', self.text)
        self.assertIn('Never quote a clause from memory', self.text)

    def test_steps_come_in_contract_order(self):
        order = ['## 1. Look before judging', '## 2. Judge each item', '## 3. Round 1 reply', '## 4. Round 2']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))

    def test_three_verdicts_each_with_a_condition(self):
        for verdict in ('| **Change and resubmit** |', '| **Just reply** |', '| **Worth appealing** |'):
            self.assertIn(verdict, self.text)
        for name in ('改了重交', '回信解释就行', '值得申诉'):
            self.assertIn(name, self.text)

    def test_follows_apples_order_and_bans_odds_and_tricks(self):
        for anchor in ('reply first, appeal only if the reply does not settle it', 'one appeal per rejected submission',
                       'Never give odds', 'Never suggest hiding a feature'):
            self.assertIn(anchor, self.text)

    def test_spam_verdicts_look_at_the_real_shelf(self):
        self.assertIn('https://itunes.apple.com/search?', self.text)
        self.assertIn('not a test of those apps', self.text)

    def test_first_reply_is_short_and_edits_nothing(self):
        report = self.text[self.text.index('## 3.'):self.text.index('## 4.')]
        for anchor in ('Hard limit: 300 words (450 Chinese characters)', '`file:line`', 'No file changes in this round'):
            self.assertIn(anchor, report)

    def test_the_letter_claims_only_what_the_code_backs(self):
        letter = self.text[self.text.index('## 4.'):]
        for anchor in ('max 150 words', 'max 250 words', 'max 120 words (200 Chinese characters)',
                       'Do not repeat Round 1 analysis', 'one thing the Board can do in a minute', '`[build number]`',
                       'sentence by sentence', 'Never write "tested", "fixed" or "deployed"', 'do before you send'):
            self.assertIn(anchor, letter)


class TestAppleGuidelineReader(unittest.TestCase):
    PAGE = ('<nav>menu</nav><ul><li id="4.2"><strong>4.2 Minimum Functionality</strong><p>Beyond a repackaged website.</p>'
            '<ul><li id="4.2.1">4.2.1 ARKit</li><li id="4.2.10">4.2.10 Last child</li></ul></li>'
            '<li id="4.3"><strong>4.3 Spam</strong><ul><li>(a) One&nbsp;app.</li><li>(b) Saturated &amp; copied.</li></ul></li>'
            '<li id="4.30">4.30 Another clause</li></ul><h2>After You Submit</h2><p>Last Updated: June 8, 2026</p>')

    def setUp(self):
        path = os.path.join(SKILL, 'scripts', 'apple-guideline.py')
        spec = importlib.util.spec_from_file_location('apple_guideline', path)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)

    def run_main(self, *args):
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.mod.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_a_clause_keeps_its_children_and_stops_at_the_next_clause(self):
        self.assertEqual(self.mod.clause(self.PAGE, '4.2')[-1], '4.2.10 Last child')
        self.assertEqual(self.mod.clause(self.PAGE, '4.3'), ['4.3 Spam', '(a) One app.', '(b) Saturated & copied.'])
        self.assertEqual(self.mod.clause(self.PAGE, '4.30'), ['4.30 Another clause'])

    def test_letters_print_the_parent_clause_with_date_and_link(self):
        self.mod.fetch = lambda url: self.PAGE
        code, out, _ = self.run_main('4.3(b)')
        self.assertEqual(code, 0)
        self.assertIn('last updated by Apple: June 8, 2026', out)
        self.assertIn('/app-store/review/guidelines/#4.3\n4.3 Spam', out)

    def test_unknown_clause_and_unreachable_page_are_said_not_guessed(self):
        self.mod.fetch = lambda url: self.PAGE
        code, out, _ = self.run_main('9.9')
        self.assertEqual((code, 'not in the current guidelines' in out), (2, True))
        self.assertEqual(self.run_main('--page', 'nope')[0], 2)

        def offline(url):
            raise OSError('no network')
        self.mod.fetch = offline
        code, out, err = self.run_main('4.3')
        self.assertEqual((code, out), (1, ''))
        self.assertIn('no network', err)


class TestValidateToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'validate.md'))

    def test_reuses_the_market_track_and_the_playbook_reader(self):
        self.assertIn('(../references/market.md)', self.text)
        self.assertIn('python3 <skill-dir>/scripts/research.py grep', self.text)
        self.assertIn('https://stringers.io/mcp/trial/call', self.text)       # works with no key at all
        self.assertIn('https://itunes.apple.com/us/rss/customerreviews/', self.text)   # the trial has no reviews; Apple's feed does

    def test_fits_the_zero_login_trial_and_uses_only_trial_tools(self):
        self.assertIn('at most 6 per answer, retries included', self.text)
        self.assertIn('First, on its own, before any call: is there a key', self.text)   # a key owner's trial stays untouched
        market = read(os.path.join(SKILL, 'references', 'market.md'))
        trial = re.search(r'18 live read-only tools work immediately with zero login\*\*: (.*)', market).group(1)
        called = re.findall(r'"tool":"([a-z_]+)"', self.text)
        self.assertEqual(called, ['search_apps', 'check_aso_keywords', 'get_app'])
        for name in called:
            self.assertIn('`%s`' % name, trial)

    def test_answers_in_one_turn_with_the_verdict_first(self):
        intro = self.text[:self.text.index('## 1.')]
        self.assertIn('no questions first, no files written', intro)
        order = ['## 1. Look it up', '## 2. Read the numbers', '## 3. Decide', '## 4. Reply', '## When the data runs out']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))
        parts = ['**Verdict**', '**Who is already doing it**', '**Can a newcomer get in?**', '**What users complain about**',
                 '**If it were me**', '**Test it this week**']
        positions = [self.text.index(p) for p in parts]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('table of 5–8 apps', self.text)
        self.assertIn('Reply', self.text)
        self.assertIn('In the language of the request', self.text)

    def test_is_allowed_to_say_no_and_a_yes_has_to_be_earned(self):
        decide = self.text[self.text.index('## 3. Decide'):self.text.index('## 4. Reply')]
        for verdict in ('**Build it**', '**Build a different cut**', "**Don't**"):
            self.assertIn(verdict, decide)
        self.assertIn('at least 3 same-job apps from different developers', decide)
        self.assertIn('A cut with no earner behind it is a guess', decide)
        self.assertIn('take the harsher verdict', decide)
        self.assertIn('if both build conditions hold, say build it', decide)
        self.assertIn('**Few competitors is not good news.**', self.text)

    def test_guards_against_the_known_traps_in_the_data(self):
        for anchor in ('**Count rows, not hits.**', 'Never divide one hit count by another', '**Identical revenue is filler.**',
                       'third-party estimate', 'Every figure comes from something you fetched in this turn',
                       'do not forecast what the user would earn', '"no reviews found", not "nobody complains"'):
            self.assertIn(anchor, self.text)

    def test_says_what_to_do_when_the_quota_is_gone(self):
        out = self.text[self.text.index('## When the data runs out'):]
        for anchor in ('429', 'https://stringers.io/start.html#key', 'https://stringers.io/en/start.html#key',
                       'based on partial data', 'never paste it into the chat', 'give no verdict from memory'):
            self.assertIn(anchor, out)

class TestBrandStyleToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'brand-style.md'))
        self.apple = read(os.path.join(SKILL, 'references', 'apple-ios.md'))

    def test_apple_is_the_default_and_its_spec_stays_in_the_reference(self):
        self.assertIn(route('brand-style'), routing_block())
        for link in ('(../references/apple-ios.md)', '(../references/craft-floor.md)', '(../references/mobile-stacks.md)'):
            self.assertIn(link, self.text)
        self.assertIn('Apple is the default', self.text)
        self.assertNotRegex(self.text, r'#[0-9A-Fa-f]{6}')      # values have one home: the reference or the brand's file

    def test_other_brands_come_from_the_public_library(self):
        for call in ('brands search "linear"', 'brands get <slug> -o', 'brands ref <slug> -o'):
            self.assertIn('python3 <skill-dir>/scripts/stringers.py ' + call, self.text)
        self.assertIn('describes one particular app', self.text)      # the library's own apple card is not this spec

    def test_steps_come_in_contract_order(self):
        order = ['## 1. Read the project', '## 2. Decide', '## 3. First reply: the plan, then stop',
                 '## 4. Build, once they agree', '## 5. Check, then report']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))

    def test_first_turn_reports_with_file_and_line_and_edits_nothing(self):
        first = self.text[self.text.index('## 3.'):self.text.index('## 4.')]
        self.assertIn('`file:line`', first)
        self.assertIn('Then wait', first)
        self.assertRegex(first, r'no file is edited, created or deleted in this turn')

    def test_features_are_inventoried_before_and_checked_after(self):
        self.assertIn('**Feature inventory:**', self.text[:self.text.index('## 2.')])
        self.assertIn('Walk the feature inventory line by line', self.text[self.text.index('## 5.'):])
        self.assertIn('**Never invent**', self.text)
        self.assertIn('**No brand assets:**', self.text)

    def test_reference_covers_every_part_the_tool_points_to(self):
        for section in ('## 2. Pick the archetype', '## 3. Type', '## 4. Color, shape, spacing', '## 5. Parts',
                        '## 6. Glass, per stack', '## 7. Tells'):
            self.assertIn(section, self.apple)
        for archetype in ('**Summary**', '**Log**', '**Chart page**', '**Browse**', '**Detail**', '**Agenda**',
                          '**Checklist**', '**Settings**', '**Form sheet**'):
            self.assertIn(archetype, self.apple)
        self.assertIn('Content never becomes glass', self.apple)
        self.assertIn('Apple does not publish them', self.apple)      # own working values are labelled as such

    def test_pinned_mobile_systems_exist_and_cover_core_sections(self):
        for fname in ('material-3.md', 'uber-base.md', 'wise-design.md'):
            self.assertIn(f'(../references/{fname})', self.text)
            spec = read(os.path.join(SKILL, 'references', fname))
            for section in ('## 2. Pick the archetype', '## 3. Type', '## 4. Color, shape, spacing',
                            '## 5. Parts', '## 6. Cross-stack engineering notes', '## 7. Tells'):
                self.assertIn(section, spec, fname)
            self.assertIn('aria-checked', spec, fname)
            self.assertIn('Symbol', spec, fname)

    def test_lessons_from_real_runs_stay_in(self):
        # Two apps rebuilt with a component called `Symbol` type-checked, bundled, and opened to a white screen.
        self.assertIn('none takes the name of a JavaScript or framework global', self.text)
        self.assertIn('does not prove that the app opens', self.text)
        self.assertIn('Call the wrapper `Icon`, never `Symbol`', self.apple)
        # A floating button above the tab bar covered the amounts in a list.
        self.assertIn('over rows it hides the amounts', self.apple)

    def test_text_colors_in_the_reference_are_readable(self):
        def luminance(h):
            c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            r, g, b = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        def contrast(a, b):
            hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
            return (hi + 0.05) / (lo + 0.05)

        rows = re.findall(r'(?m)^\| \w+ \| `#\w{6}` \| `(#\w{6})` \| `#\w{6}` \|$', self.apple)
        self.assertGreaterEqual(len(rows), 8)
        for text_tint in rows:
            self.assertGreaterEqual(contrast(text_tint, '#FFFFFF'), 4.5, text_tint)
        light, dark = re.search(r'\| Secondary label \| `(#\w{6})` \| `(#\w{6})` \|', self.apple).groups()
        self.assertGreaterEqual(contrast(light, '#F2F2F7'), 4.5)
        self.assertGreaterEqual(contrast(dark, '#1C1C1E'), 4.5)

class TestScreenshotsToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'screenshots.md'))

    def test_reuses_the_aso_track_and_both_bundled_scripts(self):
        self.assertIn('(../references/aso.md)', self.text)
        self.assertIn('replaces its Step 4', self.text)
        for call in ('aso search', 'aso get <id>', 'aso images <id>'):
            self.assertIn('python3 <skill-dir>/scripts/stringers.py ' + call, self.text)
        self.assertIn('stringers.py aso keywords', self.text)
        self.assertIn('<skill-dir>/scripts/render-aso.py', self.text)
        self.assertIn('<skill-dir>/scripts/build-aso-board.py', self.text)
        self.assertIn('--size 1206x2622', self.text)

    def test_two_rounds_in_contract_order_with_six_parallel_directions(self):
        order = ['## Tools you have', '## Round 1: build six directions and open the picker board',
                 '## Round 2: polish and export finals']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))
        r1 = self.text[self.text.index('## Round 1'):self.text.index('## Round 2')]
        for anchor in ('4 closely relevant peers', '2 on-brand sets + 4 reference-led styles',
                       'six parallel subagents', 'keeps each set\'s final HTML next to its PNGs in `option-N/`',
                       '"why": "1-2 short sentences on why this direction fits"', 'Give every set a `why`',
                       'stop and wait'):
            self.assertIn(anchor, r1)
        self.assertNotIn('"ref":', r1)

    def test_keeps_copy_out_and_checks_real_captures_and_apple_sizes(self):
        self.assertIn('belong to `/aso-copy`', self.text)
        self.assertIn('simctl io booted screenshot', self.text)
        r2 = self.text[self.text.index('## Round 2'):]
        self.assertIn('option-N/before/', r2)
        self.assertIn('https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/', r2)
        self.assertIn('supportsTablet', r2)


class TestBuildAsoBoard(unittest.TestCase):
    SCRIPT = os.path.join(SKILL, 'scripts', 'build-aso-board.py')

    def test_builds_offline_board_with_reasons_and_no_reference_links(self):
        d = tempfile.mkdtemp(prefix='aso-board-')
        self.addCleanup(shutil.rmtree, d, True)
        opt1 = os.path.join(d, 'option-1')
        os.makedirs(opt1)
        # Write tiny valid 2x2 RGB PNGs (stdlib only)
        raw = b'\x00' + b'\x10\x20\x30' * 2 + b'\x00' + b'\x40\x50\x60' * 2
        png = (b'\x89PNG\r\n\x1a\n' +
               struct.pack('>I', 13) + b'IHDR' + struct.pack('>IIBBBBB', 2, 2, 8, 2, 0, 0, 0) +
               struct.pack('>I', zlib.crc32(b'IHDR' + struct.pack('>IIBBBBB', 2, 2, 8, 2, 0, 0, 0))) +
               struct.pack('>I', len(zlib.compress(raw))) + b'IDAT' + zlib.compress(raw) +
               struct.pack('>I', zlib.crc32(b'IDAT' + zlib.compress(raw))) +
               struct.pack('>I', 0) + b'IEND' + struct.pack('>I', zlib.crc32(b'IEND')))
        for fn in ('01.png', '02.png'):
            with open(os.path.join(opt1, fn), 'wb') as f:
                f.write(png)
        manifest = os.path.join(d, 'board.json')
        with open(manifest, 'w', encoding='utf-8') as f:
            json.dump({
                'lang': 'zh',
                'app': {'name': 'DemoApp', 'category': 'Business'},
                'sets': [{
                    'n': 1, 'name': 'Dark', 'desc': 'Clean dark', 'why': ' Calm and easy to read. ',
                    'ref': {'name': 'dub', 'url': 'https://apps.apple.com/us/app/id1598920501'},
                    'dir': 'option-1',
                }],
            }, f)
        res = subprocess.run([sys.executable, self.SCRIPT, manifest], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        board_dir = os.path.join(d, 'board')
        self.assertTrue(os.path.isfile(os.path.join(board_dir, 'index.html')))
        self.assertTrue(os.path.isfile(os.path.join(board_dir, 'board.css')))
        self.assertTrue(os.path.isfile(os.path.join(board_dir, 'board.js')))
        self.assertTrue(os.path.isfile(os.path.join(board_dir, 'img', 'brand.svg')))
        data = json.loads(read(os.path.join(board_dir, 'board-data.json')))
        self.assertEqual(data['sets'][0]['why'], 'Calm and easy to read.')
        self.assertNotIn('ref', data['sets'][0])      # older manifests may still carry one; it never reaches the board
        self.assertEqual(len(data['sets'][0]['slides']), 2)
        self.assertNotIn('votes', data)
        html = read(os.path.join(board_dir, 'index.html'))
        self.assertIn('window.__BOARD_DATA__=', html)
        for banned in ('朋友视角', '投票', '放一起比', '隐私说明', '混搭', '1206×2622'):
            self.assertNotIn(banned, html)
        self.assertIn('Calm and easy to read.', html)
        js, css = (read(os.path.join(board_dir, n)) for n in ('board.js', 'board.css'))
        self.assertIn('esc(o.why)', js)
        self.assertNotIn('refA', js)
        self.assertNotRegex(css, r'\.ref\b')
        for text in (html, js):
            self.assertNotIn('参考 ', text)
            self.assertNotIn('1598920501', text)

        # Verify upload zip packing matches https://stringers.io/mcp/aso-board contract
        import io, zipfile
        mod = runpy.run_path(self.SCRIPT)
        payload = mod['pack_upload_zip'](board_dir, data)
        with zipfile.ZipFile(io.BytesIO(payload)) as zf:
            names = set(zf.namelist())
            self.assertIn('board-data.json', names)
            self.assertFalse(any(n.endswith('.svg') for n in names))
            zdata = json.loads(zf.read('board-data.json').decode('utf-8'))
            self.assertEqual(zdata['app']['icon'], '')
            self.assertEqual(zdata['sets'][0]['why'], 'Calm and easy to read.')
            for sl in zdata['sets'][0]['slides']:
                self.assertIn(sl['t'].split('?', 1)[0], names)
                self.assertIn(sl['l'].split('?', 1)[0], names)

        # Verify --upload gracefully falls back to local board when API key is missing
        env = dict(os.environ)
        env.pop('STRINGERS_API_KEY', None)
        env['HOME'] = d
        res2 = subprocess.run([sys.executable, self.SCRIPT, manifest, '--upload'], capture_output=True, text=True, env=env)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertIn('Local board built:', res2.stdout)
        self.assertIn('Falling back to local board:', res2.stderr)


class TestScreenshotRenderer(unittest.TestCase):
    """render-aso.py without Chrome: the alpha removal for machines without Pillow, and the size guard."""

    SCRIPT = os.path.join(SKILL, 'scripts', 'render-aso.py')

    def test_drop_alpha_decodes_every_png_filter_and_writes_plain_rgb(self):
        module = runpy.run_path(self.SCRIPT)
        w, h = 7, 5
        pixels = [bytearray((x * 37 + y * 91 + c * 53) & 255 if c < 3 else 255 for x in range(w) for c in range(4))
                  for y in range(h)]
        raw, prev = b'', bytearray(w * 4)
        for kind, line in enumerate(pixels):             # row 0 uses filter 0, row 1 filter 1, … row 4 filter 4
            coded = bytearray()
            for i, value in enumerate(line):
                a, b = (line[i - 4] if i >= 4 else 0), prev[i]
                c = prev[i - 4] if i >= 4 else 0
                paeth = min((abs(b - c), 0, a), (abs(a - c), 1, b), (abs(a + b - 2 * c), 2, c))[2]
                coded.append((value - (0, a, b, (a + b) >> 1, paeth)[kind]) & 255)
            raw += bytes([kind]) + bytes(coded)
            prev = line
        path = os.path.join(tempfile.mkdtemp(prefix='render-aso-'), 'rgba.png')
        self.addCleanup(shutil.rmtree, os.path.dirname(path), True)
        with open(path, 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n')
            for tag, body in ((b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)),
                              (b'IDAT', zlib.compress(raw)), (b'IEND', b'')):
                f.write(struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body)))
        self.assertEqual(module['png_info'](path), (w, h, 8, 6, False))
        module['drop_alpha'](path)
        self.assertEqual(module['png_info'](path), (w, h, 8, 2, False))
        with open(path, 'rb') as f:
            data = zlib.decompress(dict(module['png_chunks'](f.read()))[b'IDAT'])
        for y, line in enumerate(pixels):
            row = data[y * (w * 3 + 1):(y + 1) * (w * 3 + 1)]
            self.assertEqual(row[0], 0)
            self.assertEqual(row[1:], bytes(v for i, v in enumerate(line) if i % 4 != 3))

    @unittest.skipIf(os.name == 'nt', 'the stand-in browser is a shell script')
    def test_a_hung_browser_is_killed_and_retried(self):
        module = runpy.run_path(self.SCRIPT)
        d = tempfile.mkdtemp(prefix='render-aso-')
        self.addCleanup(shutil.rmtree, d, True)
        browser, count, png = (os.path.join(d, n) for n in ('chrome', 'count', 'out.png'))
        with open(browser, 'w') as f:       # hangs the first time, answers the second time
            f.write('#!/bin/sh\necho x >> "%s"\n[ "$(wc -l < "%s")" -lt 2 ] && exec sleep 60\n'
                    'for a in "$@"; do case "$a" in --screenshot=*) printf "IENDcrc4" > "${a#--screenshot=}";; esac; done\n'
                    % (count, count))
        os.chmod(browser, 0o755)
        module['shoot'](browser, 'file:///x.html', png, 10, 10, wait=1)
        self.assertEqual(read(count).count('x'), 2)
        self.assertTrue(os.path.exists(png))

    def test_a_size_with_another_aspect_ratio_is_refused(self):
        for size in ('1242x2208', '2064x2752', 'big'):
            out = subprocess.run([sys.executable, self.SCRIPT, 'x.html', '--size', size], capture_output=True, text=True)
            self.assertEqual(out.returncode, 2, size)
            self.assertIn('--size', out.stderr)

class TestIconToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'icon.md'))
        self.reference = read(os.path.join(SKILL, 'references', 'app-icon.md'))

    def test_reuses_the_craft_reference_and_the_bundled_script(self):
        self.assertIn('(../references/app-icon.md)', self.text)
        for call in ('neighbors "', 'board design/icon', 'export design/icon/final/icon.svg'):
            self.assertIn('python3 <skill-dir>/scripts/icon-kit.py ' + call, self.text)

    def test_neighbours_are_for_comparison_only(self):
        self.assertIn('neighbors --search "', self.text)
        self.assertIn('comparison only, never a source of shapes', self.text)
        self.assertIn("neighbors/\\nindex.html\\nsheet.png", read(os.path.join(SKILL, 'scripts', 'icon-kit.py')))   # never committed

    def test_steps_come_in_contract_order(self):
        order = ['## 1. Understand the App', '## 2. Draw four directions', '## 3. Hand over the page and stop', '## 4. After they pick']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))

    def test_first_turn_ends_with_a_choice_and_an_untouched_app(self):
        stop = self.text[self.text.index('## 3.'):self.text.index('## 4.')]
        self.assertIn('Then wait', stop)
        self.assertIn('untouched in this turn', stop)

    def test_the_agent_has_to_look_and_the_icon_has_to_survive_60_px(self):
        self.assertIn('**Open `sheet.png` and judge it**', self.text)
        self.assertIn('unclear at 60 px does not go on the page', self.text)

    def test_needs_no_image_model_and_says_what_was_not_checked(self):
        self.assertIn('Never make the page depend on it', self.text)
        self.assertIn('did not run a trademark search', self.text)

    def test_reference_holds_the_craft_and_the_bans(self):
        for anchor in ('No words, letters, numbers', "resembles an existing App's icon", 'Silhouette test', 'One light', '<filter id="vol"',
                       'Contact shadow', '3:1', 'Dark version'):
            self.assertIn(anchor, self.reference)


ICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024"><g id="background"><rect width="1024" height="1024" fill="#123"/></g>'
        '<g id="mark"><circle cx="512" cy="512" r="300" fill="#fa0"/></g></svg>')


class TestIconKit(unittest.TestCase):
    """Everything in scripts/icon-kit.py that needs neither a network nor a browser."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_loader('icon_kit', importlib.machinery.SourceFileLoader('icon_kit', os.path.join(SKILL, 'scripts', 'icon-kit.py')))
        cls.kit = importlib.util.module_from_spec(spec)
        dont, sys.dont_write_bytecode = sys.dont_write_bytecode, True
        try:
            spec.loader.exec_module(cls.kit)
        finally:
            sys.dont_write_bytecode = dont

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='icon-kit-')
        self.addCleanup(shutil.rmtree, self.root, True)

    def svg(self, content):
        path = os.path.join(self.root, 'icon.svg')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        return path

    def test_lint_accepts_a_layered_icon_and_names_each_problem(self):
        self.assertEqual(self.kit.lint(self.svg(ICON)), [])
        for broken, word in ((ICON.replace('0 0 1024 1024', '0 0 512 512'), 'viewBox'),
                             (ICON.replace('</g></svg>', '<text>A</text></g></svg>'), 'text'),
                             (ICON.replace('</g></svg>', '<image href="x.png"/></g></svg>'), 'image'),
                             (ICON.replace('id="background"', 'id="bg"'), 'background'),
                             (ICON.replace('</svg>', '<path d="M0 0"/></svg>'), 'outside a layer'),
                             (ICON.replace('</svg>', ''), 'not valid XML')):
            problems = self.kit.lint(self.svg(broken))
            self.assertTrue(any(word in p for p in problems), (word, problems))

    def test_layers_can_be_taken_apart(self):
        path = self.svg(ICON)
        front = self.kit.layer_svg(path, lambda i: i != 'background', '-256 -256 1536 1536')
        self.assertIn('circle', front)
        self.assertNotIn('rect', front)
        self.assertIn('viewBox="-256 -256 1536 1536"', front)

    def test_layers_for_icon_composer_carry_no_baked_effects(self):
        path = self.svg(ICON.replace('<g id="mark">', '<g id="mark" filter="url(#cast)">'))
        self.assertIn('filter=', self.kit.layer_svg(path, lambda i: True))
        self.assertNotIn('filter=', self.kit.layer_svg(path, lambda i: True, effects=False))

    def test_png_is_cropped_and_loses_its_alpha_without_pillow(self):
        # 4x3 RGBA, one row per filter type that Chrome uses most, pixel value encodes its position
        want, raw, prev = [], b'', bytearray(16)
        for y, f in enumerate((1, 2, 4)):
            row = bytearray(v for x in range(4) for v in (x * 40, y * 60, 200 - x * y, 255))
            want.append(bytes(row))
            enc = bytearray()
            for i, v in enumerate(row):
                a, b, c = (row[i - 4] if i > 3 else 0), prev[i], (prev[i - 4] if i > 3 else 0)
                p = a + b - c
                best = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
                enc.append((v - {1: a, 2: b, 4: best}[f]) & 255)
            raw += bytes([f]) + bytes(enc)
            prev = row

        def chunk(kind, body):
            return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
        path = os.path.join(self.root, 'a.png')
        with open(path, 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 4, 3, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
        hidden = {k: sys.modules.get(k) for k in ('PIL', 'PIL.Image')}
        sys.modules['PIL'] = None
        try:
            self.kit.crop(path, 3, 2, False)
        finally:
            for k, v in hidden.items():
                sys.modules.pop(k, None)
                if v is not None:
                    sys.modules[k] = v
        self.assertEqual(self.kit.png_info(path), (3, 2, 2))
        with open(path, 'rb') as f:
            data = f.read()
        n = struct.unpack('>I', data[33:37])[0]
        got = zlib.decompress(data[41:41 + n])
        self.assertEqual(got, b''.join(b'\0' + b''.join(want[y][x * 4:x * 4 + 3] for x in range(3)) for y in range(2)))

    def test_the_old_icon_is_backed_up_once_and_never_overwritten(self):
        path, backup = os.path.join(self.root, 'AppIcon.png'), os.path.join(self.root, 'previous')
        for content in ('the user icon', 'our first export', 'our second export'):
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
            self.kit.keep_old(path, backup)
        self.assertEqual(read(os.path.join(backup, 'AppIcon.png')), 'the user icon')

    def test_export_and_board_refuse_a_broken_icon_before_opening_a_browser(self):
        path = self.svg(ICON.replace('</g></svg>', '<text>A</text></g></svg>'))
        with open(os.path.join(self.root, 'board.json'), 'w', encoding='utf-8') as f:
            json.dump({'app': 'Demo', 'lang': 'en', 'options': [{'svg': 'icon.svg', 'name': 'x', 'idea': 'y'}]}, f)
        script = os.path.join(SKILL, 'scripts', 'icon-kit.py')
        for call in (['board', self.root], ['export', path, '--expo', os.path.join(self.root, 'out')]):
            out = subprocess.run([sys.executable, script] + call + ['--chrome', '/nonexistent'], capture_output=True, text=True)
            self.assertEqual(out.returncode, 1)
            self.assertIn('contains text', out.stdout + out.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.root, 'out')))

class TestMotionToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'motion.md'))
        self.stop = self.text[self.text.index('## 3. Reply, then stop'):self.text.index('## 4. After they answer')]
        self.after = self.text[self.text.index('## 4. After they answer'):]

    def test_reuses_the_motion_track_and_the_zero_login_library(self):
        self.assertIn('(../references/motion.md)', self.text)
        for url in ('https://stringers.io/motion/index.tsv', 'https://stringers.io/motion/posters/<slug>.webp',
                    'https://stringers.io/motion/code/expo/<slug>.tsx', 'https://stringers.io/motion/?m=<slug>'):
            self.assertIn(url, self.text)

    def test_steps_come_in_contract_order(self):
        order = ['## 1. Read the screens', '## 2. Match each one to the library', '## 3. Reply, then stop',
                 '## 4. After they answer']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))

    def test_picks_few_moments_and_names_what_stays_still(self):
        self.assertIn('Keep 1–3', self.text)
        self.assertIn('at most one celebration', self.text)
        for kind in ('**Finishing**', '**A number they caused**', '**A switch**', '**A wait**'):
            self.assertIn(kind, self.text)
        self.assertIn('**Leave these alone**', self.stop)
        self.assertIn('If nothing passes, say so and stop', self.text)

    def test_first_reply_is_short_plain_and_edits_nothing(self):
        for part in ('**Where**', '**Now → then**', '**From**', '**Cost**', 'will *not* come along', '`file:line`'):
            self.assertIn(part, self.stop)
        self.assertIn('Then wait', self.stop)
        self.assertRegex(self.stop, r'Do not edit any file in this turn, even when the request says to wire it in')

    def test_wiring_takes_the_behaviour_without_the_demo_or_new_packages(self):
        self.assertIn('**Take the behaviour, leave the stage.**', self.after)
        for leftover in ('simulated finger', 'autoplay loop', 'letter outlines', 'sample data'):
            self.assertIn(leftover, self.after)
        self.assertIn('Do not add it, or anything else, unless they agreed', self.after)
        for formula in ('stiffness `w²`, damping `2·z·w`', 'stiffness `(2π/r)²`, damping `4π·z/r`'):
            self.assertIn(formula, self.after)

    def test_a_wait_that_ends_in_a_finish_is_one_moment_and_paced(self):
        self.assertIn('is **one** moment', self.text)
        for rule in ('**Pace it.**', 'Failure ends it too', 'no failure path', 'nothing overlaps'):
            self.assertIn(rule, self.after)

    def test_wiring_is_safe_in_a_real_app(self):
        for rule in ('**Reduce Motion is your job**', 'useReducedMotion()', 'accessibilityReduceMotion',
                     'AccessibilityInfo.isReduceMotionEnabled()', 'Not on mount', 'exactly as long as the real wait',
                     'what you did not verify', '`react-native-web`'):
            self.assertIn(rule, self.after)


FIXTURE = {
    'package.json': json.dumps({'name': 'demo', 'dependencies': {
        'expo': '~52.0.0', 'react': '18.3.1', 'react-native': '0.76.0', 'expo-camera': '~16.0.0',
        '@stripe/stripe-react-native': '0.38.6', '@react-native-async-storage/async-storage': '1.23.1'}}, indent=2),
    'app.json': json.dumps({'expo': {'name': 'Demo', 'slug': 'demo', 'plugins': [],
                                     'ios': {'bundleIdentifier': 'app.demo', 'infoPlist': {}}}}, indent=2),
    'App.tsx': "import { StripeProvider } from '@stripe/stripe-react-native';\n"
               "export default function App() {\n  return <StripeProvider publishableKey=\"\" />;\n}\n",
    'src/config.ts': "export const API_BASE_URL = 'http://localhost:8787';\n",
    'src/auth.ts': "import { supabase } from './supabase';\n"
                   "export const register = (email: string, password: string) =>\n"
                   "  supabase.auth.signUp({ email, password });\n",
    'src/camera.tsx': "import { CameraView } from 'expo-camera';\nexport default CameraView;\n",
    'src/ai.ts': "export const ask = (body: string) =>\n"
                 "  fetch('https://api.openai.com/v1/chat/completions', { method: 'POST', body });\n",
    'store/metadata/en-US/name.txt': 'Demo\n',
    'store/metadata/en-US/description.txt': 'A demo app.\n\nNow also available on Android.\n',
    'store/metadata/en-US/privacy_url.txt': 'https://demo.app/privacy\n',
    'store/metadata/en-US/support_url.txt': 'https://demo.app/support\n',
}

# Runs the bundled scanner with every socket call turned into an error: a scan that passes is provably offline.
OFFLINE_RUNNER = (
    "import runpy, socket, sys\n"
    "def blocked(*a, **k):\n"
    "    raise RuntimeError('stringer-preflight tried to open a network connection')\n"
    "socket.socket = socket.create_connection = socket.getaddrinfo = blocked\n"
    "sys.argv = sys.argv[1:]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n")


class TestPrivacyToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'privacy.md'))
        self.reference = read(os.path.join(SKILL, 'references', 'privacy.md'))

    def test_reuses_the_reference_and_both_bundled_scripts(self):
        for anchor in ('(../references/privacy.md)', 'privacy-kit.py scan .', 'privacy-kit.py check', 'privacy-kit.py build',
                       'scripts/stringer-preflight .', 'https://developer.apple.com/app-store/app-privacy-details/'):
            self.assertIn(anchor, self.text)

    def test_first_round_asks_everything_once_and_changes_nothing(self):
        order = ['## 1. Find out what leaves the device', '## 2. First reply, then stop', '## 3. After the answers', '## 4. Second reply']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))
        first = self.text[positions[1]:positions[2]]
        for anchor in ('Nothing in the project has changed yet', '3–5 questions, all at once', 'Hard limit: 40 lines', 'Then wait', 'not legal advice'):
            self.assertIn(anchor, first)

    def test_no_padding_no_promises_no_publishing(self):
        for anchor in ('Installed or commented out is not collected', 'A permission is not collection', 'No promises on the user\'s behalf',
                       'What "delete" leaves behind', 'Do not pad it', 'do not publish', 'someone qualified'):
            self.assertIn(anchor, self.text)

    def test_every_sdk_row_cites_an_official_page_and_the_date_is_stated(self):
        table = self.reference[self.reference.index('## What the SDKs send'):self.reference.index('AI APIs, for')]
        rows = [r for r in table.splitlines() if r.startswith('| ') and not r.startswith('| SDK')]
        self.assertGreaterEqual(len(rows), 12)
        for row in rows:
            if not row.startswith('| Supabase'):          # a database sends what the project writes; there is no vendor list
                self.assertIn('https://', row)
        self.assertRegex(self.reference, r'\*\*20\d\d-\d\d-\d\d\*\*')


class TestPrivacyKit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kit = runpy.run_path(os.path.join(SKILL, 'scripts', 'privacy-kit.py'), run_name='privacy_kit')

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.put('package.json', '{"dependencies": {\n"@sentry/react-native": "7",\n"expo-contacts": "15"}}\n')
        self.put('app.ts', "import * as Sentry from '@sentry/react-native';\n// fetch('https://old.example/api')\nSentry.setUser({ id });\n\n\n\n\n\nfetch('https://api.mine.app/x', { body });\n")

    def put(self, name, text):
        with open(os.path.join(self.root, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def inventory(self, **over):
        row = {'type': 'CrashData', 'what': 'crash reports', 'to': ['Sentry'], 'purposes': ['AppFunctionality'], 'linked': True,
               'tracking': False, 'evidence': ['app.ts:3'], 'source': 'https://docs.sentry.io/'}
        row.update(over)
        return {'app': 'T', 'items': [row], 'skipped': [{'what': 'static file', 'evidence': ['app.ts:9']}]}

    def test_scan_tells_used_from_installed_and_ignores_comments(self):
        found = self.kit['scan'](self.root)
        self.assertEqual(list(found['used']), ['Sentry'])
        self.assertEqual(list(found['unused']), ['Contacts'])
        self.assertEqual([(s[0], s[1]) for s in found['sends']], [('app.ts', 3), ('app.ts', 9)])

    def test_scan_leaves_out_tests_and_local_database_reads(self):
        self.put('app.test.ts', "fetch('https://x.example')\n")
        self.put('Store.swift', 'let rows = try context.fetch(descriptor)\nlet d = try await URLSession.shared.data(from: url)\n')
        self.assertEqual([(s[0], s[1]) for s in self.kit['scan'](self.root)['sends'] if s[0] != 'app.ts'], [('Store.swift', 2)])

    def test_check_passes_a_true_inventory_and_names_each_kind_of_lie(self):
        check = self.kit['check']
        self.assertEqual(check(self.inventory(), self.root), [])
        for over, word in (({'type': 'Weight'}, 'data types'), ({'evidence': ['app.ts:99']}, 'past the end'), ({'evidence': ['nope.ts:1']}, 'does not exist'),
                           ({'evidence': ['app.ts:2']}, 'comment'), ({'source': ''}, 'vendor page'), ({'linked': None}, 'true or false'), ({'purposes': ['Fun']}, 'purposes')):
            self.assertTrue(any(word in b for b in check(self.inventory(**over), self.root)), word)

    def test_check_reports_a_sending_line_nobody_mentioned(self):
        inv = self.inventory()
        inv['skipped'] = []
        self.assertTrue(any('not covered: app.ts:9' in b for b in self.kit['check'](inv, self.root)))

    def test_policy_must_name_every_receiver_and_hold_no_placeholders(self):
        inv = self.inventory()
        inv['policy'] = {'en': {'title': 'P', 'updated': 'today', 'sections': [{'h': 'A', 'p': ['Write to [your email].']}]}}
        bad = ' '.join(self.kit['check'](inv, self.root))
        self.assertIn('never names Sentry', bad)
        self.assertIn('unfinished text', bad)

    def test_build_writes_two_standalone_pages_and_escapes_text(self):
        inv = self.inventory(what='<script>x</script>')
        doc = {'title': 'Privacy', 'updated': 'today', 'sections': [{'h': 'Who', 'p': ['Sentry gets <b>crashes</b>.', ['mail a@b.co']]}]}
        inv['policy'] = {'zh': doc, 'en': doc}
        self.put('inv.json', json.dumps(inv))
        done = subprocess.run([sys.executable, os.path.join(SKILL, 'scripts', 'privacy-kit.py'), 'build', os.path.join(self.root, 'inv.json'), self.root], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        for name in ('privacy-policy.html', 'app-store-labels.html'):
            page = read(os.path.join(self.root, 'privacy', name))
            self.assertNotIn('<script', page)
            self.assertNotRegex(page, r'(?:src|<link[^>]*href)="http')
            self.assertNotIn('<b>crashes</b>', page)
        self.assertIn('mailto:a@b.co', read(os.path.join(self.root, 'privacy', 'privacy-policy.html')))

    def test_types_cover_apples_list_in_both_languages(self):
        types = self.kit['TYPES']
        self.assertEqual(len(types), 35)
        self.assertEqual(types['DeviceID'][:2], ('设备 ID', 'Device ID'))

    def test_manifest_uses_apples_names_and_keeps_sdk_rows_out(self):
        inv = self.inventory()
        inv['apis'] = {'UserDefaults': ['CA92.1']}
        out = self.kit['manifest'](inv)
        self.assertEqual(out['NSPrivacyCollectedDataTypes'], [])       # Sentry's own manifest covers that row
        self.assertEqual(out['NSPrivacyAccessedAPITypes'][0]['NSPrivacyAccessedAPIType'], 'NSPrivacyAccessedAPICategoryUserDefaults')
        inv['items'][0]['own_code'] = True
        self.assertEqual(self.kit['manifest'](inv)['NSPrivacyCollectedDataTypes'][0]['NSPrivacyCollectedDataType'], 'NSPrivacyCollectedDataTypeCrashData')


class TestPreflightCommandRunsOffline(unittest.TestCase):
    """The exact call tools/preflight.md documents, on this branch's bundled scanner."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='tools-suite-')
        self.addCleanup(shutil.rmtree, self.root, True)
        for rel, content in FIXTURE.items():
            path = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)

    def snapshot(self):
        out = {}
        for d, _, names in os.walk(self.root):
            for n in names:
                p = os.path.join(d, n)
                with open(p, 'rb') as f:
                    out[os.path.relpath(p, self.root)] = hashlib.sha256(f.read()).hexdigest()
        return out

    def run_scanner(self, *args):
        return subprocess.run([sys.executable, '-c', OFFLINE_RUNNER, SCANNER, '.'] + list(args),
                              capture_output=True, text=True, cwd=self.root)

    def test_documented_command_reports_all_three_severities_offline_and_read_only(self):
        before = self.snapshot()
        out = self.run_scanner()
        self.assertEqual(out.returncode, 2, out.stderr)           # 2 = BLOCKED, a result and not a failure
        self.assertRegex(out.stdout, r'(?m)^Scanned \d+ files in \d+ms$')
        verdict = re.search(r'(?m)^Verdict: BLOCKED - (\d+) critical, (\d+) high, (\d+) warn$', out.stdout)
        self.assertTrue(verdict, out.stdout)
        critical, high, warn = map(int, verdict.groups())
        self.assertGreaterEqual(critical, 3)
        self.assertGreaterEqual(high, 2)
        self.assertGreaterEqual(warn, 1)
        for rule, where in (('IOS-AUTH-002', 'src/auth.ts:3'), ('IOS-BUILD-001', 'src/config.ts:1'),
                            ('IOS-PLIST-001', 'src/camera.tsx:1'), ('IOS-IAP-003', 'App.tsx:1'),
                            ('IOS-AI-001', 'src/ai.ts:2'), ('IOS-META-002', 'src/auth.ts:3')):
            self.assertRegex(out.stdout, r'%s  \[[^\]]+\]\n  [^\n]+\n  at   %s\n' % (rule, re.escape(where)))
        self.assertEqual(len(re.findall(r'(?m)^  \d\. ', out.stdout.split('Manual checks')[1])), 5)
        self.assertEqual(before, self.snapshot())                 # nothing written, nothing changed

    def test_metadata_outside_fastlane_is_only_audited_with_the_flag(self):
        plain = self.run_scanner()
        self.assertNotIn('IOS-META-001', plain.stdout)
        with_flag = self.run_scanner('--metadata', 'store/metadata')
        self.assertEqual(with_flag.returncode, 2, with_flag.stderr)
        self.assertRegex(with_flag.stdout, r'IOS-META-001  \[Apple 2\.3\]\n[^\n]+\n  at   store/metadata/en-US/description\.txt:3')

    def test_json_report_matches_the_text_verdict(self):
        report = json.loads(self.run_scanner('--json').stdout)
        self.assertEqual(report['verdict'], 'BLOCKED')
        self.assertEqual(sorted(set(f['severity'] for f in report['findings'])), ['CRITICAL', 'HIGH', 'WARN'])
        for f in report['findings']:
            for key in ('rule_id', 'guideline', 'file', 'fix'):
                self.assertTrue(f[key], f)


class TestDeSlopToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'de-slop.md'))

    def section(self, number):
        m = re.search(r'(?ms)^## %d\. .*?(?=^## |\Z)' % number, self.text)
        return m.group(0) if m else ''

    def test_steps_run_from_looking_to_checking(self):
        self.assertEqual(re.findall(r'(?m)^## (\d)\. ', self.text), ['1', '2', '3', '4', '5', '6'])

    def test_looks_at_real_renders_before_and_after(self):
        self.assertIn('npx expo export -p web', self.section(1))
        self.assertIn('--screenshot=', self.section(1))
        self.assertIn('mktemp -d', self.section(1))                     # exports stay out of the user's project
        self.assertIn('Render every screen as in step 1', self.section(6))
        self.assertIn('Do not claim a screen looks right if you did not open its image', self.text)

    def test_tells_carry_file_and_line_and_cover_the_usual_ones(self):
        tells = self.section(2)
        self.assertIn('`file:line`', tells)
        for tell in ('Stock palette', 'Emoji', 'floating card', 'Stat trio', 'Stripes', 'No hierarchy'):
            self.assertIn(tell, tells)

    def test_direction_comes_from_the_app_and_refuses_the_second_kind_of_slop(self):
        direction = self.section(3)
        self.assertIn('Swap test', direction)
        self.assertIn('Second-slop test', direction)
        for default in ('serif', 'cream', 'neon', 'monospace', 'signal yellow'):
            self.assertIn(default, direction)
        self.assertIn('Every screen carries it', direction)
        self.assertIn('skip the style picker', self.text)                # /brand-style and the style library are other jobs

    def test_first_round_reports_and_stops(self):
        report = self.section(4)
        self.assertIn('then stop', report.splitlines()[0])
        self.assertIn('Change no project file before the answer', report)
        self.assertIn('What stays', report)

    def test_build_reuses_the_references_and_keeps_every_function(self):
        self.assertIn('(../references/craft-floor.md)', self.section(5))
        self.assertIn('(../references/mobile-stacks.md)', self.section(5))
        self.assertIn('inventory', self.section(1))
        self.assertRegex(self.section(6), r'walk the inventory control by control')
        self.assertIn('Anything missing goes back in', self.section(6))


class TestUiInspireToolContract(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(TOOLS, 'ui-inspire.md'))

    def test_reuses_design_track_styles_cli_and_board_builder(self):
        self.assertIn(route('ui-inspire'), routing_block())
        for link in ('(../references/design.md)', '(../references/craft-floor.md)', '(../references/mobile-stacks.md)',
                     '(brand-style.md)', '(de-slop.md)'):
            self.assertIn(link, self.text)
        self.assertIn('python3 <skill-dir>/scripts/stringers.py', self.text)
        for call in ('S styles search', 'S styles sheet', 'S styles get <slug>', 'S styles ref <slug>'):
            self.assertIn(call, self.text)
        self.assertIn('<skill-dir>/scripts/build-ui-inspire-board.py', self.text)

    def test_two_round_four_by_four_board_with_gallery_fallback_then_one_shot_build(self):
        order = ['## Tools you have',
                 '## Round 1: search all 452 styles, render 4 directions × 4 real screens, and open the board',
                 '## Round 2: lock `DESIGN.md` and rebuild in one shot']
        positions = [self.text.index(h) for h in order]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('452-style', self.text)
        self.assertIn('390×844', self.text)
        self.assertIn('four parallel subagents', self.text)
        self.assertIn('/tmp/stringers-ui-inspire/board/index.html', self.text)
        self.assertIn('?pick=', self.text)
        self.assertIn('Leave all project files untouched in Round 1', self.text)
        self.assertIn('S styles get <slug> -o DESIGN.md', self.text)
        self.assertIn('## Project overrides', self.text)


class TestBuildUiInspireBoard(unittest.TestCase):
    SCRIPT = os.path.join(SKILL, 'scripts', 'build-ui-inspire-board.py')

    def _make_png_1x1(self, path):
        raw = b'\x00\xff\x00\x00'
        def chunk(tag, data):
            return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
        png = (b'\x89PNG\r\n\x1a\n' +
               chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)) +
               chunk(b'IDAT', zlib.compress(raw)) +
               chunk(b'IEND', b''))
        with open(path, 'wb') as f:
            f.write(png)

    def test_builds_offline_four_by_four_gallery_with_swatches_before_strip_and_pick_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._make_png_1x1(os.path.join(tmp, 'app.png'))
            options = []
            for i, slug in enumerate(('porcelain-deck', 'lunar-ledger', 'iris-rungs', 'custard-factspanel'), 1):
                screens = []
                for s, label in enumerate(('首页', '统计', '记一笔', '流水'), 1):
                    fn = f'opt{i}_{s}.html'
                    with open(os.path.join(tmp, fn), 'w', encoding='utf-8') as f:
                        f.write(f'<!doctype html><html><body><img src="app.png"><h1>{slug} {label}</h1></body></html>')
                    screens.append({'label': label, 'html': fn})
                options.append({
                    'n': i,
                    'name': f'方案 {i}',
                    'slug': slug,
                    'recommended': i == 1,
                    'mode': 'light' if i % 2 else 'dark',
                    'palette': [['画布', '#FAF9F5'], ['墨色', '#1C1C1C'], ['点睛', '#DE3B26']],
                    'traits': 'paper · serif',
                    'one_liner': f'一句话风格总结 {i}',
                    'reasons': [['贴合点一', '具体说明一'], ['贴合点二', '具体说明二']],
                    'screens': screens,
                })
            manifest = os.path.join(tmp, 'board.json')
            with open(manifest, 'w', encoding='utf-8') as f:
                json.dump({
                    'lang': 'zh',
                    'app': {'name': 'Expense Tracker', 'subtitle': '开源 Expo 记账 App'},
                    'before': {'title': '改造前', 'note': '紫黑原版', 'screens': [{'label': '首页', 'image': 'app.png'}, {'label': '统计', 'image': 'app.png'}]},
                    'pick_slugs': ['porcelain-deck', 'lunar-ledger', 'iris-rungs', 'custard-factspanel', 'kerf-ledger'],
                    'options': options,
                }, f)
            out_dir = os.path.join(tmp, 'board')
            res = subprocess.run([sys.executable, self.SCRIPT, manifest, '-o', out_dir], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            out_file = os.path.join(out_dir, 'index.html')
            self.assertTrue(os.path.isfile(out_file))
            html = read(out_file)
            self.assertEqual(html.count('<article class="set"'), 4)
            self.assertEqual(html.count('<iframe class="scr-frame"'), 16)
            self.assertEqual(html.count('data-copy="'), 4)
            self.assertIn('strip n4', html)
            self.assertIn('当前界面 · 改造前', html)
            self.assertIn('复制这套方案', html)
            self.assertIn('data:image/png;base64,', html)
            self.assertIn('https://stringers.io/styles/?s=porcelain-deck', html)
            self.assertIn('https://stringers.io/styles/?pick=porcelain-deck,lunar-ledger,iris-rungs,custard-factspanel,kerf-ledger', html)
            self.assertIn('逛全部 452 套', html)
            self.assertIn('#FAF9F5', html)

    def test_english_board_chrome_and_default_pick_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = os.path.join(tmp, 'board.json')
            with open(manifest, 'w', encoding='utf-8') as f:
                json.dump({
                    'lang': 'en',
                    'app': {'name': 'Stringers'},
                    'options': [{
                        'n': 1, 'name': 'Editorial Paper', 'slug': 'spine-still', 'recommended': True,
                        'mode': 'light+dark', 'palette': [['Canvas', '#FAF9F5']], 'traits': 'paper',
                        'one_liner': 'Crisp magazine list hierarchy.',
                        'reasons': [['Fits dense feeds', 'Tabular numbers line up cleanly.']],
                        'html_content': '<!doctype html><html><body>OK</body></html>',
                    }],
                }, f)
            res = subprocess.run([sys.executable, self.SCRIPT, manifest], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            html = read(os.path.join(tmp, 'board', 'index.html'))
            self.assertIn('<html lang="en">', html)
            self.assertIn('Pick an app look', html)
            self.assertIn('Copy this direction', html)
            self.assertIn('https://stringers.io/en/styles/?pick=spine-still', html)


if __name__ == '__main__':
    unittest.main()
