# jmpdsk agent guide

What an agent working in a jmpdsk workspace must know.
`~/projects/jmpdsk/bin/jmpdsk guide` prints this file. The commands reach
jmpdsk at `$JMPDSK_URL`, else `https://localhost:$JMPDSK_PORT` (8253).

## Status lines

At every step of your work, post one line:

```sh
jmpdsk status "<agent name>" "<one line>"
```

The name is your task description. The agents page shows the last 5 lines.

## Artifacts

Publish what you make for the owner to look at: a report, a built site, a
running dev server. It shows under your session in the Agents tree and
opens in a tab.

```sh
jmpdsk artifact add <file or folder> [--title T] [--open]
jmpdsk artifact proxy <name> <port> [--title T] [--path /base] [--open]
jmpdsk artifact open <id>
jmpdsk artifact list
jmpdsk artifact remove <id>
```

- `add` and `proxy` print the id and the URL, `/_a/<id>/`.
- `open` (or `--open`) shows the artifact in the rightmost pane of each open
  jmpdsk window. Use it when a result is ready for the owner to review, not
  on every edit.
- `add` registers the path; it does not copy it. Edits show at once and an
  open tab reloads. A folder serves its `index.html`, else a file list. A
  `.md` file renders like a doc. The same path again updates the title.
- Add small folders (built output, not a source tree): jmpdsk watches
  every file in them.
- `proxy` serves the web server you started on `127.0.0.1:<port>`, at
  `/_a/<name>/`. Its pages must use relative URLs, or serve under
  `/_a/<name>/` themselves (then `--path /_a/<name>/`). Redirects are
  rewritten. Streamed responses (SSE) work; WebSockets do not. The same
  name again replaces it, e.g. after a restart on a new port.
- The session is `$CLAUDE_CODE_SESSION_ID`, which Claude Code sets
  (subagents get their parent's). `--session` overrides it.
- Artifacts run in the browser with jmpdsk's rights. Publish only your own
  work. Remove what is obsolete.

## Approvals

A tool call that needs permission (e.g. touching `~/.claude`, even in
bypassPermissions mode) waits until the owner answers in jmpdsk. Do not
retry around it. A denial may carry the owner's reason: follow it.

## Sessions

Start another session only when the owner asks for it. jmpdsk must run
with `--remote`.

```sh
jmpdsk account list                  # usable accounts: default, current
jmpdsk session new "<prompt>" [--account A] [--cwd D] [--model M] [--effort E]
jmpdsk session wait <id>             # waits for its turn; prints its last reply
```

- `new` prints the session id. It runs on `--account`, else on yours.
- On another account than yours, the owner approves it first: `new` waits.
  A denial exits with the owner's reason: follow it.

## Processes

Never kill a process you did not start. That includes the jmpdsk server.

# Docs

Follow these rules when you write or update a doc in a workspace doc folder.

## Where docs go

- Put a new doc in any folder listed in the workspace file's `docs`. The app
  and the server pick it up at once. No registration.
- Give each doc a `<title>`. The tree shows it.
- Link other docs by absolute path (`/otherproject/design/email.html`) or
  relative path. Never by claude.ai artifact URL.

## Layout of every doc

Owner part, in this order:

1. **Status**: `<h2>Status</h2>` and `<div class="owner-summary">`, at most
   6 short lines: state, next step, what waits on the owner.
2. **Milestones**: `<div data-progress-chart="<project id>"></div>` per project.
3. **Decisions**: `<div data-decisions="<doc path>"></div>`. Gap lists
   ("what to build next") go here too.

Then `<hr class="agent-divider">` and the agent detail, in this order:

4. **Design**: overview, architecture, data, contracts, diagrams.
5. **Milestone details**: one card per item with `data-item="<id>"`:
   done-when, dependencies, notes. Chart boxes scroll to it.
6. **Risks**.
7. **References**: related docs and research, short.

## Widgets

```html
<link rel="stylesheet" href="/_/widgets.css">
<script src="/_/widgets.js"></script>
<div data-progress-chart="app"></div>   <!-- bar and chart, owner part -->
<div data-progress="app"></div>         <!-- item table with notes and dates -->
<div data-decisions="/myproject/docs/design.html"></div>
<div data-progress-all></div>           <!-- one row per project (front page) -->
<div data-decisions-all></div>          <!-- open decisions of every doc -->
<div data-agents></div>                 <!-- running agents; needs /_/agents.js -->
<nav data-toc></nav>                    <!-- contents, first in <body> -->
```

- Every doc has `<nav data-toc></nav>` first in `<body>` and no contents
  code of its own. It lists the h2 headings, each with its h3s. Children of
  the nav (e.g. filter buttons) stay above the list. `data-toc-skip` on an
  element leaves its headings out.
- Never draw progress with page-specific code. A page script may read
  `await window.PROGRESS` for text only.
- Pages need the server; a `file://` page cannot fetch the JSON.

## Progress: progress.json only

All status lives in the workspace's progress file. No count, done/total or
item state anywhere else: not in owner prose, not in a page script. To mark
progress, edit progress.json only.

```json
{"projects": [
  {"id": "app", "title": "Web app", "doc": "/myproject/docs/design.html",
   "next": "optional one line", "state": "optional: stopped, paused, report, idea",
   "groups": {"P1": "Phase 1"},
   "items": [
     {"id": "R3", "title": "Rotate and scale handles", "state": "todo"},
     {"id": "P1.2", "title": "Login", "state": "done", "date": "2026-11-14", "note": "..."},
     {"id": "J4", "title": "Jobs", "parts": {"J": ["server", "doing"], "A": ["app", "todo"]}}]}],
 "decisions": {...}}
```

- Item `state`: `todo`, `doing`, `done`, `dropped` (not counted).
- An item with `parts` has no `state`; it is computed from the parts.
- Project state is computed from its items unless `state` overrides it.
- `doc` and decision keys are absolute URL paths.
- Item ids match the ids in the doc's detail cards.
- Chart form, from the project's data:
  - `columns: [[key, name, layer]]` or items with `parts`: a grid, one row
    per item, one column per track.
  - `lanes: [[key, name, layer]]`, items with `lane`, `col` (and `label`,
    `opt`, `span: [firstLane, lastLane]`), `edges: [[from, to]]`: swimlanes
    with arrows.
  - Otherwise: lanes by id prefix (`P1.3` → `P1`, `J4` → `J`), named by
    `groups`.
- Layers color boxes: saas, app, worker, cbang, store, ext, sbx (else gray).

## Decisions

In progress.json under `decisions`, keyed by doc path. Never in page HTML.

```json
"decisions": {"/myproject/docs/design.html": [
  {"id": "Q1", "q": "Question?", "state": "open", "text": "context",
   "options": ["A ...", "B ..."], "recommend": "A, because ...", "when": "R3"},
  {"id": "D1", "q": "Area", "state": "settled", "choice": "...",
   "rejected": "option, and why", "date": "2026-11-20"}]}
```

Text may use `backticks` for code.

## Writing

- Owner part: no numbers. The charts show them.
- US spelling. Short, plain sentences, active voice, one idea each.

## Check a page

After each edit, load the page and look for console errors (no output = OK):

```sh
chromium --headless=new --no-sandbox --disable-gpu --enable-logging=stderr \
  --ignore-certificate-errors --virtual-time-budget=5000 --dump-dom \
  "https://localhost:8253/myproject/docs/plan.html?noreload&token=$(cat ~/.config/jmpdsk/token)" \
  2>&1 >/dev/null | grep CONSOLE
```
