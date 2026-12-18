#!/usr/bin/env python3
"""README consistency checker for P1.M5.T4.S1 (RESEARCH TOOL, stdlib only, NOT product code).

Reads README.md against the shipped artifacts and a private throwaway tmux server:
  vocabulary   - no design-stage / pre-release wording
  diagnostics  - every `tmux-bind-repeat: ...` quoted in README exists in bind_repeat.tmux / scripts/bind-repeat.sh
  options      - option names match the scripts; Public interface states the real scope
  matrix       - Supported table == pass rows of P1M5T2S1/research/matrix_report.md; rejected list == fail rows
  version floor- README quotes MIN_SUPPORTED; Development names the verified version
  proven claims- the tests that back README claims exist; unproven Try-it claims are marked
  headings     - blueprint order (## License optional: P1.M5.T3.S2 adds it)
  pinned       - recipes PRD.md pins (tests/test_packaging.py ReadmeRecipeTests) + PRD tmux blocks verbatim
  live         - documented commands/flags run on a private server after a real load
  scope        - PRD.md, SPEC.md, bind_repeat.tmux, scripts/, tests/ untouched

Usage: python3 -B plan/001_fdc5bc2c748f/P1M5T4S1/research/readme_consistency_check.py [--report PATH.md]
Exit 0 and README_CONSISTENCY_OK iff no FAIL line. WARN lines are judgment items, not failures."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..'))
PLAN = os.path.join(ROOT, 'plan', '001_fdc5bc2c748f')
REPORT = os.path.join(PLAN, 'P1M5T2S1', 'research', 'matrix_report.md')


def read(p):
    with open(p, encoding='utf-8') as fh:
        return fh.read()


def norm(s):
    return re.sub(r'\s+', ' ', s)


def squash(s):
    return re.sub(r'\s+', '', s)


def blocks(t):
    return re.findall(r'```tmux\n(.*?)```', t, re.S)


def section(text, name):
    m = re.search(r'^## ' + re.escape(name) + r'\n(.*?)(?=^## |\Z)', text, re.S | re.M)
    return m.group(1) if m else ''


readme = read(os.path.join(ROOT, 'README.md'))
prd = read(os.path.join(ROOT, 'PRD.md'))
entry = read(os.path.join(ROOT, 'bind_repeat.tmux'))
adapter = read(os.path.join(ROOT, 'scripts', 'bind-repeat.sh'))
min_supported = re.search(r"MIN_SUPPORTED='([0-9.]+)'", entry).group(1)
code = (entry + adapter).replace('$MIN_SUPPORTED', min_supported).replace('\\$', '$')
code_n, code_sq = norm(code), squash(code)
results = []


def res(level, check, msg):
    results.append((level, check, msg))


# 1 vocabulary ---------------------------------------------------------------------------
STALE = r'design stage|proposed|\bplan/|\.pi/|dotfiles|not an installable|TODO|placeholder|forthcoming|once released|After release'
bad = [(i, l) for i, l in enumerate(readme.splitlines(), 1) if re.search(STALE, l, re.I)]
res('FAIL' if bad else 'ok', 'vocabulary',
    'stale or pre-release wording: ' + '; '.join(f'L{n} {l.strip()[:60]!r}' for n, l in bad) if bad else 'no stale wording')

# 2 quoted diagnostics -------------------------------------------------------------------
needles = sorted(set(re.findall(r'`([^`\n]*tmux-bind-repeat: [^`\n]*)`', readme)))
res('ok' if "tmux-bind-repeat: %s" in entry and "tmux-bind-repeat: %s" in adapter else 'FAIL', 'diagnostics',
    'both scripts print the tmux-bind-repeat: prefix through printf (fail/gate_fail) and die')
for needle in needles:  # the prefix is printed by the scripts; only the body is a literal in the source
    body = needle.replace('tmux-bind-repeat: ', '', 1)
    # `…` and <placeholder> are wildcards — and so is the bare `PATH` of 'failed to source PATH: …': the README/test-suite
    # spelling of the script's `$FILE` (bind_repeat.tmux L327; pinned byte-exact by tests/test_registration.py::TroubleshootingTests).
    segs = [s for s in re.split(r'…|<[^>]*>|\bPATH\b(?=:)', body) if len(s.strip()) >= 6]
    missing = [s for s in segs if norm(s) not in code_n and squash(s) not in code_sq]
    if missing:
        res('FAIL', 'diagnostics', f'quoted message has no source in the scripts: {needle!r} missing {missing!r}')
if not any(c == 'diagnostics' and lv == 'FAIL' for lv, c, _ in results):
    res('ok', 'diagnostics', f'{len(needles)} quoted `tmux-bind-repeat:` messages verified against bind_repeat.tmux / scripts/bind-repeat.sh')

# 3 option names and scopes ---------------------------------------------------------------
NAME = r'@(?:_bind_repeat_[a-z]+|bind-repeat-[a-z]+)'
readme_names, code_names = set(re.findall(NAME, readme)), set(re.findall(NAME, code))
for n in sorted(readme_names - code_names):
    res('FAIL', 'options', f'{n} documented in README but absent from the scripts')
for n in sorted(code_names - readme_names):
    res('FAIL', 'options', f'{n} written by the scripts but missing from README')
pub = section(readme, 'Public interface')
for n in sorted(code_names):
    row = next((l for l in pub.splitlines() if re.match(r'(?:\||-) *`' + re.escape(n) + r'`', l)), '')
    want = 'global session' if n == '@bind-repeat-file' else 'server'
    ok = want in row or (row.startswith('- ') and want in pub)
    res('ok' if ok else 'FAIL', 'options', f'{n}: Public interface states {want!r}' if ok else f'{n}: no Public interface row/bullet stating {want!r}')
res('ok' if 'show-options -gv @bind-repeat-file' in code and 'set-option -s "$READY"' in code else 'FAIL', 'options',
    'code scopes agree: @bind-repeat-file read with show-options -gv (global session); @bind-repeat-ready set with set-option -s (server)')

# 4 matrix vs report ----------------------------------------------------------------------
rep = read(REPORT)
rep_date = re.search(r'^- date: (\d{4}-\d{2}-\d{2})', rep, re.M).group(1)
rep_uname = re.search(r'^- uname -srm: (.+)$', rep, re.M).group(1).strip()
report = []  # (version, os, verdict, tests, failures, errors, skipped): every report row naming a tmux version with a verdict word
VERDICT = re.compile(r'(?i)^(pass|ok\b|fail)')
for line in rep.splitlines():
    cells = [c.strip() for c in line.split('|')[1:-1]]
    if len(cells) < 8 or not re.match(r'^(?:tmux )?[0-9][0-9a-z.]*$', cells[0]):
        continue
    vi = next((i for i, c in enumerate(cells) if VERDICT.match(c)), None)
    tail = cells[vi + 1:vi + 5] if vi else []
    if not vi or len(tail) < 4 or not all(re.match(r'^(\d+|-)$', c) for c in tail):  # pass rows record '-' for zero
        continue
    report.append((re.match(r'^(?:tmux )?([0-9][0-9a-z.]*)', cells[0]).group(1), cells[vi - 1],
                   'pass' if re.match(r'(?i)^(pass|ok)', cells[vi]) else 'fail',
                   *(0 if c == '-' else int(c) for c in tail[:3]), tail[3]))
passes = [r for r in report if r[2] == 'pass']
sup = section(readme, 'Supported tmux / OS')
readme_rows = re.findall(r'^\| ([0-9][0-9a-z.]*) \| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|', sup, re.M)
if not passes:
    res('FAIL', 'matrix', 'matrix report has no pass row')
for v, _o, _vd, t, _f, _e, s in passes:
    row = next((r for r in readme_rows if r[0] == v), None)
    if row is None:
        res('FAIL', 'matrix', f'{v} passed the matrix but is not a README table row')
        continue
    probs = []
    if rep_uname not in row[1]:
        probs.append(f'OS {row[1].strip()!r} != {rep_uname!r}')
    if str(t) not in row[2] or '0 skipped' not in row[2]:
        probs.append(f'suite cell {row[2].strip()!r} lacks {t} tests / 0 skipped')
    if s not in ('0', '-') and '0 skipped' in row[2]:
        probs.append(f'report says skipped={s}')
    if row[3].strip() != rep_date:
        probs.append(f'date {row[3].strip()!r} != {rep_date}')
    res('FAIL' if probs else 'ok', 'matrix', f'{v}: README pass row matches the report' if not probs else f'{v}: ' + '; '.join(probs))
for v in [r[0] for r in readme_rows if r[0] not in {p[0] for p in passes}]:
    res('FAIL', 'matrix', f'{v} is a README table row but did not pass the matrix run')
rej = set(re.findall(r'([0-9][0-9a-z.]*) \(FAILED — (\d+) failures, (\d+) errors\)', sup))
rep_fail = {(v, str(f), str(e)) for v, _o, verdict, _t, f, e, _s in report if verdict == 'fail'}
res('ok' if rej == rep_fail else 'FAIL', 'matrix', 'rejected list == report fail rows' if rej == rep_fail
    else f'rejected list {sorted(rej)} != report fail rows {sorted(rep_fail)}')

# 5 version floor -------------------------------------------------------------------------
res('ok' if f'need >= {min_supported}' in readme else 'FAIL', 'version floor',
    f'README quotes the gate message with the real MIN_SUPPORTED ({min_supported})')
intro = readme.split('\n## Installation')[0]
for word in ('TPM', 'run-shell', '@bind-repeat-file'):
    res('ok' if word in intro else 'FAIL', 'overview', f'overview names {word!r} (both loading recipes and the file option)')
dev = section(readme, 'Development')
res('ok' if 'shellcheck' in dev else 'FAIL', 'version floor', 'Development names shellcheck as a suite prerequisite (tests/test_release.py fails the gate without it)')
res('ok' if '3.8a' in dev else 'FAIL', 'version floor', 'Development names tmux 3.8a as the verified suite target' if '3.8a' in dev
    else 'Development section does not name tmux 3.8a')
for i, l in enumerate(readme.splitlines(), 1):
    if re.search(r'3\.8\+|tmux 3\.8 or newer', l) and '3.8a' not in l and 'FAILED' not in l:
        res('WARN', 'version floor', f'L{i} states the floor without the verified version nearby: {l.strip()[:80]!r}')

# 6 proven claims -------------------------------------------------------------------------
TESTS = [('tests/test_input.py', 'test_try_it_three_adjustments_not_four_then_direction_and_step_changes'),
         ('tests/test_input.py', 'test_prefix_a_b_d_a_then_prefix_d_entry_once_member_repeat_nonmember_delivered_once'),
         ('tests/test_input.py', 'test_same_script_with_a_user_owned_root_leader_and_prefix_none'),
         ('tests/test_input.py', 'test_native_prefix_during_a_group_does_not_re_enter'),
         ('tests/test_input.py', 'test_root_leader_during_a_group_re_enters'),
         ('tests/test_input.py', 'test_read_only_client_shows_the_error_and_recovers_on_the_next_key'),
         ('tests/test_input.py', 'test_table_name_reaches_the_status_line_on_entry_timeout_and_early_exit'),
         ('tests/test_input.py', 'test_neither_the_load_nor_the_hot_path_writes_an_option'),
         ('tests/test_fixtures.py', 'test_inline_declarations_fail_on_a_fresh_server_and_pass_on_reload')]
for f, t in TESTS:
    res('ok' if f'def {t}(' in read(os.path.join(ROOT, f)) else 'FAIL', 'proven claims', f'{f}::{t}')
try_it = next((l for l in readme.splitlines() if l.startswith('**Try it:**')), '')
if 'M-Up' in try_it and 'untested' not in try_it:
    res('FAIL', 'proven claims', 'Try-it presses prefix + M-Up (layout-repeat) but no real-client test proves layout selection: '
        "mark it 'expected, untested on tmux 3.8a' or drop the sentence")
if 'three adjustments, not four' not in try_it:
    res('WARN', 'proven claims', 'Try-it no longer carries the tested "three adjustments, not four" claim')

# 7 headings ------------------------------------------------------------------------------
heads = re.findall(r'^## (.+)$', readme, re.M)
EXPECT = ['Installation', 'Supported tmux / OS', 'Public interface', 'Declaration rules', 'A different leader',
          'Optional feedback with Tubular', 'Troubleshooting', 'Limitations', 'Reload and upgrade', 'Removal and uninstall',
          'Development', 'License', 'See also']
ok = heads == EXPECT or heads == EXPECT[:11] + EXPECT[12:]
res('ok' if ok else 'FAIL', 'headings', f'{len(heads)} ## headings in blueprint order' if ok else f'heading order {heads}')

# 8 pinned recipes (mirror of tests/test_packaging.py ReadmeRecipeTests) + PRD blocks verbatim
for line in ("set -g @plugin 'dabstractor/tmux-bind-repeat'", 'set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"',
             "run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'", 'source-file ~/.config/tmux/repeat-keys.conf',
             '## Installation', 'Choose **one** file-loading method, not both', 'tmux 3.8'):
    res('ok' if line in readme else 'FAIL', 'pinned recipes', repr(line))
miss = [b[:40] for b in blocks(prd) if b not in readme]
res('ok' if not miss else 'FAIL', 'pinned recipes', 'every PRD tmux block is byte-identical in README' if not miss
    else f'PRD tmux blocks not verbatim in README: {miss}')


# 9 live probe on a private server --------------------------------------------------------
def tm(sock, *args):
    return subprocess.run(['tmux', '-S', sock, *args], capture_output=True, text=True)


def live(level, name, cond, detail=''):
    res('FAIL' if not cond else level, 'live', f'{name}: {detail}')


tmp = tempfile.mkdtemp(prefix='br readme check ')
sock = os.path.join(tmp, 's')
try:
    if tm(sock, '-f', '/dev/null', 'new-session', '-d', '-x', '80', '-y', '24', 'cat').returncode:
        res('FAIL', 'live', 'private server did not start')
    else:
        tm(sock, 'run-shell', os.path.join(ROOT, 'bind_repeat.tmux'))
        time.sleep(0.5)
        ready = tm(sock, 'show-options', '-sv', '@bind-repeat-ready')
        live('ok', 'show-options -sv @bind-repeat-ready after the run-shell load', ready.returncode == 0 and ready.stdout.strip() == '1',
             repr(ready.stdout.strip() or ready.stderr.strip()))
        srv, glb = tm(sock, 'show-options', '-s').stdout, tm(sock, 'show-options', '-g').stdout
        live('ok', 'show-options -s lists the ownership records and readiness',
             all(n in srv for n in ('@_bind_repeat_alias', '@_bind_repeat_slot', '@bind-repeat-ready')))
        live('WARN', 'show-options -g does not show server options',
             not any(n in glb for n in ('@_bind_repeat', '@bind-repeat-ready')), 'README must point at -s/-sv for these')
        live('ok', 'show-options -s command-alias shows exactly one bind-repeat entry',
             tm(sock, 'show-options', '-s', 'command-alias').stdout.count('bind-repeat=') == 1)
        slot = tm(sock, 'show-options', '-sv', '@_bind_repeat_slot').stdout.strip()
        live('WARN', 'README "fresh server first free slot is 6" claim', slot == '6', f'slot here is {slot!r}')
        for cmd in (['show-options', '-v', 'repeat-time'], ['show-options', '-v', 'initial-repeat-time'], ['list-keys', '-T', 'prefix', 'Left'],
                    ['unbind-key', '-q', '-T', 'resize-repeat', 'Nope'], ['set-option', '-su', '@no_such_br_option'], ['set-option', '-gu', '@bind-repeat-file'],
                    ['run-shell', '-b', 'true']):
            r = tm(sock, *cmd)
            live('ok', 'tmux ' + ' '.join(cmd), r.returncode == 0, f'rc={r.returncode} {r.stderr.strip()[:70]}')
        r = tm(sock, 'unbind-key', '-T', 'no-such-table-br', 'Nope')
        live('ok', 'tmux unbind-key -T <missing table> <KEY> (no -q) answers with an error', r.returncode != 0, f'rc={r.returncode}')
        decl = os.path.join(tmp, 'repeat-keys.conf')
        blk = next(b for b in blocks(readme) if 'bind-repeat M-Up' in b)
        with open(decl, 'w', encoding='utf-8') as fh:
            fh.write(''.join(l + '\n' for l in blk.splitlines() if l.startswith('bind-repeat ')))
        src = tm(sock, 'source-file', decl)
        live('ok', 'source-file of the README declarations block on the loaded server', src.returncode == 0 and not src.stderr.strip(), src.stderr.strip()[:80])
        k, g = tm(sock, 'list-keys', '-T', 'prefix', 'Left').stdout, tm(sock, 'list-keys', '-T', 'resize-repeat', 'Left').stdout
        live('ok', 'list-keys -T prefix Left shows the documented dispatcher',
             all(s in k for s in ('switch-client -T resize-repeat', 'send-keys -K', 'refresh-client')), k.strip()[:90])
        live('ok', 'list-keys -T resize-repeat Left shows the command', 'resize-pane -L 2' in g, g.strip()[:90])
        env = {k: v for k, v in os.environ.items() if k != 'TMUX'}
        out = subprocess.run(['sh', os.path.join(ROOT, 'bind_repeat.tmux')], env=env, capture_output=True, text=True)
        live('ok', 'entry point outside a server prints the README-quoted message, rc 1',
             out.returncode == 1 and out.stderr.strip() in readme, out.stderr.strip()[:90])
finally:
    tm(sock, 'kill-server')
    shutil.rmtree(tmp, ignore_errors=True)
dr = subprocess.run([sys.executable, '-B', os.path.join(ROOT, 'tests', 'run_matrix.py'), '--dry-run'], cwd=ROOT, capture_output=True, text=True)
res('ok' if dr.returncode == 0 else 'FAIL', 'live', 'python3 -B tests/run_matrix.py --dry-run')

# 10 scope --------------------------------------------------------------------------------
st = subprocess.run(['git', 'status', '--porcelain', '--', 'PRD.md', 'SPEC.md', 'bind_repeat.tmux', 'scripts', 'tests'],
                    cwd=ROOT, capture_output=True, text=True).stdout.strip()
res('ok' if not st else 'FAIL', 'scope', 'PRD.md, SPEC.md, bind_repeat.tmux, scripts/, tests/ are unmodified' if not st
    else 'product or spec files modified: ' + st.replace('\n', '; '))

# report ----------------------------------------------------------------------------------
for level, check, msg in results:
    print(f'{level:4} {check:15} {msg}')
fails = [r for r in results if r[0] == 'FAIL']
warns = [r for r in results if r[0] == 'WARN']
verdict = (f'README_CONSISTENCY_OK ({len(results) - len(fails) - len(warns)} ok, {len(warns)} warn)' if not fails
           else f'README_CONSISTENCY_FAIL ({len(fails)} fail, {len(warns)} warn)')
print(verdict)
if '--report' in sys.argv:
    path = sys.argv[sys.argv.index('--report') + 1]
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write('# README consistency findings — P1.M5.T4.S1 research run\n\n'
                 f'Verdict: `{verdict}`\n\n| Level | Check | Finding |\n| --- | --- | --- |\n'
                 + ''.join(f'| {l} | {c} | {m.replace("|", "\\|")} |\n' for l, c, m in results))
sys.exit(1 if fails else 0)
