#!/usr/bin/env python3
"""Cross-link / heading / spec-drift checker for P1.M5.T4.S2 (RESEARCH TOOL, stdlib only, NOT product code).

Audits README.md, CHANGELOG.md (pipeline-owned) and PRD.md, SPEC.md (human-owned, WARN-only):
  selftest      - slug vectors + a broken fixture (must FAIL) + a clean fixture (must pass)
  headings      - H2 sets of the four docs, fence-comment exclusion, setext guard
  links         - anchors in own-file slugs, relative paths exist, path#anchor hits a heading;
                  links in PRD/SPEC are WARN (human-owned, never edited); http(s) counted, never fetched
  readme→spec   - every README link into PRD.md/SPEC.md that carries an anchor resolves
  refs          - CHANGELOG reference uses have definitions; unused definition → WARN
  prose-xref    - CHANGELOG "(README, <Section>)" names an existing README heading (WARN)
  xdoc-version  - README + CHANGELOG tell the same version story as the matrix report
  drift-quotes  - every quote in research/spec_drift.md is verbatim at the stated line; cited tests exist
  scope         - PRD.md/SPEC.md untouched; outside plan/ only README/CHANGELOG may be modified

Usage: python3 -B plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py [--selftest] [--report PATH.md]
Exit 0 and last line DOCLINK_OK iff no FAIL (--selftest prints DOCLINK_SELFTEST_OK)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..'))
RESEARCH = os.path.join(ROOT, 'plan', '001_fdc5bc2c748f', 'P1M5T4S2', 'research')
DRIFT = os.path.join(RESEARCH, 'spec_drift.md')
MATRIX = os.path.join(ROOT, 'plan', '001_fdc5bc2c748f', 'P1M5T2S1', 'research', 'matrix_report.md')
DOCS = ['README.md', 'CHANGELOG.md', 'PRD.md', 'SPEC.md']
HUMAN_OWNED = {'PRD.md', 'SPEC.md'}
RESULTS = []


def res(level, check, msg):
    RESULTS.append((level, check, msg))


def read(p):
    with open(p, encoding='utf-8') as fh:
        return fh.read()


# ---------- markdown primitives --------------------------------------------------------------------
FENCE = re.compile(r'^\s*(`{3,}|~{3,})')


def strip_fences(text):
    out, fence = [], None
    for line in text.splitlines():
        m = FENCE.match(line)
        if m and fence is None:
            fence = m.group(1)[0]
            out.append('')
            continue
        if m and fence and m.group(1)[0] == fence:
            fence = None
            out.append('')
            continue
        out.append('' if fence else line)
    return '\n'.join(out)


HEADING = re.compile(r'^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$')
SETEXT = re.compile(r'^ {0,3}(=+|-+)\s*$')


def headings(text):
    """Return ([(line_no, level, text)], [setext_line_nos]) computed outside fences."""
    hs, setext = [], []
    for i, line in enumerate(strip_fences(text).splitlines(), 1):
        if SETEXT.match(line):
            setext.append(i)
            continue
        m = HEADING.match(line)
        if m:
            hs.append((i, len(m.group(1)), m.group(2).strip()))
    return hs, setext


def slugify(text):
    s = text.strip().lower()
    s = re.sub(r'[^\w\s-]', '', s)  # \w is Unicode-aware: letters, digits, '_'
    s = re.sub(r'\s', '-', s)
    return s


def slugs(hs):
    """GitHub-style: Nth duplicate heading gets -N (n = 1, 2, …)."""
    seen, out = {}, set()
    for _line, _lvl, text in hs:
        base = slugify(text)
        n = seen.get(base, 0)
        seen[base] = n + 1
        out.add(base if n == 0 else f'{base}-{n}')
    return out


INLINE = re.compile(r'!?\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
DEFINITION = re.compile(r'^ {0,3}\[([^\]]+)\]:\s*(\S+)')
REF_USE = re.compile(r'\[([^\]]+)\]\[([^\]]+)\]')


def classify(dest):
    if dest.startswith('#'):
        return 'anchor'
    if re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:', dest):
        return 'external'
    return 'relative'


def links(text):
    """Return ([(line, text, dest, kind)], defs[label]->dest, [(line, text, label)] ref/shortcut uses)."""
    stripped = strip_fences(text)
    raw = stripped.splitlines()
    defs = {}
    for line in raw:
        dm = DEFINITION.match(line)
        if dm:
            defs[dm.group(1)] = dm.group(2)
    out, uses = [], []
    for i, line in enumerate(raw, 1):
        if DEFINITION.match(line):
            continue  # the definition line is not a use
        for m in INLINE.finditer(line):
            out.append((i, m.group(1), m.group(2), classify(m.group(2))))
        for m in REF_USE.finditer(line):
            uses.append((i, m.group(1), m.group(2)))
        for label in defs:
            for m in re.finditer(r'\[' + re.escape(label) + r'\](?![\[(])', line):
                uses.append((i, '', label))
    return out, defs, uses


def link_problems(root, doc, lks, slugs_by_file):
    """(doc, line, dest, why) for every anchor/relative link that does not resolve."""
    probs = []
    for line, _text, dest, kind in lks:
        if kind == 'anchor':
            if dest[1:] not in slugs_by_file.get(doc, set()):
                probs.append((doc, line, dest, 'anchor not found in ' + doc))
        elif kind == 'relative':
            path, _, anchor = dest.partition('#')
            if not os.path.isfile(os.path.join(root, path)):
                probs.append((doc, line, dest, 'missing file'))
            elif anchor and anchor not in slugs_by_file.get(path, set()):
                probs.append((doc, line, dest, f'anchor not found in {path}'))
    return probs


def collect(root):
    """Per-doc headings/slugs/links + slugs-by-filename for anchor resolution."""
    data, slugs_by_file = {}, {}
    for doc in DOCS:
        full = os.path.join(root, doc)
        if not os.path.isfile(full):
            continue
        text = read(full)
        hs, setext = headings(text)
        lks, defs, uses = links(text)
        data[doc] = {'hs': hs, 'setext': setext, 'lks': lks, 'defs': defs, 'uses': uses, 'sl': slugs(hs)}
        slugs_by_file[doc] = data[doc]['sl']
    return data, slugs_by_file


# ---------- self-test --------------------------------------------------------------------------------
SLUG_VECTORS = [('Supported tmux / OS', 'supported-tmux--os'),
                ('Product boundary — mandatory', 'product-boundary--mandatory'),
                ('1. The problem', '1-the-problem'),
                ('Reload and removal', 'reload-and-removal'),
                ('Standalone implementation checklist', 'standalone-implementation-checklist'),
                # PRP vector typo corrected: '[', ']' and '.' are deleted, so 1.0.0 -> 100 (GitHub-accurate).
                ('[1.0.0] - 2026-12-18', '100---2026-12-18')]

BROKEN_README = '# Fixture\n\n[a](#nope)\n\n```tmux\n# fake\n```\n\n[b](missing.md)\n\n[c](SPEC.md#gone)\n'
CLEAN_README = '# Clean\n\n[x](#clean)\n[y](SPEC.md#real)\n[z](SPEC.md)\n'
FIXTURE_SPEC = '# S\n\n## Real\n'


def run_selftest():
    """True iff the 7 slug vectors pass, the broken fixture yields exactly 3 FAILs (and no 'fake'
    slug) and the clean fixture yields 0."""
    for text, want in SLUG_VECTORS:
        if slugify(text) != want:
            return False, f'slug vector {text!r} -> {slugify(text)!r}, want {want!r}'
    dup = slugs([(0, 2, 'Dup'), (1, 2, 'Dup'), (2, 2, 'Dup')])
    if dup != {'dup', 'dup-1', 'dup-2'}:
        return False, f'duplicate slugs {sorted(dup)}'
    tmp = tempfile.mkdtemp(prefix='doclink selftest ')
    try:
        with open(os.path.join(tmp, 'README.md'), 'w', encoding='utf-8') as fh:
            fh.write(BROKEN_README)
        with open(os.path.join(tmp, 'SPEC.md'), 'w', encoding='utf-8') as fh:
            fh.write(FIXTURE_SPEC)
        data, slugs_by_file = collect(tmp)
        if 'fake' in slugs_by_file['README.md']:
            return False, 'fence comment leaked into the slug set'
        probs = link_problems(tmp, 'README.md', data['README.md']['lks'], slugs_by_file)
        if len(probs) != 3:
            return False, f'broken fixture produced {len(probs)} problems, want exactly 3: {probs}'
        kinds = sorted(p[3] for p in probs)
        if kinds != ['anchor not found in README.md', 'anchor not found in SPEC.md', 'missing file']:
            return False, f'broken fixture problem kinds wrong: {kinds}'
        with open(os.path.join(tmp, 'README.md'), 'w', encoding='utf-8') as fh:
            fh.write(CLEAN_README)
        data, slugs_by_file = collect(tmp)
        if link_problems(tmp, 'README.md', data['README.md']['lks'], slugs_by_file):
            return False, 'clean fixture produced problems'
        return True, '7 slug vectors; broken fixture 3 FAIL; clean fixture 0 FAIL'
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------- repository checks ------------------------------------------------------------------------
H2_EXPECT = {
    'README.md': {'Installation', 'Supported tmux / OS', 'Public interface', 'Declaration rules',
                  'A different leader', 'Optional feedback with Tubular', 'Troubleshooting', 'Limitations',
                  'Reload and upgrade', 'Removal and uninstall', 'Development', 'License', 'See also'},
    'SPEC.md': {'Standalone implementation checklist', 'Architecture', 'Public interface',
                'Registration and parse order', 'The two bindings', 'Input and lifetime model',
                'Reload and removal', 'Diagnostics and operational limits', 'Test and release plan'},
    'PRD.md': {'Product boundary — mandatory', '1. The problem',
               '2. First run, as it should appear in the release README', '3. Required behavior',
               '4. Deliberate boundaries', '5. Optional feedback and troubleshooting',
               '6. Delivery and definition of done'},
}
H_COUNT_EXPECT = {'README.md': 14, 'CHANGELOG.md': 6, 'PRD.md': 9, 'SPEC.md': 11}  # ATX outside fences


def check_repo():
    ok, detail = run_selftest()
    res('ok' if ok else 'FAIL', 'selftest', detail)

    data, slugs_by_file = collect(ROOT)

    for doc in DOCS:
        d = data[doc]
        if d['setext']:
            res('FAIL', 'headings', f"{doc}: setext heading at L{d['setext']}; extend headings()")
        h2 = {t for _l, lvl, t in d['hs'] if lvl == 2}
        probs = []
        if len(d['hs']) != H_COUNT_EXPECT[doc]:
            probs.append(f"{len(d['hs'])} ATX headings outside fences, want {H_COUNT_EXPECT[doc]} (a fence comment may have leaked)")
        if h2 != H2_EXPECT.get(doc, h2):
            probs.append(f"H2 set differs: extra {sorted(h2 - H2_EXPECT[doc])} missing {sorted(H2_EXPECT[doc] - h2)}")
        res('FAIL' if probs else 'ok', 'headings',
            f"{doc}: {len(d['hs'])} ATX headings, {len(h2)} H2, no fence-comment slug" if not probs else f"{doc}: " + '; '.join(probs))

    n_anchor = n_rel = n_ext = n_def = 0
    ext_urls = set()
    for doc in DOCS:
        d = data[doc]
        sev = 'WARN' if doc in HUMAN_OWNED else 'FAIL'
        counts = {'anchor': 0, 'relative': 0, 'external': 0}
        for line, _t, dest, kind in d['lks']:
            if kind == 'external':
                counts['external'] += 1
                ext_urls.add(dest)
                continue
            counts[kind] += 1
        probs = link_problems(ROOT, doc, d['lks'], slugs_by_file)
        for doc_, line, dest, why in probs:
            res(sev, 'links', f'{doc_}:L{line} {dest}: {why}' + (' (human-owned — goes into spec_drift.md, never edited)' if doc_ in HUMAN_OWNED else ''))
        res('FAIL' if probs and doc not in HUMAN_OWNED else 'ok', 'links',
            f"{doc}: {counts['anchor']} anchor + {counts['relative']} relative + {counts['external']} external"
            + ('; all resolve' if not probs else f'; {len(probs)} unresolved (WARN, human-owned)'))
        n_anchor += counts['anchor']
        n_rel += counts['relative']
        n_ext += counts['external']
        n_def += len(d['defs'])
    res('INFO', 'links', f'{len(ext_urls)} unique / {n_ext + n_def} total external URLs counted, not fetched (offline check)')

    rs = [f"SPEC.md#{d.partition('#')[2]} -> {os.path.join(ROOT, 'SPEC.md')}" for _l, _t, d, k in data['README.md']['lks']
          if k == 'relative' and d.startswith(('PRD.md#', 'SPEC.md#'))]
    bad_rs = link_problems(ROOT, 'README.md',
                           [(l, t, d, k) for l, t, d, k in data['README.md']['lks']
                            if k == 'relative' and d.startswith(('PRD.md#', 'SPEC.md#')) and '#' in d],
                           slugs_by_file)
    res('FAIL' if bad_rs else 'ok', 'readme→spec',
        '; '.join(rs) + ' resolves' if not bad_rs else '; '.join(f'{d}: {w}' for _f, _l, d, w in bad_rs))

    ch = data['CHANGELOG.md']
    missing = [(l, lab) for l, _t, lab in ch['uses'] if lab not in ch['defs']]
    unused = [lab for lab in ch['defs'] if all(lab != u for _l, _t, u in ch['uses'])]
    for l, lab in missing:
        res('FAIL', 'refs', f'CHANGELOG.md:L{l} [{lab}] has no definition')
    for lab in unused:
        res('WARN', 'refs', f'CHANGELOG.md definition [{lab}] is never used')
    res('FAIL' if missing else 'ok', 'refs',
        f"{len(ch['uses'])} uses / {len(ch['defs'])} definitions" + ('' if not unused else f'; unused: {unused}'))

    for name in re.findall(r'\(README, ([^)]+)\)', read(os.path.join(ROOT, 'CHANGELOG.md'))):
        res('ok' if name in {t for _l, lvl, t in data['README.md']['hs'] if lvl == 2} else 'WARN',
            'prose-xref', f'"(README, {name})"' + (' names a README heading' if name in H2_EXPECT['README.md'] else ' names no README heading'))

    readme_txt, ch_txt = read(os.path.join(ROOT, 'README.md')), read(os.path.join(ROOT, 'CHANGELOG.md'))
    for doc, txt in (('README', readme_txt), ('CHANGELOG', ch_txt)):
        res('ok' if '3.8a' in txt else 'FAIL', 'xdoc-version', f'{doc} names the verified version 3.8a')
        res('ok' if '3.7 and older are unsupported' not in txt else 'FAIL', 'xdoc-version',
            f'{doc} no longer says "3.7 and older are unsupported"')
        res('ok' if '3.8 and older are unsupported' in txt else 'FAIL', 'xdoc-version',
            f'{doc} says "3.8 and older are unsupported"')
        res('ok' if '263 tests' in txt else 'FAIL', 'xdoc-version', f'{doc} carries the 263-test count')
    m_rej = {m.group(1) for m in re.finditer(r'^\| tmux ([0-9][0-9a-z.]*) \|.*\| fail \|', read(MATRIX), re.M)}
    rej_m = re.search(r'tmux ([0-9][0-9a-z.]*(?:, [0-9][0-9a-z.]*)* and [0-9][0-9a-z.]*) were tested and rejected', ch_txt)
    ch_rej = set(re.split(r', | and ', rej_m.group(1))) if rej_m else set()
    res('ok' if ch_rej == m_rej else 'FAIL', 'xdoc-version',
        f'CHANGELOG rejected versions == matrix fail rows ({", ".join(sorted(m_rej))})' if ch_rej == m_rej
        else f'CHANGELOG rejected {sorted(ch_rej)} != matrix fail rows {sorted(m_rej)}')

    drift_quotes()

    st_spec = subprocess.run(['git', 'status', '--porcelain', '--', 'PRD.md', 'SPEC.md'], cwd=ROOT,
                             capture_output=True, text=True).stdout.strip()
    res('ok' if not st_spec else 'FAIL', 'scope',
        'PRD.md, SPEC.md unmodified' if not st_spec else 'human-owned files modified: ' + st_spec.replace('\n', '; '))
    st_all = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    outside = []
    for line in st_all:
        st, path = line[:2], line[3:]
        if path.startswith('plan/'):
            continue
        outside.append(f'{st.strip() or "?"} {path}')
        if not (st.strip() == 'M' and path in ('README.md', 'CHANGELOG.md')):
            res('FAIL', 'scope', f'unexpected change outside plan/: {line!r}')
    res('ok' if all(l.split(' ', 1)[0] == 'M' and l.split(' ', 1)[1] in ('README.md', 'CHANGELOG.md')
                    for l in outside) else 'FAIL', 'scope',
        'outside plan/: ' + ('; '.join(outside) if outside else 'nothing changed'))
    pycache = [os.path.join(dp, d) for dp, dns, _f in os.walk(os.path.join(ROOT, 'plan')) for d in dns if d == '__pycache__']
    res('WARN' if pycache else 'ok', 'scope',
        'no __pycache__ under plan/ (checker run with -B)' if not pycache else '__pycache__ present: ' + '; '.join(pycache))

    return n_anchor, n_rel, n_ext, n_def


def drift_quotes():
    if not os.path.isfile(DRIFT):
        res('WARN', 'drift-quotes', 'research/spec_drift.md not written yet')
        return
    test_files = {f: read(os.path.join(ROOT, 'tests', f)) for f in os.listdir(os.path.join(ROOT, 'tests'))
                  if f.startswith('test_') and f.endswith('.py')}
    nq, names = 0, []
    bad = False
    for row in read(DRIFT).splitlines():
        if not row.lstrip().startswith('|'):
            continue
        cells = [c.replace('\\|', '|').strip() for c in re.split(r'(?<!\\)\|', row.strip())[1:-1]]
        if len(cells) < 6 or cells[0] == '#' or all(re.fullmatch(r':?-+:?', c) for c in cells):
            continue
        loc, quote_cell = cells[1], cells[2]
        m = re.match(r'`+(.*?)`+$', quote_cell, re.S)
        quote = (m.group(1) if m else quote_cell).strip()
        fname, _, ln = loc.rpartition(':')
        if fname and ln.isdigit():
            target = read(os.path.join(ROOT, fname)).splitlines()
            idx = int(ln) - 1
            if 0 <= idx < len(target) and quote in target[idx]:
                nq += 1
            else:
                bad = True
                res('FAIL', 'drift-quotes', f'{loc}: quote not found verbatim: {quote[:60]!r}')
        else:
            bad = True
            res('FAIL', 'drift-quotes', f'unparseable location {loc!r}')
        for tname in re.findall(r'\btest_[a-z0-9_]+', row):
            names.append(tname)
            if f'{tname}.py' in test_files:
                continue  # a tests/test_<module>.py file citation, not a function name
            if not any(f'def {tname}(' in src for src in test_files.values()):
                bad = True
                res('FAIL', 'drift-quotes', f'cited test has no def in tests/: {tname}')
    res('FAIL' if bad else 'ok', 'drift-quotes',
        f'{nq} quotes verified at their PRD.md/SPEC.md lines; {len(set(names))} cited test names found in tests/'
        if not bad else f'{nq} quotes ok with failures above')


# ---------- main -------------------------------------------------------------------------------------
def main():
    if '--selftest' in sys.argv:
        ok, detail = run_selftest()
        print(f"DOCLINK_SELFTEST_{'OK' if ok else 'FAIL'} — {detail}")
        return 0 if ok else 1

    counts = check_repo()
    fails = [r for r in RESULTS if r[0] == 'FAIL']
    warns = [r for r in RESULTS if r[0] == 'WARN']
    for level, check, msg in RESULTS:
        print(f'{level:4} {check:12} {msg}')
    verdict = (f'DOCLINK_OK ({sum(counts)} links: {counts[0]} anchor, {counts[1]} relative, {counts[2]} external, '
               f'{counts[3]} definitions; {len(RESULTS) - len(fails) - len(warns)} ok, {len(warns)} warn)' if not fails
               else f'DOCLINK_FAIL ({len(fails)} FAIL)')
    print(verdict)
    if '--report' in sys.argv:
        path = sys.argv[sys.argv.index('--report') + 1]
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write('# Cross-link findings — P1.M5.T4.S2 research run\n\n'
                     f'Verdict: `{verdict}`\n\n| Level | Check | Finding |\n| --- | --- | --- |\n'
                     + ''.join(f'| {l} | {c} | {m.replace("|", "\\|")} |\n' for l, c, m in RESULTS))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
