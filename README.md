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
pip install "jmpdsk[remote] @ git+https://github.com/CauldronDevelopmentLLC/jmpdsk"
```

Needs Python 3.11 or later, and Node.js with npm to build the web app.
`[remote]` adds the Claude Agent SDK for `--remote`; leave it out
otherwise. Install where Claude Code finds `jmpdsk` on its `PATH` (e.g.
`pipx install` instead of `pip install`): its hooks run `jmpdsk hook`.

From a clone, `bin/jmpdsk` runs the tree; build the app first with
`cd app && npm install && npm run build`.

## Run

```sh
jmpdsk serve [workspace.json] [--remote] [--port N]
```

It prints the URL to open, with the access token, and the certificate's
fingerprint (see Security). The default workspace is
`~/projects/jmpdsk.json`. The port is `--port`, else the workspace's `port`,
else 8253. `jmpdsk --help` lists all options.

## Workspace file

```json
{"title": "My workspace", "projects": "~/projects",
 "docs": ["myproject/docs", "otherproject/design"],
 "progress": "myproject/docs/progress.json", "port": 8253}
```

- `title`: shown in the app.
- `projects`: the base folder. The other paths are relative to it. Its
  subfolders are the directories offered for new sessions.
- `docs`: doc folders. Each one is served at its own path, e.g.
  `/myproject/docs/plan.html`. HTML files in subfolders are included.
- `progress`: the one progress file, also served at `/_/progress.json`.
- `modules`: agent modules and their settings (see Modules). Adding or
  removing one needs a restart; settings apply at once.
- `port`: needs a restart. All other edits apply at once.

## Claude Code settings

Add to `~/.claude/settings.json`. If jmpdsk runs on another port, set
`JMPDSK_PORT` (or `JMPDSK_URL`, e.g. `http://localhost:8253` with `--http`)
for `jmpdsk hook`, `jmpdsk status` and `jmpdsk statusline`.

```json
{
  "hooks": {
    "SessionStart":       [{"hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 2}]}],
    "SessionEnd":         [{"hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 2}]}],
    "SubagentStart":      [{"hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 2}]}],
    "SubagentStop":       [{"hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 2}]}],
    "PreToolUse":         [{"hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 2}]}],
    "PostToolUse":        [{"hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 2}]}],
    "PostToolUseFailure": [{"hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 2}]}],
    "Stop":               [{"hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 2}]}],
    "Notification":       [{"matcher": "permission_prompt", "hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 2}]}],
    "PermissionRequest":  [{"hooks": [{"type": "command", "command": "jmpdsk hook", "timeout": 3600}]}]
  },
  "statusLine": {"type": "command", "command": "jmpdsk statusline"}
}
```

The hooks report sessions, agents and tool calls. The status line command
reports the context size and plan usage and prints a short line in the CLI.
All send the token from `~/.config/jmpdsk/token` and fail silently when
jmpdsk is not running. A hook gives up after 1 second and never blocks a
tool call, except PermissionRequest: a tool approval or question waits in
the app until you answer it there, for up to an hour (its `timeout`). When
jmpdsk is not running, or the hour passes, Claude Code asks its own way.
The Notification hook shows a prompt jmpdsk cannot answer (e.g. a sandbox
network request) as waiting in its terminal.

## Modules

Agents come from modules. Today there is one: Claude Code (`claude`), on by
default. With more than one, the tree groups sessions by module.

### Accounts and login

Each session jmpdsk starts (`--remote`) runs on an account of its own;
sessions on different accounts run side by side:

- `subscription`: your Claude login (the CLI's, in `~/.claude`).
- `api`: a Claude API key, billed per token.
- `openrouter`: an OpenRouter key, billed per token.

Pick it in the New session dialog and, per session, in its settings (the
model · effort · account button). The default is the subscription when
logged in, else the first key. Switching restarts the session's Claude
process, which ends its background agents and timers. Sessions started
elsewhere (VS Code, a terminal) keep their own login.

Agents can start sessions too, on any account, when you ask them to:
`jmpdsk session new` (see AGENTS.md). One on another account than its
parent's waits for your approval.

Name the keys in the workspace file, one way each:

```json
"modules": {"claude": {"api_key_env": "ANTHROPIC_API_KEY",
                       "openrouter_key_file": "~/.config/jmpdsk/openrouter-key"}}
```

- `api_key_env`, `openrouter_key_env`: a variable in jmpdsk's environment.
- `api_key_file`, `openrouter_key_file`: a file holding only the key. Make
  it `chmod 600`.
- `api_key`, `openrouter_key`: the key itself. Then the workspace file holds
  a secret: make it `chmod 600` and keep it out of git. Prefer the others.

OpenRouter sessions follow OpenRouter's Claude Code setup: the model
aliases (opus, sonnet, haiku) map to its `~anthropic/claude-*-latest`
models; "Other…" takes any OpenRouter id, e.g.
`anthropic/claude-opus-5.5[1m]`.

**Login**: the header shows the Claude login (`Claude Code: you@… ·
subscription` or `Not logged in`). **Log in** runs `claude auth login` on
the server: open the sign-in page it gives, sign in, and paste the code the
page shows. An unfinished login ends after 10 minutes. **Log out** runs
`claude auth logout`. With a login the header shows the plan limit bars;
with a key, token totals too.

## Using the app

- **Header**: the Claude login, plan usage (5 hour and 7 day limits, token
  totals), Waiting on you, the notifications bell, timers, and the tab group
  switch.
- **Waiting on you (N)**: every tool approval and question of every session
  and agent. Allow or Deny (with a reason) approvals in the list; questions
  open their log. An alert icon marks the agent and its session in the
  tree, its log shows the request inline, and the page title counts them.
  The bell turns on browser notifications while the page is hidden.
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

## Artifacts

Agents publish files, folders and local web servers with `jmpdsk artifact`
(see AGENTS.md). Each one shows under its session in the Agents tree, or
under Artifacts when its session is not listed, and opens in a tab. The x
on its row removes it; the files stay. The list is kept in
`~/.config/jmpdsk/artifacts.json`. Like docs, artifacts run in your browser
with jmpdsk's rights.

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
- API and OpenRouter keys (see Modules) are read fresh for each session and
  passed only to the `claude` processes of sessions on that account. They
  are never logged or shown. No session gets the server's own
  `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` or `ANTHROPIC_BASE_URL`.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). The Lucide icons in
`app/src/icons/lucide/` are under the ISC license in that folder.

# For agents

Agents working in a workspace follow [AGENTS.md](AGENTS.md): status lines,
artifacts, the doc rules. `jmpdsk guide` prints it.

## Agent modules

A new kind of agent (another vendor's CLI) is one new file in
`jmpdsk/modules/`. What it must provide is in API.md, "Modules". The app
shows only the actions a module lists.
