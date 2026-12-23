"""Regression tests for skills/stringers/scripts/stringer-security. Standard library only.

    python3 -m unittest discover -s tests -p test_security.py

Every rule gets a true positive and the look-alike that must not be reported. Fake keys are assembled at
runtime so no secret-shaped literal lives in the repository.
"""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCANNER = os.path.join(ROOT, 'skills', 'stringers', 'scripts', 'stringer-security')
OPENAI = 'sk-' + 'proj-' + 'FAKE1234FAKE5678FAKE9012FAKE'
ANTHROPIC = 'sk-' + 'ant-' + 'api03-FAKE1234FAKE5678FAKE9012'
FIREBASE = 'AI' + 'zaSyFAKE1234FAKE5678FAKE9012FAKE34567'
NO_NETWORK = ('import socket,sys,runpy\n'
              'def no(*a,**k): raise RuntimeError("network")\n'
              'socket.socket=no; socket.create_connection=no\n'
              'sys.argv=sys.argv[1:]; sys.dont_write_bytecode=True\n'
              'runpy.run_path(sys.argv[0], run_name="__main__")')


def jwt(role):
    def part(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip('=')
    return '.'.join([part({'alg': 'HS256', 'typ': 'JWT'}), part({'iss': 'supabase', 'role': role}), 'FAKE-SIGNATURE-FAKE'])


class ScanCase(unittest.TestCase):
    def scan(self, files, git=None):
        """git: commits made before the final files are written; each maps a path to its text, or None to delete it."""
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        if git is not None:
            self.git('init', '-q')
            for commit in git:
                for path, text in commit.items():
                    if text is None:
                        os.remove(os.path.join(self.root, path))
                    else:
                        self.write(path, text)
                self.git('add', '-A', '-f')
                self.git('commit', '-qm', 'x')
        for path, text in files.items():
            self.write(path, text)
        out = self.run_cli('.', '--json')
        self.assertIn(out.returncode, (0, 2), out.stderr)
        self.raw = out.stdout
        return json.loads(out.stdout)

    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-c', NO_NETWORK, SCANNER, *args], capture_output=True, text=True, cwd=self.root)

    def git(self, *args):
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.com',
                   GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@example.com')
        subprocess.run(['git', '-C', self.root, *args], check=True, env=env, capture_output=True)

    def write(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w', encoding='utf-8') as f:
            f.write(text)

    def rules(self, report):
        return sorted((f['rule'], f['severity']) for f in report['findings'])


class TestKeys(ScanCase):
    def test_key_in_app_is_critical_and_masked(self):
        r = self.scan({'src/ai.ts': '\nconst k = "%s"\n' % OPENAI, 'App/Info.plist': '<string>%s</string>' % ANTHROPIC})
        self.assertEqual(self.rules(r), [('KEY-IN-APP', 'CRITICAL')] * 2)
        self.assertIn(['src/ai.ts:2'], [f['where'] for f in r['findings']])
        for key in (OPENAI, ANTHROPIC):
            self.assertNotIn(key[:16], self.raw)

    def test_same_key_in_two_files_is_one_finding(self):
        r = self.scan({'src/a.ts': OPENAI, 'src/b.ts': OPENAI})
        self.assertEqual([f['where'] for f in r['findings']], [['src/a.ts:1', 'src/b.ts:1']])

    def test_supabase_role_is_read_from_the_token(self):
        r = self.scan({'src/db.ts': 'const anon = "%s"' % jwt('anon'), 'src/admin.ts': 'const k = "%s"' % jwt('service_role')})
        self.assertEqual([(f['rule'], f['where']) for f in r['findings']], [('KEY-IN-APP', ['src/admin.ts:1'])])
        self.assertEqual([(c['what'], c['where']) for c in r['cleared']], [('Supabase anon key', 'src/db.ts:1')])

    def test_public_client_keys_are_cleared(self):
        r = self.scan({'src/buy.ts': 'configure("%s"); stripe("%s")' % ('appl_' + 'FAKEfakeFAKEfake', 'pk_' + 'live_' + 'FAKEfakeFAKEfake'),
                       'App/GoogleService-Info.plist': '<string>%s</string>' % FIREBASE})
        self.assertEqual((r['findings'], len(r['cleared'])), ([], 3))

    def test_google_key_used_for_gemini_is_reported(self):
        r = self.scan({'src/ai.ts': 'fetch("https://generativelanguage.googleapis.com/v1?key=%s")' % FIREBASE})
        self.assertEqual(self.rules(r), [('KEY-IN-APP', 'CRITICAL')])

    def test_public_prefix_with_a_secret_name(self):
        r = self.scan({'src/ai.ts': 'const k = process.env.EXPO_PUBLIC_OPENAI_API_KEY',
                       'src/db.ts': 'process.env.EXPO_PUBLIC_SUPABASE_ANON_KEY + process.env.EXPO_PUBLIC_API_URL'})
        self.assertEqual([f['where'] for f in r['findings']], [['src/ai.ts:1']])

    def test_env_line_counts_as_bundled_only_when_code_reads_it(self):
        env = {'.env': 'EXPO_PUBLIC_OPENAI_API_KEY=%s\n' % OPENAI}
        self.assertEqual(self.rules(self.scan(env)), [('ENV-UNUSED', 'WARN')])
        r = self.scan(dict(env, **{'src/ai.ts': 'process.env.EXPO_PUBLIC_OPENAI_API_KEY'}))
        self.assertEqual([(f['severity'], f['where']) for f in r['findings']], [('CRITICAL', ['src/ai.ts:1', '.env:1'])])

    def test_server_reads_secret_is_fine_but_a_literal_is_not(self):
        self.assertEqual(self.scan({'functions/a.js': 'const k = process.env.OPENAI_API_KEY'})['findings'], [])
        self.assertEqual(self.rules(self.scan({'functions/a.js': 'const k = "%s"' % OPENAI})), [('KEY-IN-REPO', 'HIGH')])

    def test_placeholders_and_templates_are_not_keys(self):
        r = self.scan({'.env.example': 'OPENAI_API_KEY=sk-your-key-goes-right-here', 'src/a.ts': '"sk-xxxxxxxxxxxxxxxxxxxxxxxx"'})
        self.assertEqual(r['findings'], [])


class TestSupabase(ScanCase):
    TABLE = 'create table public.notes (id uuid primary key, user_id uuid references auth.users (id), body text);\n'

    def sql(self, *parts):
        return self.scan({'supabase/migrations/%02d.sql' % i: p for i, p in enumerate(parts, 1)})

    def test_table_without_rls(self):
        r = self.sql(self.TABLE)
        self.assertEqual([(f['rule'], f['severity'], f['where']) for f in r['findings']],
                         [('TABLE-OPEN', 'CRITICAL', ['supabase/migrations/01.sql:1'])])

    def test_later_migrations_count(self):
        on = 'ALTER TABLE ONLY "public"."notes" ENABLE ROW LEVEL SECURITY;'
        self.assertEqual(self.sql(self.TABLE, on)['findings'], [])
        r = self.sql(self.TABLE, on, 'alter table notes disable row level security;')
        self.assertEqual(r['findings'][0]['where'], ['supabase/migrations/03.sql:1'])

    def test_comments_dropped_tables_and_private_schemas(self):
        self.assertEqual(self.rules(self.sql(self.TABLE + '-- alter table notes enable row level security;')), [('TABLE-OPEN', 'CRITICAL')])
        self.assertEqual(self.sql(self.TABLE, 'drop table notes;', 'create table private.jobs (id int);')['findings'], [])

    def test_policies(self):
        on = self.TABLE + 'alter table notes enable row level security;'
        for body, want in (('for select using (true)', [('POLICY-WIDE', 'CRITICAL')]),
                           ('for all using (true) with check (true)', [('POLICY-WIDE', 'CRITICAL')]),
                           ('for select to authenticated using (true)', [('POLICY-WIDE', 'HIGH')]),
                           ("for select using (auth.role() = 'authenticated')", [('POLICY-WIDE', 'HIGH')]),
                           ('for select using (auth.uid() = user_id)', []),
                           ('for all to service_role using (true)', [])):
            with self.subTest(body=body):
                self.assertEqual(self.rules(self.sql(on + 'create policy "p" on notes %s;' % body)), want)
        self.assertEqual(self.sql(on + 'create policy "p" on notes using (true);', 'drop policy "p" on notes;')['findings'], [])

    def test_public_catalogue_is_cleared(self):
        r = self.sql('create table foods (id int, name text); alter table foods enable row level security;'
                     'create policy "read" on foods for select using (true);')
        self.assertEqual(r['findings'], [])
        self.assertIn('`foods`', r['cleared'][0]['what'])

    def test_self_upgrade_and_its_column_guard(self):
        base = ('create table profiles (id uuid, name text, is_pro boolean); alter table profiles enable row level security;'
                'create policy "own" on profiles for update using (auth.uid() = id);')
        self.assertEqual(self.rules(self.sql(base)), [('SELF-UPGRADE', 'HIGH')])
        guard = 'revoke update on profiles from authenticated; grant update (name) on profiles to authenticated;'
        self.assertEqual(self.sql(base, guard)['findings'], [])

    def test_table_only_seen_in_code_is_not_seen(self):
        r = self.scan({'src/a.ts': "import {supabase} from './supabase'\nsupabase.from('orders').select()\nsupabase.storage.from('photos').list()"})
        self.assertEqual(r['findings'], [])
        self.assertIn('`orders`', r['not_seen'][0]['what'])
        self.assertNotIn('photos', r['not_seen'][0]['what'])


class TestFirebase(ScanCase):
    def rule(self, path, allow, extra=''):
        return self.scan({'firestore.rules': 'service cloud.firestore {\n match /databases/{d}/documents {\n%s match %s {\n %s\n }\n }\n}' % (extra, path, allow)})

    def test_open_and_login_only_rules(self):
        for path, allow, want in (('/{document=**}', 'allow read, write: if true;', [('RULES-OPEN', 'CRITICAL')]),
                                  ('/{document=**}', 'allow read, write;', [('RULES-OPEN', 'CRITICAL')]),
                                  ('/{document=**}', 'allow read, write: if request.time < timestamp.date(2030, 1, 1);', [('RULES-OPEN', 'CRITICAL')]),
                                  ('/messages/{id}', 'allow read: if request.auth != null;', [('RULES-WIDE', 'CRITICAL')]),
                                  ('/users/{uid}/notes/{id}', 'allow read, write: if request.auth.uid == uid;', []),
                                  ('/{document=**}', 'allow read, write: if false;', []),
                                  ('/messages/{id}', '// allow read, write: if true;', [])):
            with self.subTest(allow=allow, path=path):
                self.assertEqual(self.rules(self.rule(path, allow)), want)

    def test_helper_functions_are_followed(self):
        helper = 'function signedIn() { return request.auth != null; }\n'
        self.assertEqual(self.rules(self.rule('/orders/{id}', 'allow read: if signedIn();', helper)), [('RULES-WIDE', 'CRITICAL')])
        self.assertEqual(self.rule('/orders/{id}', 'allow read: if signedIn() && resource.data.uid == request.auth.uid;', helper)['findings'], [])

    def test_public_catalogue_is_cleared_and_missing_rules_are_not_seen(self):
        r = self.rule('/recipes/{id}', 'allow read: if true; allow write: if false;')
        self.assertEqual((r['findings'], len(r['cleared'])), ([], 1))
        r = self.scan({'App/Db.swift': 'let db = Firestore.firestore()'})
        self.assertIn('Firestore security rules', [n['what'] for n in r['not_seen']])

    def test_paid_field_in_the_users_own_document(self):
        code = {'functions/index.js': "const db = require('firebase-admin/firestore'); if (user.data()?.scanCredits < 1) stop();"}
        rules = 'service cloud.firestore {\n match /databases/{d}/documents {\n match /users/{uid} {\n %s\n }\n }\n}'
        own = 'allow write: if request.auth.uid == uid'
        self.assertEqual(self.rules(self.scan(dict(code, **{'firestore.rules': rules % (own + ';')}))), [('SELF-UPGRADE', 'HIGH')])
        for guard in (" && !('scanCredits' in request.resource.data);",
                      " && !request.resource.data.diff(resource.data).affectedKeys().hasAny(['scanCredits']);"):
            self.assertEqual(self.scan(dict(code, **{'firestore.rules': rules % (own + guard)}))['findings'], [])

    def test_realtime_database(self):
        r = self.scan({'database.rules.json': '{"rules": {".read": true, ".write": "auth != null"}}'})
        self.assertEqual(self.rules(r), [('RULES-OPEN', 'CRITICAL'), ('RULES-WIDE', 'HIGH')])


class TestAppAndServer(ScanCase):
    def test_tokens_in_plain_storage(self):
        r = self.scan({'src/a.ts': "AsyncStorage.setItem('auth_token', t)", 'App/S.swift': 'UserDefaults.standard.set(t, forKey: "refreshToken")'})
        self.assertEqual(self.rules(r), [('TOKEN-PLAIN', 'HIGH')] * 2)

    def test_harmless_values_in_plain_storage(self):
        r = self.scan({'src/a.ts': "AsyncStorage.setItem('pushToken', t); AsyncStorage.setItem('tokenCount', n); SecureStore.setItemAsync('auth_token', t)",
                       'App/S.swift': 'UserDefaults.standard.set(true, forKey: "hasSeenOnboarding")'})
        self.assertEqual((r['findings'], r['read']), ([], []))

    def test_local_paid_flag_is_left_to_the_reader(self):
        r = self.scan({'src/a.ts': "AsyncStorage.setItem('isPro', 'true')", 'App/S.swift': 'UserDefaults.standard.set(true, forKey: "isPremium")'})
        self.assertEqual((r['findings'], len(r['read'])), ([], 2))

    def edge(self, body, verify='false'):
        return self.scan({'supabase/config.toml': '[functions.ask]\nverify_jwt = %s\n' % verify, 'supabase/functions/ask/index.ts': body})

    def test_paid_endpoint(self):
        call = "Deno.serve(async (req) => { await fetch('https://api.openai.com/v1/responses') })"
        self.assertEqual(self.rules(self.edge(call)), [('PAID-OPEN', 'HIGH')])
        self.assertEqual(self.rules(self.edge(call, 'true')), [('PAID-NO-LIMIT', 'WARN')])
        self.assertEqual(self.edge('const u = await db.auth.getUser(t); if (dailyCount > 20) return; ' + call)['findings'], [])

    def test_login_check_in_a_shared_helper_counts(self):
        files = {'supabase/config.toml': '[functions.ask]\nverify_jwt = false\n',
                 'supabase/functions/_shared/auth.ts': 'export const who = (db, t) => db.auth.getUser(t); export const dailyLimit = 20;',
                 'supabase/functions/ask/index.ts': "import { who } from '../_shared/auth.ts'\nDeno.serve(async () => fetch('https://api.openai.com/v1/responses'))"}
        self.assertEqual(self.scan(files)['findings'], [])
        files['supabase/functions/_shared/auth.ts'] = 'export const who = 1;'
        self.assertEqual(self.rules(self.scan(files)), [('PAID-OPEN', 'HIGH')])

    def test_webhook_with_a_shared_secret_is_cleared(self):
        r = self.edge("Deno.serve((req) => { if (req.headers.get('authorization') !== s) return no; })")
        self.assertEqual((r['findings'], r['read'], len(r['cleared'])), ([], [], 1))
        self.assertEqual(len(self.edge("Deno.serve((req) => db.from('x').delete())")['read']), 1)


class TestGit(ScanCase):
    def test_deleted_env_is_still_in_history(self):
        r = self.scan({'a.ts': '1'}, git=[{'.env': 'OPENAI_API_KEY=%s\n' % OPENAI, 'b.ts': '1'}, {'.env': None}])
        self.assertEqual(self.rules(r), [('SECRET-IN-GIT', 'HIGH')])
        self.assertIn('still in the history', r['findings'][0]['title'])
        self.assertNotIn(OPENAI[:16], self.raw)

    def test_env_without_secrets_and_templates_are_fine(self):
        r = self.scan({'a.ts': '1'}, git=[{'.env': 'EXPO_PUBLIC_API_URL=https://example.com\n', '.env.example': 'OPENAI_API_KEY=\n'}])
        self.assertEqual(r['findings'], [])

    def test_committed_service_account(self):
        r = self.scan({}, git=[{'a.js': '1', 'scripts/serviceAccount.json': '{"private_key_id": "abcdef123456", "private_key": "FAKE"}'}])
        self.assertEqual(self.rules(r), [('SECRET-IN-GIT', 'HIGH')])
        self.assertIn('key id abcdef…', r['findings'][0]['title'])

    def test_untracked_env_that_is_not_ignored(self):
        self.assertEqual(self.rules(self.scan({'.env': 'A=1'}, git=[{'a.ts': '1'}])), [('ENV-NOT-IGNORED', 'WARN')])
        self.assertEqual(self.scan({'.env': 'A=1'}, git=[{'a.ts': '1', '.gitignore': '.env\n'}])['findings'], [])


class TestCommandLine(ScanCase):
    def snapshot(self):
        out = {}
        for d, _, names in os.walk(self.root):
            for n in names:
                with open(os.path.join(d, n), 'rb') as f:
                    out[os.path.join(d, n)] = hashlib.sha256(f.read()).hexdigest()
        return out

    def test_exit_codes_masking_and_read_only(self):
        self.scan({'src/ai.ts': OPENAI}, git=[{'README.md': 'x'}])
        before = self.snapshot()
        out = self.run_cli('.')
        self.assertEqual(out.returncode, 2)
        self.assertRegex(out.stdout, r'^Result: 1 critical, 0 high, 0 warn\n')
        self.assertNotIn(OPENAI[:16], out.stdout)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(self.run_cli('missing-folder').returncode, 1)
        self.assertEqual(self.run_cli('--nope').returncode, 1)

    def test_clean_project_exits_zero(self):
        self.scan({'src/a.ts': 'export const a = 1'})
        self.assertEqual(self.run_cli('.').returncode, 0)


if __name__ == '__main__':
    unittest.main()
