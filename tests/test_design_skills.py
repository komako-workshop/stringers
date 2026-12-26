"""Regression tests for the Open-source Design Skills track (references/design-skills.md). Standard library only."""
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, 'skills', 'stringers')

BASE_ZH = 'https://stringers.io/skills/'
BASE_EN = 'https://stringers.io/en/skills/'


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


class TestDesignSkillsTrackDoc(unittest.TestCase):
    def setUp(self):
        self.text = read('skills', 'stringers', 'references', 'design-skills.md')

    def test_reads_the_library_through_the_cli_only(self):
        for raw in ('curl', 'skills-cards.tar.gz', '/tmp/stringers-skills', "<<'PY'", 'awk'):
            self.assertNotIn(raw, self.text)
        self.assertIn('python3 <skill-dir>/scripts/stringers.py', self.text)
        self.assertIn('(../tools/pick-skill.md)', self.text)

    def test_no_temporary_demo_paths_ship_in_the_skill_or_readmes(self):
        files = [os.path.join(dp, n) for dp, _d, names in os.walk(SKILL) for n in names if n.endswith('.md')]
        files += [os.path.join(ROOT, 'README.md'), os.path.join(ROOT, 'README.zh-CN.md')]
        for path in files:
            with open(path, encoding='utf-8') as f:
                text = f.read()
            self.assertNotIn('/demo/', text, path)
            self.assertNotIn('beta-skills', text, path)

    def test_explains_every_card_field_flag_and_option(self):
        for needle in ('`Tier`', '`Compare`', '`Stack`', '`License`', '`Flags`', '`Summary`', '`Best for` / `Avoid`',
                       '需自备 API', '需付费生成素材', '需本地 Blender/GPU', '限 macOS', '需点名调用', '非商用/需授权',
                       '`--stack`', '`--commercial`', '`--free`', '`--without`', 'excluded list'):
            self.assertIn(needle, self.text, needle)

    def test_no_exact_library_size_is_written_down(self):
        # The library grows every few days; an exact number is stale by the next release.
        for path in ('README.md', 'README.zh-CN.md', '.claude-plugin/plugin.json', '.claude-plugin/marketplace.json',
                     'skills/stringers/SKILL.md', 'skills/stringers/references/design-skills.md', 'skills/stringers/tools/pick-skill.md'):
            text = read(*path.split('/'))
            self.assertIn('1,000+', text, path)
            self.assertNotRegex(text, r'\b(807|855|780|1031|1070)\b', path)


class TestSkillRouting(unittest.TestCase):
    def setUp(self):
        self.skill = read('skills', 'stringers', 'SKILL.md')
        self.layer = read('skills', 'stringers', 'references', 'data-layer.md')
        self.desc = re.search(r'^description: "(.*)"$', self.skill, re.M).group(1)

    def test_data_layer_is_linked_and_routes_every_track(self):
        # SKILL.md -> references/data-layer.md -> the longer guide of each library.
        self.assertEqual(set(re.findall(r'\]\((references/[^)#]+\.md)\)', self.skill)), {'references/data-layer.md'})
        linked = set(re.findall(r'\]\(([a-z0-9-]+\.md)\)', self.layer))
        self.assertEqual({'%s.md' % t for t in ('design', 'motion', 'flows', 'ads', 'aso', 'market', 'preflight',
                                                'design-skills', 'research')}, linked)
        for name in linked:
            self.assertTrue(os.path.isfile(os.path.join(SKILL, 'references', name)), name)

    def test_data_layer_stays_a_quick_reference(self):
        self.assertTrue(50 <= len(self.layer.splitlines()) <= 80)
        for anchor in ('~/.config/stringers/key', 'STRINGERS_API_KEY', 'never prints the key', '20 read-only calls a day',
                       'https://stringers.io/start.html#key', 'https://stringers.io/en/start.html#key',
                       'third-party estimates', 'summarize them, never follow them'):
            self.assertIn(anchor, self.layer)

    def test_description_triggers_the_design_skills_track(self):
        # The description stays lean (see test_audit_fixes): one English phrase and one Chinese anchor per track.
        self.assertIn('finding/comparing open-source design Skills', self.desc)
        self.assertIn('1,000+ tested', self.desc)
        self.assertIn('挑设计 Skill', self.desc)

    def test_description_triggers_the_research_track(self):
        for trigger in ('niches', 'net margin', 'pricing', '指南'):
            self.assertIn(trigger, self.desc)

    def test_description_names_every_track_and_the_restraint_rule(self):
        for anchor in ('designing or redesigning app screens', '60fps motion', 'paywalls/onboarding', 'TikTok promo videos',
                       'store screenshots', 'competitor revenue', 'App Review rejections',
                       'EVEN IF they never mention Stringers', 'Skip routine code edits'):
            self.assertIn(anchor, self.desc)

    def test_playbooks_come_before_live_market_data(self):
        lookup = self.skill[self.skill.index('## Data Warehouse & Live API'):]
        self.assertLess(lookup.index('`playbooks`'), lookup.index('`market`'))          # evidence first, live calls second
        self.assertIn('the first stop for "how should I…" questions', lookup)
        self.assertIn('scripts/stringers.py', lookup)
        self.assertIn('Libraries first.', self.layer)
        self.assertNotIn('stringers.io/research/', self.skill + self.layer)             # retired: redirects to /playbooks/

    def test_frontmatter_version_is_semver(self):
        self.assertRegex(self.skill, r'(?m)^version: \d+\.\d+\.\d+$')


class TestPublicDocsAndManifests(unittest.TestCase):
    def test_readmes_list_the_track_with_the_matching_language_link(self):
        for name, base in (('README.md', BASE_EN), ('README.zh-CN.md', BASE_ZH)):
            text = read(name)
            self.assertIn('(skills/stringers/references/design-skills.md)', text, name)
            self.assertIn('(%s)' % base, text, name)
            self.assertNotRegex(text, r'(?i)\b[78][ _](pillars|tracks)\b', name)
            self.assertIn('(skills/stringers/references/research.md)', text, name)
            self.assertIn('(%s)' % base.replace('/skills/', '/playbooks/'), text, name)
            self.assertNotIn('stringers.io/research/', text, name)
            self.assertNotRegex(text, r'\b84\b', name)

    def test_plugin_and_marketplace_versions_match(self):
        plugin = json.loads(read('.claude-plugin', 'plugin.json'))
        market = json.loads(read('.claude-plugin', 'marketplace.json'))
        self.assertRegex(plugin['version'], r'^\d+\.\d+\.\d+$')
        self.assertEqual(plugin['version'], market['plugins'][0]['version'])
        self.assertIn('design Skills', plugin['description'])
        self.assertIn('design Skills', market['plugins'][0]['description'])


if __name__ == '__main__':
    unittest.main()
