# jmpdsk

jmpdsk is one local web app for a workspace of plan docs and the Claude Code
agents that work on them.

- Serves the HTML docs of several project folders. Pages reload by themselves
  when a file changes and keep their scroll position.
- Draws progress charts and decision lists in every doc from one
  `progress.json`, with shared widgets.
- Shows every Claude Code session, its agents, timers, status lines and
  transcript live, plus plan usage and context size.
- With `--remote`, drives sessions: send, queue, stop, answer questions,
  start new ones, archive.

The HTTP API is in [API.md](API.md).

# For people

## Install

```sh
cd ~/projects/jmpdsk
python3 -m venv .venv && .venv/bin/pip install claude-agent-sdk  # --remote only
cd app && npm install && npm run build
```

The server itself needs only Python 3. Without `app/dist/`, `/` opens the
first doc folder.

## Run

```sh
bin/jmpdsk serve [workspace.json] [--remote] [--port N]
```

It prints the URL to open, with the access token, and the certificate's
fingerprint (see Security). The default workspace is
`~/projects/jmpdsk.json`. The port is `--port`, else the workspace's `port`,
else 8253. `bin/jmpdsk --help` lists all options.

## Workspace file

```json
{"title": "CAMotics", "projects": "~/projects",
 "docs": ["camotics-online/docs", "jmpsaas/design"],
 "progress": "camotics-online/docs/progress.json", "port": 8253}
```

- `title`: shown in the app.
- `projects`: the base folder. The other paths are relative to it. Its
  subfolders are the directories offered for new sessions.
- `docs`: doc folders. Each one is served at its own path, e.g.
  `/camotics-online/docs/plan.html`. HTML files in subfolders are included.
- `progress`: the one progress file, also served at `/_/progress.json`.
- `modules`: agent modules and their settings (see Modules). Adding or
  removing one needs a restart; settings apply at once.
- `port`: needs a restart. All other edits apply at once.

## Claude Code settings

Add to `~/.claude/settings.json`. If jmpdsk runs on another port, set
`JMPDSK_PORT` (or `JMPDSK_URL`, e.g. `http://localhost:8253` with `--http`)
for `bin/hook`, `bin/status` and `bin/statusline`.

```json
{
  "hooks": {
    "SessionStart":       [{"hooks": [{"type": "command", "command": "~/projects/jmpdsk/bin/hook", "timeout": 2}]}],
    "SessionEnd":         [{"hooks": [{"type": "command", "command": "~/projects/jmpdsk/bin/hook", "timeout": 2}]}],
    "SubagentStart":      [{"hooks": [{"type": "command", "command": "~/projects/jmpdsk/bin/hook", "timeout": 2}]}],
    "SubagentStop":       [{"hooks": [{"type": "command", "command": "~/projects/jmpdsk/bin/hook", "timeout": 2}]}],
    "PreToolUse":         [{"hooks": [{"type": "command", "command": "~/projects/jmpdsk/bin/hook", "timeout": 2}]}],
    "PostToolUse":        [{"hooks": [{"type": "command", "command": "~/projects/jmpdsk/bin/hook", "timeout": 2}]}],
    "PostToolUseFailure": [{"hooks": [{"type": "command", "command": "~/projects/jmpdsk/bin/hook", "timeout": 2}]}],
    "Stop":               [{"hooks": [{"type": "command", "command": "~/projects/jmpdsk/bin/hook", "timeout": 2}]}]
  },
  "statusLine": {"type": "command", "command": "~/projects/jmpdsk/bin/statusline"}
}
```

The hooks report sessions, agents and tool calls. The status line command
reports the context size and plan usage and prints a short line in the CLI.
All send the token from `~/.config/jmpdsk/token` and fail silently when
jmpdsk is not running. A hook gives up after 1 second and never blocks a
tool call.

## Modules

Agents come from modules. Today there is one: Claude Code (`claude`), on by
default. With more than one, the tree groups sessions by module.

The Claude module can use a Claude API key instead of your Claude login,
for the sessions jmpdsk starts (`--remote`). Name it in the workspace file:

```json
"modules": {"claude": {"api_key_env": "ANTHROPIC_API_KEY"}}
"modules": {"claude": {"api_key_file": "~/.config/jmpdsk/anthropic-key"}}
```

- `api_key_env`: a variable in jmpdsk's environment.
- `api_key_file`: a file holding only the key. Make it `chmod 600`.
- `api_key`: the key itself. Then the workspace file holds a secret: make
  it `chmod 600` and keep it out of git. Prefer the other two.

With a key, the header shows token totals instead of the plan limit bars,
and jmpdsk stops polling plan limits. Sessions started elsewhere (VS Code,
a terminal) keep their own login. Without a key nothing changes.

## Using the app

- **Header**: plan usage (5 hour and 7 day limits, token totals), timers, and
  the tab group switch.
- **Tree** (left): Agents (sessions with their agents and timers, then
  archived sessions) and Docs (by folder). Click an entry to open it.
- **Tabs**: an entry opens in the active group's current tab. Lock a tab
  to keep it; the next entry then opens in a new tab.
- **Groups**: 1, 2 or 3 tab groups side by side. Drag the dividers to resize.
- **Remote mode** (`--remote`), in a session's tab:
  - **Send**: Enter sends, Shift+Enter is a new line. Up and Down walk past
    prompts. `/` lists the slash commands. Pick model, effort and
    permission mode per message.
  - **Queue**: a message sent while a reply runs goes out when it ends.
  - **Stop**: interrupts the turn. Background agents and timers stay.
  - **Questions**: questions and tool approvals open as a panel to answer or
    decline.
  - **New**: start a session in a project directory with a first prompt.
  - **Archive / Restore**: moves a session to `~/.claude/archive` and back.
  - A session active elsewhere in the last 3 minutes (e.g. in VS Code) asks
    before you send.

## Security

jmpdsk shows your transcripts and, with `--remote`, runs Claude with full
tool access. Only holders of its token get in.

- **The URL**: `jmpdsk serve` prints
  `jmpdsk at https://<host>:<port>/?token=<token> certificate SHA-256 <fp>`.
  Open it once per browser; it signs the browser in with a cookie and drops
  the token from the address bar. `jmpdsk url` prints it again. Keep it
  secret.
- **The fingerprint**: the default certificate is self-signed, so the
  browser warns. Before you accept it, compare its SHA-256 fingerprint (the
  lock icon, certificate details) with the printed one. Equal: it is your
  server.
- **New token**: `jmpdsk token --new` replaces it and signs out every
  browser and script at once. Then open the new `jmpdsk url`. Hooks and
  scripts read the token file each time.
- **Your own certificate**: `--cert cert.pem --key key.pem`, e.g. from
  `mkcert <host>` (trusted on machines with the mkcert CA) or
  `tailscale cert <machine>.<tailnet>.ts.net` with
  `--public-name <machine>.<tailnet>.ts.net`. Then delete the self-signed
  `~/.config/jmpdsk/cert.pem` and `key.pem`, so the scripts trust the
  system CAs.
- **Container**: `jmpdsk serve --host 0.0.0.0 --public-name <name>` listens
  on all addresses for the exposed port. The public name goes into the URL
  and, when it is first made, the self-signed certificate. To remake it for a
  new name, delete `cert.pem` and `key.pem`.
- **Plain HTTP**: `--http` only on a loopback `--host` (`--insecure` allows
  it anywhere; the token then crosses the network in the clear).
- Browsers can only POST from jmpdsk's own pages (the `Origin` check).
- The files live in `~/.config/jmpdsk/` (`$JMPDSK_CONFIG`), readable by
  you only.
- Remote mode runs Claude with the permission mode you pick. The default is
  `bypassPermissions`: Claude runs tools without asking.
- Usage polling reads the Claude login token from
  `~/.claude/.credentials.json` and sends it only to `api.anthropic.com`.
- A Claude API key (see Modules) is read fresh for each session and passed
  only to the `claude` processes jmpdsk starts. It is never logged or
  shown.

# For agents

Follow these rules when you write or update a doc in a workspace doc folder.

## Where docs go

- Put a new doc in any folder listed in the workspace file's `docs`. The app
  and the server pick it up at once. No registration.
- Give each doc a `<title>`. The tree shows it.
- Link other docs by absolute path (`/jmpsaas/design/email.html`) or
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
<div data-progress-chart="cam"></div>   <!-- bar and chart, owner part -->
<div data-progress="cam"></div>         <!-- item table with notes and dates -->
<div data-decisions="/camotics-online/docs/cam-design.html"></div>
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
  {"id": "cam", "title": "2D CAM", "doc": "/camotics-online/docs/cam-design.html",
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
"decisions": {"/camotics-online/docs/cam-design.html": [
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
  "https://localhost:8253/camotics-online/docs/plan.html?noreload&token=$(cat ~/.config/jmpdsk/token)" \
  2>&1 >/dev/null | grep CONSOLE
```

## Status lines

At every step of your work, post one line:

```sh
~/projects/jmpdsk/bin/status "<agent name>" "<one line>"
```

The name is your task description. The agents page shows the last 5 lines.

## Agent modules

A new kind of agent (another vendor's CLI) is one new file in
`server/modules/`. What it must provide is in API.md, "Modules". The app
shows only the actions a module lists.

## Processes

Never kill a process you did not start. That includes the jmpdsk server.
