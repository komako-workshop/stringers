#!/usr/bin/env python3
"""privacy-kit: the checking and drawing half of /privacy. Python 3 standard library, offline, never uploads anything.

  privacy-kit.py scan  <app root>                 SDKs and every place data can leave the device, from the code
  privacy-kit.py types                            Apple's data types: inventory key, Chinese name, English name
  privacy-kit.py check <inventory.json> <root>    every claim points at a real line, and nothing the scan saw is missing
  privacy-kit.py build <inventory.json> <root>    after a clean check: privacy-policy.html + app-store-labels.html in <root>/privacy
  privacy-kit.py manifest <inventory.json> [--expo]   prints PrivacyInfo.xcprivacy (or the app.json block)
  privacy-kit.py manifest --extension UserDefaults=1C8F.1 [API=CODE ...]   the same for a widget or other extension

The inventory format is in references/privacy.md. Exit code 0 = clean, 2 = problems to fix, 1 = usage error.
"""
import html
import json
import os
import plistlib
import re
import sys

GROUPS = [  # Apple's order on the App Privacy page: (group zh, group en, [(key, zh, en)])
    ('联系信息', 'Contact Info', [('Name', '姓名', 'Name'), ('EmailAddress', '电子邮件地址', 'Email Address'), ('PhoneNumber', '电话号码', 'Phone Number'), ('PhysicalAddress', '实际地址', 'Physical Address'), ('OtherUserContactInfo', '其他用户联系信息', 'Other User Contact Info')]),
    ('健康健美', 'Health & Fitness', [('Health', '健康', 'Health'), ('Fitness', '健身', 'Fitness')]),
    ('财务信息', 'Financial Info', [('PaymentInfo', '付款信息', 'Payment Info'), ('CreditInfo', '信用信息', 'Credit Info'), ('OtherFinancialInfo', '其他财务信息', 'Other Financial Info')]),
    ('位置', 'Location', [('PreciseLocation', '精确位置', 'Precise Location'), ('CoarseLocation', '粗略位置', 'Coarse Location')]),
    ('敏感信息', 'Sensitive Info', [('SensitiveInfo', '敏感信息', 'Sensitive Info')]),
    ('联系人', 'Contacts', [('Contacts', '联系人', 'Contacts')]),
    ('用户内容', 'User Content', [('EmailsOrTextMessages', '电子邮件或短信', 'Emails or Text Messages'), ('PhotosorVideos', '照片或视频', 'Photos or Videos'), ('AudioData', '音频数据', 'Audio Data'), ('GameplayContent', '游戏内容', 'Gameplay Content'), ('CustomerSupport', '客户支持', 'Customer Support'), ('OtherUserContent', '其他用户内容', 'Other User Content')]),
    ('浏览历史记录', 'Browsing History', [('BrowsingHistory', '浏览历史记录', 'Browsing History')]),
    ('搜索历史记录', 'Search History', [('SearchHistory', '搜索历史记录', 'Search History')]),
    ('标识符', 'Identifiers', [('UserID', '用户 ID', 'User ID'), ('DeviceID', '设备 ID', 'Device ID')]),
    ('购买项目', 'Purchases', [('PurchaseHistory', '购买历史记录', 'Purchase History')]),
    ('使用数据', 'Usage Data', [('ProductInteraction', '产品交互', 'Product Interaction'), ('AdvertisingData', '广告数据', 'Advertising Data'), ('OtherUsageData', '其他使用数据', 'Other Usage Data')]),
    ('诊断', 'Diagnostics', [('CrashData', '崩溃数据', 'Crash Data'), ('PerformanceData', '性能数据', 'Performance Data'), ('OtherDiagnosticData', '其他诊断数据', 'Other Diagnostic Data')]),
    ('周围环境', 'Surroundings', [('EnvironmentScanning', '环境扫描', 'Environment Scanning')]),
    ('身体', 'Body', [('Hands', '手部', 'Hands'), ('Head', '头部', 'Head')]),
    ('其他数据', 'Other Data', [('OtherDataTypes', '其他数据类型', 'Other Data Types')]),
]
TYPES = {k: (zh, en, gz, ge) for gz, ge, rows in GROUPS for k, zh, en in rows}
PURPOSES = {'ThirdPartyAdvertising': ('第三方广告', 'Third-Party Advertising'), 'DeveloperAdvertising': ('开发者的广告或营销', "Developer's Advertising or Marketing"),
            'Analytics': ('分析', 'Analytics'), 'ProductPersonalization': ('产品个性化', 'Product Personalization'),
            'AppFunctionality': ('App 功能', 'App Functionality'), 'Other': ('其他用途', 'Other Purposes')}
REASONS = {'UserDefaults': {'CA92.1', '1C8F.1', 'C56D.1', 'AC6B.1'}, 'FileTimestamp': {'DDA9.1', 'C617.1', '3B52.1', '0A2A.1'},
           'SystemBootTime': {'35F9.1', '8FFB.1', '3D61.1'}, 'DiskSpace': {'85F4.1', 'E174.1', '7D9E.1', 'B728.1'}, 'ActiveKeyboards': {'3EC4.1', '54BD.1'}}

# name, package names in a manifest or lock file, how the code uses it
SDKS = [
    ('Supabase', r'supabase', r'supabase'), ('Firebase', r'firebase', r'firebase'), ('RevenueCat', r'purchases-(?:ios|flutter|hybrid)|react-native-purchases|purchases_flutter|RevenueCat', r'RevenueCat|react-native-purchases|purchases_flutter'),
    ('Superwall', r'superwall', r'superwall'), ('Adapty', r'adapty', r'adapty'), ('Sentry', r'sentry', r'sentry'), ('PostHog', r'posthog', r'posthog'),
    ('Mixpanel', r'mixpanel', r'mixpanel'), ('Amplitude', r'amplitude', r'amplitude'), ('TelemetryDeck', r'telemetrydeck', r'telemetrydeck'), ('AppsFlyer', r'appsflyer', r'appsflyer'),
    ('Adjust', r'react-native-adjust|adjust_sdk|adjust/ios_sdk', r'react-native-adjust|adjust_sdk|AdjustSdk'), ('Facebook / Meta', r'fbsdk|facebook-ios-sdk|facebook_app_events', r'fbsdk|FBSDK|FacebookCore|facebook_app_events'),
    ('Google Mobile Ads', r'google-mobile-ads|google_mobile_ads|swift-package-manager-google-mobile-ads', r'google-mobile-ads|google_mobile_ads|GoogleMobileAds'), ('OneSignal', r'onesignal', r'onesignal'),
    ('Google Sign-In', r'google-signin|GoogleSignIn|google_sign_in', r'google-signin|GoogleSignIn|google_sign_in'), ('Clerk', r'@clerk|clerk', r'@clerk|ClerkSDK|clerk'), ('Expo push', r'expo-notifications', r'getExpoPushToken|getDevicePushToken'),
    ('Contacts', r'expo-contacts|react-native-contacts', r'expo-contacts|react-native-contacts|CNContactStore'), ('Location', r'expo-location|geolocator', r'expo-location|geolocator|CLLocationManager'), ('Health', r'react-native-health', r'react-native-health|HKHealthStore'),
]
CODE = ('.swift', '.m', '.mm', '.h', '.kt', '.java', '.ts', '.tsx', '.js', '.jsx', '.mjs', '.dart')
DEPS = ('package.json', 'Podfile', 'Podfile.lock', 'Package.resolved', 'Package.swift', 'pubspec.yaml', 'project.pbxproj')
SKIP = {'node_modules', '.git', 'Pods', 'build', 'dist', '.claude', '.cursor', '.agents', '.build', 'DerivedData', '.expo', '.dart_tool', 'privacy', '__tests__', '__e2e__', '__mocks__', 'e2e', 'test', 'tests', 'Tests'}
TEST_FILE = r'\.(?:test|spec|stories)\.\w+$|Tests?\.swift$|_test\.dart$'
SENDS = [  # what a line does when it matches; each one needs a row in the inventory or a reason why not
    ('network request', r'(?<![.\w])fetch\s*\(|(?:window|globalThis)\.fetch\s*\(|\baxios\b[.(]|URLSession\b|URLRequest\s*\(|\bAF\.(?:request|upload)|\bhttp\.(?:get|post|put)\s*\(|\bdio\.\w+\s*\(|new WebSocket\(|new XMLHttpRequest'),
    ('database write', r'\.(?:insert|upsert|update)\s*\(\s*[\{\[]|\.(?:addDoc|setDoc|updateDoc)\s*\(|\b(?:addDoc|setDoc|updateDoc)\s*\('),
    ('file upload', r'\.upload\s*\(|\buploadBytes\w*\s*\(|\.putFile\s*\('), ('server function call', r'functions\.invoke\s*\(|httpsCallable\s*\('),
    ('sign-in', r'signInWith\w+\s*\(|\bsignUp\s*\(|createUser\w*\s*\('), ('identity handed to an SDK', r'\bsetUser\s*\(|\bidentify\s*\(|\.logIn\s*\(|setUserId\s*\(|setUserID\s*\(|setExternalUserId'),
    ('event', r'\bcapture\w*\s*\(|\blogEvent\s*\(|\bautocapture\b|\btrack\s*\('), ('push token', r'getExpoPushToken\w*\s*\(|getDevicePushToken\w*\s*\(|didRegisterForRemoteNotifications'),
    ('web view', r'\bWKWebView\b|<WebView\b|WebViewWidget'), ('iCloud', r'\bCKContainer\b|cloudKitDatabase|NSUbiquitousKeyValueStore'),
]
NEVER = r'updateMany|hash\.update'


def walk(root):
    for d, dirs, names in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP and not re.search(r'(?:UI|Unit)?Tests$', x))
        for n in sorted(names):
            yield os.path.relpath(os.path.join(d, n), root), n


def text_of(root, rel):
    with open(os.path.join(root, rel), encoding='utf-8', errors='replace') as f:
        return f.read()


def code_lines(text):
    """Line number and code, with comments blanked: a commented-out SDK collects nothing."""
    text = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text, flags=re.S)
    return [(i, re.sub(r'(?<![:"\'\w])//.*$', '', line)) for i, line in enumerate(text.splitlines(), 1)]


def scan(root):
    installed, used, sends = {}, {}, []
    for rel, name in walk(root):
        if name in DEPS:
            for i, line in enumerate(text_of(root, rel).splitlines(), 1):
                for sdk, pkg, _ in SDKS:
                    if re.search(pkg, line, re.I) and not line.lstrip().startswith(('#', '//')):
                        installed.setdefault(sdk, '%s:%d' % (rel, i))
        if name.endswith(CODE) and not re.search(TEST_FILE, name):
            for i, line in code_lines(text_of(root, rel)):
                for sdk, _, pat in SDKS:
                    if re.search(pat, line, re.I):
                        used.setdefault(sdk, '%s:%d' % (rel, i))
                for kind, pat in SENDS:
                    if re.search(pat, line) and not re.search(NEVER, line) and not re.match(r'\s*(?:import|(?:export |public |private |static |async )*(?:func|function))\b', line):
                        sends.append((rel, i, kind, line.strip()[:110]))
                        break
    return {'used': used, 'unused': {k: v for k, v in installed.items() if k not in used}, 'sends': sends}


def pointers(inv):
    for part in ('items', 'local', 'skipped'):
        for row in inv.get(part) or []:
            for ref in row.get('evidence') or []:
                yield part, row, ref


def strings(x):
    if isinstance(x, str):
        return [x]
    return [s for y in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else []) for s in strings(y)]


def check(inv, root):
    bad, seen = [], set()
    for n, it in enumerate(inv.get('items') or [], 1):
        t = it.get('type')
        tag = 'items[%d] %s' % (n, t)
        if t not in TYPES:
            bad.append('%s: not one of Apple\'s data types' % tag)
        elif t in seen:
            bad.append('%s: listed twice; Apple asks once per type, so merge the rows' % tag)
        seen.add(t)
        if not it.get('purposes') or set(it['purposes']) - set(PURPOSES):
            bad.append('%s: purposes must be from %s' % (tag, ', '.join(PURPOSES)))
        for k in ('linked', 'tracking'):
            if not isinstance(it.get(k), bool):
                bad.append('%s: "%s" must be true or false' % (tag, k))
        for k in ('to', 'evidence', 'what'):
            if not it.get(k):
                bad.append('%s: "%s" is empty' % (tag, k))
        if not it.get('own_code') and not it.get('source'):
            bad.append('%s: collected by an SDK, so it needs "source", the vendor page that says so' % tag)
    cited = {}
    for part, row, ref in pointers(inv):
        m = re.match(r'(.+?):(\d+)(?:-(\d+))?$', ref)
        path = os.path.join(root, m.group(1)) if m else ''
        if not m or not os.path.isfile(path):
            bad.append('%s: %s does not exist' % (part, ref))
            continue
        lines, a, b = text_of(root, m.group(1)).splitlines(), int(m.group(2)), int(m.group(3) or m.group(2))
        if b > len(lines) or not ''.join(lines[a - 1:b]).strip():
            bad.append('%s: %s is past the end of the file or blank' % (part, ref))
        elif re.match(r'\s*(//|#(?!import|include)|\*|--)', lines[a - 1]) and a == b:
            bad.append('%s: %s is a comment, not code that runs' % (part, ref))
        cited.setdefault(os.path.normpath(m.group(1)), []).append((a, b))
    found = scan(root)
    for rel, i, kind, line in found['sends']:
        if not any(a - 3 <= i <= b + 3 for a, b in cited.get(os.path.normpath(rel), [])):
            bad.append('not covered: %s:%d %s: %s' % (rel, i, kind, line))
    named = json.dumps(inv, ensure_ascii=False).lower()
    for sdk, where in found['used'].items():
        if sdk.split()[0].lower() not in named and not any(where.rsplit(':', 1)[0] == r.rsplit(':', 1)[0] for _, _, r in pointers(inv)):
            bad.append('not covered: %s is used at %s' % (sdk, where))
    for api, codes in (inv.get('apis') or {}).items():
        if api not in REASONS or not codes or set(codes) - REASONS[api]:
            bad.append('apis.%s: reasons must be from %s' % (api, ', '.join(sorted(REASONS.get(api, ['(unknown API category)'])))))
    for lang, doc in (inv.get('policy') or {}).items():
        body = json.dumps(doc, ensure_ascii=False)
        for name in sorted({c for it in inv.get('items') or [] for c in it.get('to') or []}):
            if name.lower() not in body.lower():
                bad.append('policy.%s: never names %s, which receives data' % (lang, name))
        for word in re.findall(r'TODO|\[[^\]]{2,40}\]|XXX|example\.com', '\n'.join(strings(doc))):
            bad.append('policy.%s: unfinished text %s' % (lang, word))
    return bad


CSS = '''*{box-sizing:border-box}body{margin:0;background:#fff;color:#1d1d1f;font:17px/1.75 -apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans CJK SC","Segoe UI",sans-serif;-webkit-font-smoothing:antialiased;overflow-wrap:anywhere}
main{max-width:720px;margin:0 auto;padding:56px 22px 88px}h1{font-size:34px;line-height:1.25;margin:0 0 6px}h2{font-size:21px;line-height:1.4;margin:40px 0 8px}p{margin:0 0 12px}ul{margin:0 0 12px;padding-left:1.2em}li{margin:4px 0}a{color:#0066cc}.meta{color:#6e6e73;font-size:15px}
@media (prefers-color-scheme:dark){body{background:#161617;color:#f5f5f7}a{color:#2997ff}.meta{color:#a1a1a6}}'''


def rich(s):
    s = html.escape(s)
    s = re.sub(r'(https?://[^\s<>()，。；、）]+[^\s<>()，。；、）.,;:])', r'<a href="\1">\1</a>', s)
    return re.sub(r'(?<![\w/@.])([\w.+-]+@[\w-]+\.[\w.-]*\w)', r'<a href="mailto:\1">\1</a>', s)


def policy_html(inv):
    docs = inv['policy']
    langs = list(docs)
    names = {'zh': '中文', 'en': 'English'}
    out = []
    for lang in langs[1:] + langs[:1]:          # the default language comes last, so :target can hide it without a script
        d = docs[lang]
        body = ['<h1>%s</h1><p class="meta">%s</p>' % (html.escape(d['title']), html.escape(d['updated']))]
        if len(langs) > 1:
            body.insert(0, '<p class="meta">%s</p>' % ' · '.join('<a href="#%s">%s</a>' % (x, names.get(x, x)) if x != lang else names.get(x, x) for x in langs))
        for sec in d['sections']:
            body.append('<h2>%s</h2>' % html.escape(sec['h']))
            for p in sec['p']:
                body.append('<ul>%s</ul>' % ''.join('<li>%s</li>' % rich(x) for x in p) if isinstance(p, list) else '<p>%s</p>' % rich(p))
        out.append('<article id="%s" lang="%s"%s>%s</article>' % (lang, {'zh': 'zh-CN'}.get(lang, lang), ' class="d"' if lang == langs[0] else '', '\n'.join(body)))
    css = CSS + 'article{display:none}article.d,article:target{display:block}article:target~article.d{display:none}'
    return '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>%s</style></head><body><main>\n%s\n</main></body></html>\n' % (
        {'zh': 'zh-CN'}.get(langs[0], langs[0]), html.escape(docs[langs[0]]['title']), css, '\n'.join(out))


def labels_html(inv, lang):
    z = lang == 'zh'
    L = lambda a, b: a if z else b
    items = {i['type']: i for i in inv.get('items') or []}
    e = html.escape
    boxes = [(L('用于追踪你的数据', 'Data Used to Track You'), [i for i in items.values() if i['tracking']]),
             (L('与你关联的数据', 'Data Linked to You'), [i for i in items.values() if i['linked']]),
             (L('未与你关联的数据', 'Data Not Linked to You'), [i for i in items.values() if not i['linked']])]
    cards = ''
    for title, rows in boxes:
        have = {r['type'] for r in rows}
        chips = ''.join('<li>%s</li>' % e(L(gz, ge)) for gz, ge, ts in GROUPS if have & {t[0] for t in ts})
        if chips:
            cards += '<div class="card"><b>%s</b><ul>%s</ul></div>' % (e(title), chips)
    cards = cards or '<div class="card"><b>%s</b><p>%s</p></div>' % (L('未收集数据', 'Data Not Collected'), L('开发者不会从此 App 中收集任何数据。', 'The developer does not collect any data from this app.'))
    rows, n = '', 0
    for gz, ge, ts in GROUPS:
        for key, tz, te in ts:
            it = items.get(key)
            if not it:
                continue
            n += 1
            why = ''.join('<span class="t">%s</span>' % e(PURPOSES[p][0 if z else 1]) for p in it['purposes'])
            src = ' · <a href="%s">%s</a>' % (e(it['source']), L('官方说明', 'vendor page')) if it.get('source') else ''
            rows += ('<section><h3><i>✓</i>%s<small>%s</small></h3><p>%s → %s</p><dl><dt>%s</dt><dd>%s</dd><dt>%s</dt><dd><span class="t%s">%s</span></dd><dt>%s</dt><dd><span class="t%s">%s</span></dd></dl><p class="ev">%s%s</p></section>' % (
                e(tz if z else te), e('%s / %s' % (ge, te) if z else ge), e(it['what']), e(', '.join(it['to'])), L('用途勾选', 'Used for'), why, L('关联到用户身份？', 'Linked to identity?'), ' y' if it['linked'] else '',
                L('是', 'Yes') if it['linked'] else L('否', 'No'), L('用于追踪？', 'Used for tracking?'), ' y' if it['tracking'] else '', L('是', 'Yes') if it['tracking'] else L('否', 'No'), e(' · '.join(it['evidence'])), src))
    first = (L('先选<b>「是，我们会从此 App 中收集数据」</b>，再勾下面 %d 项。没列出的一律不勾。' % n, 'First question, "Do you or your third-party partners collect data from this app?": <b>Yes</b>. Then tick these %d. Leave everything else unticked.' % n) if n else
             L('选<b>「否，我们不会从此 App 中收集数据」</b>，保存，再点发布。后面没有别的问题了。', 'First question, "Do you or your third-party partners collect data from this app?": <b>No</b>. Publish. Done.'))
    local = ''.join('<li>%s<span class="ev">%s</span></li>' % (e(r['what']), e(' · '.join(r['evidence']))) for r in (inv.get('local') or []) + (inv.get('skipped') or []))
    css = CSS + '''main{max-width:860px}.phone{background:#f5f5f7;border-radius:22px;padding:22px;margin:26px 0;display:grid;gap:14px}.card{background:#fff;color:#1d1d1f;border-radius:16px;padding:18px 20px;text-align:center}.card b{font-size:18px}.card p{margin:6px 0 0;color:#6e6e73}.card ul{list-style:none;margin:12px 0 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:6px 14px;text-align:left;font-size:15px}.card li::before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:#0071e3;margin-right:8px;vertical-align:2px}
section{border-top:1px solid #d2d2d7;padding:16px 0}h3{margin:0 0 4px;font-size:20px}h3 i{font-style:normal;color:#fff;background:#0071e3;border-radius:6px;font-size:13px;padding:3px 6px;margin-right:9px;vertical-align:3px}h3 small{font-weight:400;font-size:14px;color:#6e6e73;margin-left:10px}section>p{margin:0}dl{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 8px;margin:8px 0 2px}dt{color:#6e6e73;font-size:14px}dd{margin:0 14px 0 0}.t{display:inline-block;background:#e8e8ed;color:#1d1d1f;border-radius:7px;font-size:14px;line-height:1.5;padding:2px 9px;margin:0 4px 0 0}.y{background:#0071e3;color:#fff}.ev{font:13px/1.6 ui-monospace,Menlo,monospace;color:#6e6e73;margin:4px 0 0}li .ev{display:block}'''
    title = L('%s 的 App 隐私标签填写表', '%s: App Privacy answers') % inv['app']
    return ('<!doctype html>\n<html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>%s</style></head><body><main><h1>%s</h1><p class="meta">%s</p><h2>%s</h2><div class="phone">%s</div><h2>%s</h2><p>%s</p>%s%s</main></body></html>\n' % (
        'zh-CN' if z else 'en', e(title), css, e(title), L('自己用的工作单，不用放上网。位置：App Store Connect → 你的 App → App 隐私。', 'A worksheet for you, not for publishing. Where: App Store Connect → your app → App Privacy.'),
        L('填完后，商店页上会这样显示', 'How it will look on your store page'), cards, L('照着填', 'What to click'), first, rows,
        '<h2>%s</h2><ul>%s</ul>' % (L('看着像收集、其实不用勾的', 'Looks like collection, but not ticked'), local) if local else ''))


def manifest(inv):
    own = [{'NSPrivacyCollectedDataType': 'NSPrivacyCollectedDataType' + i['type'], 'NSPrivacyCollectedDataTypeLinked': i['linked'], 'NSPrivacyCollectedDataTypeTracking': i['tracking'],
            'NSPrivacyCollectedDataTypePurposes': ['NSPrivacyCollectedDataTypePurpose' + p for p in i['purposes']]} for i in inv.get('items') or [] if i.get('own_code')]
    return {'NSPrivacyTracking': any(i['tracking'] for i in inv.get('items') or []), 'NSPrivacyTrackingDomains': inv.get('tracking_domains') or [], 'NSPrivacyCollectedDataTypes': own,
            'NSPrivacyAccessedAPITypes': [{'NSPrivacyAccessedAPIType': 'NSPrivacyAccessedAPICategory' + a, 'NSPrivacyAccessedAPITypeReasons': c} for a, c in (inv.get('apis') or {}).items()]}


def main(argv):
    if argv[:1] == ['types']:
        print(*['%s  %s  %s' % (k, v[0], v[1]) for k, v in TYPES.items()], sep='\n')
        return 0
    if len(argv) < 2 or argv[0] not in ('scan', 'check', 'build', 'manifest'):
        print(__doc__)
        return 1
    if argv[0] == 'scan':
        r = scan(argv[1])
        print('SDKs the code uses:', *['  %s  %s' % kv for kv in r['used'].items()] or ['  none'], sep='\n')
        print('In the dependency list, never used in code:', *['  %s  %s' % kv for kv in r['unused'].items()] or ['  none'], sep='\n')
        print('Places data can leave the device (%d):' % len(r['sends']), *['  %s:%d  %s  %s' % s for s in r['sends']] or ['  none'], sep='\n')
        return 0
    if argv[1] == '--extension':
        apis = dict((a.split('=')[0], a.split('=')[1].split(',')) for a in argv[2:] if '=' in a)
        wrong = [a for a in apis if a not in REASONS or set(apis[a]) - REASONS[a]]
        if wrong or not apis:
            print('unknown API or reason:', ', '.join(wrong) or '(none given)')
            return 1
        print(plistlib.dumps(manifest({'apis': apis}), sort_keys=False).decode())
        return 0
    try:
        with open(argv[1], encoding='utf-8') as f:
            inv = json.load(f)
    except (OSError, ValueError) as err:
        print('cannot read %s: %s' % (argv[1], err))
        return 1
    if argv[0] == 'manifest':
        m = manifest(inv)
        print(json.dumps({'privacyManifests': m}, indent=2) if '--expo' in argv else plistlib.dumps(m, sort_keys=False).decode())
        return 0
    if len(argv) < 3:
        print(__doc__)
        return 1
    bad = check(inv, argv[2])
    for b in bad:
        print('✗', b)
    print('%d problems' % len(bad) if bad else 'clean: %d data types, every line reference exists, nothing the scan found is missing' % len(inv.get('items') or []))
    if bad or argv[0] == 'check':
        return 2 if bad else 0
    if not inv.get('policy'):
        print('no "policy" in the inventory yet')
        return 2
    out = os.path.join(argv[2], 'privacy')
    os.makedirs(out, exist_ok=True)
    for name, page in (('privacy-policy.html', policy_html(inv)), ('app-store-labels.html', labels_html(inv, list(inv['policy'])[0]))):
        with open(os.path.join(out, name), 'w', encoding='utf-8') as f:
            f.write(page)
        print('wrote', os.path.join(out, name))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
