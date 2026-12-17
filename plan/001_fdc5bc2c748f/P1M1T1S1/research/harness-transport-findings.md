# Research notes — P1.M1.T1.S1 (Workspace and fail-closed transport)

Codebase is greenfield (docs only; no `tests/`, no framework). Sources read: `SPEC.md` (checklist item 1, "Test and release plan" safety invariant),
`plan/001_fdc5bc2c748f/architecture/{harness_design.md,system_context.md §5–§6,spec_gaps.md,external_deps.md}`.

## Verified on this host (Python 3.14.10, tmux 3.8a, scratch dir under /tmp — repo untouched)

| Check | Result |
| --- | --- |
| `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` from repo root, test module does `import brharness` (sibling file, no `__init__.py`) | works: discover inserts the start dir (`tests/`) at `sys.path[0]` |
| `brharness.py` raising `RuntimeError` at import when tmux is absent from PATH | reported as `ERROR: test_isolation (unittest.loader._FailedTest.test_isolation)` → `FAILED (errors=1)`, exit 1. Not a skip. |
| `__pycache__` after `-B` run | none created |
| `pgrep -x tmux` | sees nothing: tmux retitles its server process (`tmux: server (<socket>)`); count with `pgrep -fc '^tmux: serve[r]'` (bracket trick avoids self-match) |

## Facts taken from the architecture docs (not re-verified)
- `tmux -N -S <missing>` → "error connecting …", spawns nothing (system_context §5). `-N` = "Do not start the server even if the command would normally do so".
- `tmux -N -S <sock>` with NO command is an attach request, not a no-op → `run()` must reject an empty command list.
- Never `kill-server`; teardown is `kill-session` on the owned socket (S2). `run()` refuses `kill-server` outright.
- Harness process itself runs inside the user's live tmux (`TMUX`, `TMUX_PANE` set) → whitelist must be built from scratch, never from `os.environ`.

## stdlib references
- tempfile.mkdtemp — https://docs.python.org/3/library/tempfile.html#tempfile.mkdtemp (0700 dir)
- subprocess.run — https://docs.python.org/3/library/subprocess.html#subprocess.run (`env=` fully replaces the environment; `shell=False` default; `capture_output`, `encoding/errors`, `check`)
- stat.S_ISSOCK — https://docs.python.org/3/library/stat.html#stat.S_ISSOCK
- shutil.which — https://docs.python.org/3/library/shutil.html#shutil.which (PATH lookup, returns None if absent)
- os.path.commonpath — https://docs.python.org/3/library/os.path.html#os.path.commonpath
- unittest discovery — https://docs.python.org/3/library/unittest.html#test-discovery (top-level dir inserted into sys.path)
- unittest.mock.patch — https://docs.python.org/3/library/unittest.mock.html#unittest.mock.patch ; `patch.dict(os.environ, …, clear=True)`
- importlib.reload — https://docs.python.org/3/library/importlib.html#importlib.reload
- tmux(1) client `-N`, `-S` — https://man7.org/linux/man-pages/man1/tmux.1.html
