# jmpdsk agent guide

What an agent working in a jmpdsk workspace must know.
`~/projects/jmpdsk/bin/jmpdsk guide` prints this file. The commands reach
jmpdsk at `$JMPDSK_URL` (set in the sessions and terminals jmpdsk starts),
else the URL in `~/.config/jmpdsk/url` (the server started last), else
`https://localhost:8253`.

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
jmpdsk artifact archive|restore|remove <id>
```

- `add` and `proxy` print the id and the URL, `/_a/<id>/`.
- `open` (or `--open`) shows the artifact in the rightmost pane of each open
  jmpdsk window. Use it when a result is ready for the owner to review, not
  on every edit.
- `add` registers the path; it does not copy it. Edits show at once and an
  open tab reloads. A folder serves its `index.html`, else a file list. A
  `.md` file renders like a doc. The same path again updates the title
  (and restores it if archived).
- Add small folders (built output, not a source tree): jmpdsk watches
  every file in them.
- `proxy` serves the web server you started on `127.0.0.1:<port>`, at
  `/_a/<name>/`. Its pages must use relative URLs, or serve under
  `/_a/<name>/` themselves (then `--path /_a/<name>/`). Redirects are
  rewritten. Streamed responses (SSE) work; WebSockets do not. The same
  name again replaces it, e.g. after a restart on a new port.
- The session is `$CLAUDE_CODE_SESSION_ID`, which Claude Code sets
  (subagents get their parent's). `--session` overrides it.
- HTML artifacts are sandboxed like docs (see Widgets); proxied servers are
  not. Publish only your own work. Archive what is obsolete: it stays openable in the session's
  Archived group. `remove` unregisters it for good; the files stay.

## Issues

Everything to do is an issue: `CO-12` (repo prefix and number), or
`<key>@<project>` (`P1.2@plan-p1`). Project keys are per repo: where a key
is in more than one repo, qualify it with the repo's prefix (`CO/cam`,
`P1.2@CO/plan-p1`).

```sh
jmpdsk issue list [project] [--all] [--label L]...
jmpdsk issue search "<words>"
jmpdsk issue show CO-12               # fields, refs, screenshots, thread
jmpdsk issue new "title" --project P [--label L] [--key K] [--depends CO-3] [--ref R] [--body -]
jmpdsk issue comment CO-12 "text"
jmpdsk issue comment CO-12 --edit <id> "text"   # your own comment; show lists the ids
jmpdsk issue work CO-12                # working on it, from your session
jmpdsk issue review CO-12              # ready for the owner to review
jmpdsk issue set CO-12 [--title T] [--body -] [--priority P] [--label L] [--depends N] [--ref R]
jmpdsk issue project list|new|set ...        # projects: see --help
jmpdsk issue label list|set|delete ...       # a repo's labels: see --help
jmpdsk issue ask CO-12 '{"questions": [...]}' [--wait]
```

- Labels, as on GitHub: `bug`, `feature`, `task`, `decision`, ... per
  repo. `decision` is special: answering its question closes the issue.

- An issue is open or closed (completed, not planned or duplicate). Take
  one with `work`. Comment on what you did. Run `review` when the work is
  finished. Never close: the owner does, after checking. The owner's comment
  on an issue in review sends it back. `list` shows `open/doing` and
  `open/review`.
- When the owner is away, ask in the issue, not in chat. `ask` takes
  AskUserQuestion's input; `--wait` waits and prints the answers.
- An issue left on a page has an anchor and a screenshot. Read the
  screenshot first. Find the file from `file`, else from `components`
  (Vue component names). Confirm the element with `name` (its accessible
  name) and `context` (the nearest heading or label).
- `note` issues come from the note tool: terse by design, the screenshot
  is the context. You may add the details later, in a comment.
- Comment on existing issues. Open new ones only when asked.
- Write an issue for a reader who doesn't know the code. Concise and clear:
  - Title: the problem or the task, in plain words.
  - `**Problem:**` (or `**Task:**`): what is wrong or to do, and who sees
    it. One to three sentences.
  - `**Context:**`: only what a newcomer needs, with file pointers
    (`repo/path:10-20`). Facts checked in the code; say what is unknown rather
    than guess.
  - A decision: a question with options, the recommended first. A task:
    `**Done when:**` in one line.
- Write `CO-12` in text and commit messages, never a bare `#12` for a local
  issue: `#12` is a GitHub issue.
- Point to a file as `repo/path`, lines as `repo/path:10` or
  `repo/path:10-20` (`jmpdsk/jmpdsk/files.py:20-35`): the app links them.

## Approvals

A tool call that needs permission waits until the owner answers in jmpdsk.
Do not retry around it. A denial may carry the owner's reason: follow it.
In bypassPermissions mode jmpdsk approves tool calls itself and logs them.

In an sbx sandbox, `$SBX_HELP` says how to ask the owner for more access.
Read it when you lack access; don't work around the sandbox.

Keep scratch files in a folder of your own (`mktemp -d /tmp/jmpdsk-XXXX`),
never under `~/.claude` or `/tmp/claude-*`.

## Sessions

Start another session only when the owner asks for it.

```sh
jmpdsk account list                  # usable accounts: default, current
jmpdsk session new "<prompt>" [--account A] [--cwd D] [--model M] [--effort E] [--issue CO-12]
jmpdsk session wait <id>             # waits for its turn; prints its last reply
```

- `new` prints the session id. It runs on `--account`, else on yours.
  `--issue` lists it in the issue's thread.
- On another account than yours, the owner approves it first: `new` waits.
  A denial exits with the owner's reason: follow it.

## Processes

Never kill a process you did not start. That includes the jmpdsk server.

# Docs

Follow these rules when you write or update a doc (an HTML page) in a
workspace repo.

## Where docs go

- Docs are just files. Put a new doc anywhere in a repo listed in the
  workspace file's `repos`, usually its `docs/`. Each repo file is served at
  `/<repo>/<path>`. No registration.
- Give each doc a `<title>`.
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
<div data-progress-all></div>           <!-- one row per project of the repo -->
<div data-decisions-all></div>          <!-- open decisions of the repo's docs -->
<nav data-toc></nav>                    <!-- contents, first in <body> -->
```

- Every doc has `<nav data-toc></nav>` first in `<body>` and no contents
  code of its own. It lists the h2 headings, each with its h3s. Children of
  the nav (e.g. filter buttons) stay above the list. `data-toc-skip` on an
  element leaves its headings out.
- Never draw progress with page-specific code. A page script may read
  `await window.PROGRESS` for text only.
- Pages need the server; a `file://` page cannot fetch the JSON.
- Pages are sandboxed: no storage, no jmpdsk API. They load web assets of
  their own repo by relative URL, and `/_/`. The owner is asked about any other
  site, so keep pages self-contained.

## Progress: from the issues only

All status lives in the workspace's issues; the server builds
`/_/progress.json` from them. No count, done/total or item state anywhere
else: not in owner prose, not in a page script, not in a hand-kept
progress.json. Mark progress with `jmpdsk issue work|review
<key>@<project>`. Items are a project's issues with a
key; parts are child issues (`J4/A@<project>`); edges and `when` are
dependencies; decisions are issues labelled `decision` with a ref to their
doc. Project ids are per repo: a doc's `data-progress-chart="cam"` is the
project `cam` in the doc's repo (its URL's first folder), else the only one.
In review shows as done with `"unconfirmed": true` until the owner closes it.
The shape the server builds:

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
  "https://localhost:8253/myproject/docs/plan.html?page&token=$(cat ~/.config/jmpdsk/token)" \
  2>&1 >/dev/null | grep CONSOLE
```
