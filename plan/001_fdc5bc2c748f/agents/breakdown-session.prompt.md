# PROJECT INITIATION

**INPUT DOCUMENTATION (PRD):**
# Product requirements · tmux-bind-repeat v1

**Status:** proposed public interface; implementation not shipped. [Technical specification](SPEC.md) · [Overview](README.md)

## Product boundary — mandatory

Build and verify this plugin **before** integrating any real dotfiles. The plugin owns the alias, validation and native two-binding expansion. The consumer owns every key, group name, action, repeat interval, prefix route, conflict resolution and visual choice. Examples illustrate syntax only. No built-in groups, personal presets, special cases for the author's keys, paths, alias slots, editor, other plugins or preferred shell. Do not ship a copy of a consumer profile, even as a default-off preset or required test fixture.

A clean checkout must work offline against stock tmux with synthetic declarations written for these tests. A downstream configuration may later apply its preferences through the same public interface as any other user. If that needs a private option, a patch, or recognition of a particular keymap, the extraction has failed.

## 1. The problem

People use the prefix to say *which operation* they mean. They want several quick nudges, not several prefix chords. Plain `bind -r` in `prefix` works until resizing, moving panes and navigating all share one repeat context. At that point an unrelated repeatable prefix key can run when the user expected normal input. Separate tmux tables solve this, but wiring two bindings for each key by hand is tedious and easy to get subtly wrong.

**Promise:** one line per key. Any key starts its group, only members continue it, and tmux decides when repeating ends. The first press must do useful work exactly once.

### Users and success measures

- **Keyboard user:** start in either direction; change direction or step size without another prefix. Stop by waiting or typing normally. No stuck mode or dropped first character.
- **Dotfile author:** give a group a meaningful name, keep normal root shortcuts and the existing prefix implementation, and place all their repeat bindings in one readable file. Get an actionable error for a bad declaration.
- **Plugin/theme author:** observe real `client_key_table` values. No imitation prefix state, private timing protocol, theme API or plugin ordering contract.
- **Maintainer:** explain the complete runtime behavior with two native `list-keys` entries per declaration. The plugin launches **zero** external commands per keypress and leaves **zero** workers running. A command the user chose, such as `run-shell`, is not plugin overhead.

## 2. First run, as it should appear in the release README

Target tmux 3.8+ on Unix with `/bin/sh`; support for earlier releases must be demonstrated, not inferred. No Python, Bash, TPM or statusline required by the plugin itself.

**TPM:** create the declarations file first. Place these lines before the existing TPM runner. Keep only one runner, in its existing location.

```tmux
set -g @plugin 'dabstractor/tmux-bind-repeat'
set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"
# Later, as usual: run '~/.tmux/plugins/tpm/tpm'
```

After release, install with the user's normal TPM install chord (normally prefix + `I`), then reload the config. The file option is optional; it lets TPM be the last line. Use an absolute path after tmux expands `$HOME`.

**Without TPM:** clone the release into the path below, then load it synchronously. This also shows the explicit-source alternative for users who need precise ordering after other plugins. Choose **one** file-loading method, not both.

```tmux
run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'
source-file ~/.config/tmux/repeat-keys.conf
```

**Declarations file** (trusted tmux configuration, not a shell script):

```tmux
# Small and large steps belong to the same group.
bind-repeat Left  resize-repeat 'resize-pane -L 2'
bind-repeat Right resize-repeat 'resize-pane -R 2'
bind-repeat ,     resize-repeat 'resize-pane -L 8'
bind-repeat .     resize-repeat 'resize-pane -R 8'

# Two commands, one quoted argument. Bare M-n/M-p remain available.
bind-repeat M-n move-repeat 'swap-window -t +1; select-window -t +1'
bind-repeat M-p move-repeat 'swap-window -t -1; select-window -t -1'

# A single tmux command needs no quotes if it has no spaces.
bind-repeat M-Up   layout-repeat previous-layout
bind-repeat M-Down layout-repeat next-layout
```

**Try it:** with two panes side by side, press prefix + Left, then Right, then `.` quickly. Expect three adjustments, not four. Pause beyond both native repeat intervals. The next `.` is normal input. Press prefix + M-Up to start layout selection directly. Timing and decoded keys depend on tmux and the terminal; use `list-keys` and a real client to distinguish binding errors from terminal key translation.

**Why not inline?** tmux expands aliases while parsing, not while executing. Putting the declarations farther down the same file that runs TPM can appear to work on reload and fail on a fresh server. A separate parse is required. No generated shell fragments or delayed startup sleeps.

## 3. Required behavior

| ID | User-visible contract | Release evidence |
| --- | --- | --- |
| BR1 | `bind-repeat KEY TABLE COMMAND` accepts a normal keyboard key, a safe user-owned table name and one nonempty tmux command string. Registering the plugin alone binds nothing. | Cold start via both loading recipes; inspect bindings. |
| BR2 | Every member is a prefix entry point. Switching direction within the group works on the second key. Entry and subsequent presses run exactly once each. | Count events and verify target pane, not only binding text. |
| BR3 | Other groups cannot be reached by a bare key just because they are repeatable. Plain text and root shortcuts retain native nonmember behavior. No global `Any`, Escape, paste or prefix interception. | Real terminal tests with text, root shortcut and a second group. |
| BR4 | Honor native `initial-repeat-time` and `repeat-time`, including zero; never change those options. Do not reset a subsequent table on expiry. | Compare against a hand-written native control group. |
| BR5 | No hardcoded prefix key or prefix setting. Support native prefix and a custom root dispatcher entering `prefix`. Never rewrite the user's leader logic. | Test both; document any native re-entry constraints for each supported version. |
| BR6 | Use the table name verbatim so custom statuslines can style it. No theme required. | Observe live entry, timeout and early exit with no theme. |
| BR7 | Reloading unchanged declarations is idempotent. Updated commands replace old ones. Preserve unrelated aliases, bindings, options and hooks. | Cold start, three reloads, edit and collision fixtures. |
| BR8 | Bad input is local to the offending declaration. Give the offending key/table or file and a remedy. Do not run malformed command text or silently hijack another alias. | Negative fixtures including invalid keys and a pre-existing `bind-repeat`. |
| BR9 | No install-location assumptions, configuration writes, telemetry, network calls, extra dependency manager or persistent process. | Test nondefault path, two servers and process trace. |

## 4. Deliberate boundaries

- `bind-repeat` is a **binding**, not a mode manager. It does not add a launcher key, a forced Escape binding, per-group timers, a help overlay, a keymap preset or a way to keep a mode open indefinitely.
- Users own their named tables. Do not mix unrelated bindings into them. A keyboard key can have only one prefix meaning. An explicit later bind wins just like tmux; avoid declaring the same key in two groups. No attempt to back up and reconstruct someone else's keymap.
- No root-entry option, arbitrary source table, mouse handling, `Any` wildcard or copy-mode integration in v1. No automatic replacement of existing prefix bindings **except the keys the user declares**.
- A command is trusted tmux syntax, not a shell command string. It may itself change tables, switch clients, trigger hooks or block. Such behavior belongs to the command. Do not claim to make repeated destruction safe.
- Native binding lifetime applies: deleting a declaration from a file is not an unbind. See the [cleanup contract](SPEC.md#reload-and-removal). No global table clearing on reload.

## 5. Optional feedback and troubleshooting

For [Tubular](https://github.com/dabstractor/tubular-tmux), register the exact table **before loading Tubular**. Append rather than replacing existing styles. This snippet does not install the binding.

```tmux
set -ag @tubular_tables ' resize-repeat:resize'
set -g @tubular_resize_color '#ffa066'
```

| Symptom | First check |
| --- | --- |
| `unknown command: bind-repeat` on startup only | Separate the file; check the alias with `show-options -s command-alias` and confirm synchronous loading. |
| Prefix does the old thing | Inspect `list-keys -T prefix Left` and `list-keys -T resize-repeat Left`; another config may bind later. Explicitly source the file after that config. |
| First press works but repetition doesn't | Check `show-options -v repeat-time`, `initial-repeat-time`, active table and whether the command switches tables. |
| Normal Meta shortcut fires | Verify the terminal sends the intended key and the first key was prefixed. A different group's root shortcut is supposed to keep working. |
| Group remains after editing | Unbind both old entries explicitly; never clear a shared table. |

## 6. Delivery and definition of done

1. Prove the two-binding expansion and key redispatch against a real client. Set the version floor from evidence. If an advertised ordinary key is swallowed, fix the implementation or narrow the supported behavior before release; do not paper over it with root interceptors.
2. Package the alias, diagnostic path and optional file loading. Verify every BR row with two unrelated synthetic keymaps, including cold starts without TPM or a theme. Do not load or copy any real user's config. Only after these pass may a separate consumer checkout exercise its own profile as a normal end-to-end test.
3. Ship working README recipes, supported tmux/OS matrix, limitations, upgrade and unbind steps, changelog and project license. Remove design-stage banners only with runnable code and passing isolated tests. No dependency on the author's config repository at installation or runtime.


**PRD STRUCTURE INDEX:**
Use these selectors in `prd_selectors` to reference specific sections for each subtask.
Downstream PRP agents will only receive the selected sections, not the full PRD.

```
h1.0 Product requirements · tmux-bind-repeat v1
 h2.0 Product boundary — mandatory
 h2.1 1. The problem
  h3.0 Users and success measures
 h2.2 2. First run, as it should appear in the release README
 h2.3 3. Required behavior
 h2.4 4. Deliberate boundaries
 h2.5 5. Optional feedback and troubleshooting
 h2.6 6. Delivery and definition of done
---
code:4 para:13 list:3 table:2
```

**INSTRUCTIONS:**
1.  **Analyze** the PRD above.
2.  **Spawn** subagents immediately to research the current codebase state and external documentation. validate that the PRD is feasible and identify architectural patterns to follow.
3.  **Store** your high-level research findings in the `plan/001_fdc5bc2c748f/architecture/` directory. This is critical: the downstream PRP agents will rely on this documentation to generate implementation plans.
4.  **Decompose** the project into the JSON Backlog format defined in the System Prompt. Ensure your breakdown is grounded in the reality of the research you just performed.
5.  **Populate `prd_selectors`** for each subtask using selectors from the PRD STRUCTURE INDEX. Reference ALL relevant sections.
6.  **CRITICAL: Write the JSON to `./plan/001_fdc5bc2c748f/tasks.json` (current working directory) using your file writing tools.** Do NOT output the JSON to the conversation. Do NOT search for or modify any existing tasks.json files in other directories. Create a NEW file at `./plan/001_fdc5bc2c748f/tasks.json`. The file MUST exist when you are done.
