#!/usr/bin/env python3
"""Print Apple's own App Review text, verbatim, as it reads today. Standard library only, read-only, no login.

  python3 apple-guideline.py 5.1.1 4.3          clauses of the App Review Guidelines, with date and link
  python3 apple-guideline.py --page appeal      an App Review Help page: appeal, reply, account-deletion,
                                                copycat, purpose-strings, screenshots, bug-fix
Exit codes: 0 all printed, 1 Apple's page could not be read, 2 no such clause or page.
"""
import html
import re
import sys
import urllib.request

GUIDELINES = 'https://developer.apple.com/app-store/review/guidelines/'
HELP = 'https://developer.apple.com/help/app-review/'
PAGES = {
    'appeal': 'after-submitting-for-review/appeal-to-the-app-review-board',
    'reply': 'after-submitting-for-review/contact-app-review',
    'bug-fix': 'after-submitting-for-review/bug-fix-submissions',
    'account-deletion': 'guideline-reference/5-1-1-account-deletion',
    'purpose-strings': 'guideline-reference/5-1-1-purpose-strings',
    'screenshots': 'guideline-reference/2-3-3-screenshots',
    'copycat': 'guideline-reference/4-1-prevent-copycat-rejection',
}


def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'en-US'})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode('utf-8', 'replace')


def to_text(page):
    page = re.sub(r'<(script|style|svg)\b.*?</\1>|<!--.*?-->', '', page, flags=re.S)
    page = re.sub(r'\s+', ' ', page)
    page = re.sub(r'</(p|li|h\d|div|ul|ol)>|<br ?/?>|<li\b[^>]*>', '\n', page)
    page = html.unescape(re.sub(r'<[^>]+>', '', page)).replace('\xa0', ' ')
    return [line for line in (re.sub(r' +', ' ', x).strip() for x in page.split('\n')) if line]


def updated(page):
    found = re.search(r'Last Updated:\s*([A-Z][a-z]+ \d{1,2}, \d{4})', ' '.join(to_text(page)))
    return found.group(1) if found else 'date not shown'


def clause(page, number):
    """The text from the anchor of `number` to the next clause that is not one of its children."""
    anchors = [(m.start(), m.group(1)) for m in re.finditer(r'<[a-z0-9]+\b[^>]*\bid="(\d(?:\.\d+)*)"', page)]
    for i, (start, name) in enumerate(anchors):
        if name == number:
            end = next((s for s, n in anchors[i + 1:] if not n.startswith(number + '.')), None)
            if end is None:
                end = page.find('After You Submit', start)
            return to_text(page[start:end])
    return []


def help_page(page):
    lines = to_text(page)
    last = max((i for i, x in enumerate(lines) if x.startswith('Filter')), default=-1)
    lines = lines[last + 1:]
    end = next((i for i, x in enumerate(lines) if x.startswith(('Related', 'Submit your'))), len(lines))
    return lines[:end]


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0 if argv else 2
    try:
        if argv[0] == '--page':
            missing = [n for n in argv[1:] if n not in PAGES]
            if missing or not argv[1:]:
                print('No such page: %s. Pages: %s' % (' '.join(missing) or '-', ', '.join(PAGES)), file=sys.stderr)
                return 2
            for name in argv[1:]:
                print('== %s\n%s\n' % (HELP + PAGES[name], '\n'.join(help_page(fetch(HELP + PAGES[name])))))
            return 0
        page, status = fetch(GUIDELINES), 0
        print('App Review Guidelines, last updated by Apple: %s' % updated(page))
        for raw in argv:
            number = re.match(r'\d(?:\.\d+)*', raw)           # 5.1.1(v) and 4.3(b) print the whole parent clause
            lines = clause(page, number.group(0)) if number else []
            if not lines:
                print('\n== %s: not in the current guidelines' % raw)
                status = 2
                continue
            print('\n== %s  %s#%s\n%s' % (raw, GUIDELINES, number.group(0), '\n'.join(lines)))
        return status
    except OSError as error:
        print("Could not read Apple's page: %s" % error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
