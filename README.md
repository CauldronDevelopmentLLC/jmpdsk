# jmpdsk

A local web app for working with coding agents across a workspace of repos.

- **Claude Code and OpenRouter agents**: start, drive and watch sessions on a
  Claude subscription, an API key or OpenRouter, side by side.
- **See what agents do**: every session and subagent live, and on the code
  map, which files they are changing.
- **Local issue tracker**: a fast, private to-do list shared by you and your
  agents (see Issues).
- **Local agent artifacts**: agents publish reports, built sites and dev
  servers; each opens in a tab.
- **Files, docs and terminals**: view and edit repo files, live plan docs
  with progress charts, shells that survive restarts.

![jmpdsk: a session asking a question, beside the issue list](docs/screenshot.png)

![The code map beside a terminal](docs/screenshot-map.png)

The HTTP API is in [API.md](API.md).

# For people

## Install

```sh
pip install "jmpdsk @ git+https://github.com/CauldronDevelopmentLLC/jmpdsk"
```

Needs Python 3.11 or later, and Node.js with npm to build the web app.
Install where Claude Code finds `jmpdsk` on its `PATH` (e.g.
`pipx install` instead of `pip install`): its hooks run `jmpdsk hook`.

`bin/build-wheel` builds `dist/jmpdsk-<version>-py3-none-any.whl` with the
app inside, to install elsewhere without Node.js:
`pipx install --force "$(realpath dist/jmpdsk-latest.whl)"`.

From a clone, `bin/jmpdsk` runs the tree; build the app first with
`cd app && npm install && npm run build`.

## Run

```sh
jmpdsk serve [<name>.jmpdsk] [--port N]
```

It prints the URL to open, with the access token, and the certificate's
fingerprint (see Security). The default workspace file is the one
`*.jmpdsk` in the current folder. The port is `--port`, else the workspace's `port`, else
8253. `jmpdsk --help` lists all options.

`jmpdsk restart` (or Restart server in the app) restarts it under a supervisor
like the sbx template's `serve`; without one it just exits (see API.md).

## Workspace file

A JSON file, usually `<name>.jmpdsk` (any name works), in the folder that
holds its repos:

```json
{"title": "My workspace", "port": 8253,
 "repos": {"myproject": {"prefix": "MP", "sites": ["localhost:3000"]},
           "otherproject": {}}}
```

- `title`: shown in the app.
- `repos`: the repos, each a subfolder beside the workspace file, served at
  `/<repo>/<path>` (e.g. `/myproject/docs/plan.html`) and each with its
  issues. `prefix`: of its issue refs (MP-12); default the initials of its
  name in capitals (`other-project` is OP); two repos with one prefix is an
  error. `sites`: the hosts the notes extension files issues from. The
  workspace's folder's subfolders are the directories offered for new
  sessions.
  The Files pane's + adds a folder beside the workspace file as a repo;
  right-click a repo for its settings or to remove it: its folder stays;
  its issues stay, hidden until it's added again, or are deleted for good.
  Right-click a repo in the Issues pane to export or import its issues.
- `agents`: the agents to use and their settings (see Agents). Adding or
  removing one needs a restart; settings apply at once.
- `port`: needs a restart. All other edits apply at once.

The issues live beside the workspace file, in `.jmpdsk/` (`issues.db` and
`shots/`), whatever the file's name: one store per folder, used by one server
at a time. A store from before, in `<name>.issues/`, moves there on start.
To move a repo's issues to another workspace: `jmpdsk issue export <repo> >
file.json`, add the repo there with the same prefix, `jmpdsk issue import
file.json` against that server (or the repo's right-click menu in the app).
Terminals are saved there too, in `terminals.json`; each jmpdsk start
starts them again, in the workspace's folder. A configured one
(right-click its tab, Configure…: name, folder, startup command) starts in
its folder with the command typed in, if the folder is still there.

## Claude Code settings

`jmpdsk serve` adds these to `~/.claude/settings.json` when they are missing.
It keeps your other hooks and an existing `statusLine`.

`jmpdsk hook`, `jmpdsk status`, `jmpdsk statusline` and the other client
commands find the server at `$JMPDSK_URL`, which the server sets in every
session and terminal it starts, else at the URL in `~/.config/jmpdsk/url`,
which the server writes when it starts, else at `https://localhost:8253`.
With two servers running, terminals and sessions started outside jmpdsk
talk to the one started last.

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

## Agents

Today there is one kind of agent: Claude Code (`claude`), on by default.
With more than one, the tree groups sessions by agent.

### Accounts and login

Each session jmpdsk starts runs on an account of its own;
sessions on different accounts run side by side:

- `subscription`: your Claude login (the CLI's, in `~/.claude`).
- `api`: a Claude API key, billed per token.
- `openrouter`: an OpenRouter key, billed per token.

Pick it in the New session dialog and, per session, in its settings (the
model · effort · account button). The default is the subscription when
logged in, else the first key. Switching restarts the session's Claude
process, which ends its background agents and timers. Sessions started
elsewhere (VS Code, a terminal) keep their own login.

Model, effort and permissions are per session too, set the same way. The
New session dialog's choices are the defaults for the next new session.

Agents can start sessions too, on any account, when you ask them to:
`jmpdsk session new` (see AGENTS.md). One on another account than its
parent's waits for your approval.

Name the keys in the workspace file, one way each:

```json
"agents": {"claude": {"api_key_env": "ANTHROPIC_API_KEY",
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
page shows. An unfinished login ends after 10 minutes. When a session
fails to authenticate (e.g. the login ran out), the header shows `Login
expired`: log in again. **Log out** runs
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
- **Tabs**: an entry opens in a new tab of the active group, or focuses its
  tab when already open. Lock a tab (right-click) to keep it: it then closes
  only from its menu.
- **Groups**: 1, 2 or 3 tab groups side by side. Drag the dividers to resize.
- **Map**: the Map button in Files shows every repo's files as a zoomable
  map. Seven views: size, churn, dependencies, coupling, shared (imported
  by many), issues and agents; live agents show as a dot in each. It updates
  as files, commits, issues and agents change. Click a file for its card
  (file, issues, docs, agents; Ctrl+click: a browser tab), double-click to
  open it, click a folder to zoom in; Esc or empty map closes the card.
  Right-click a file or folder to hide it; Shift+drag over siblings to hide
  or group them, and right-click a group's member to hide, rename or ungroup
  it. The Hidden menu shows them again. Saved in the workspace
  (`.jmpdsk/map.json`).
- **Files**: a file opens in view mode, rendered for markdown and HTML. The
  pencil button edits it (Ctrl+S saves). If the file changes on disk while
  you edit, a banner offers to reload it or keep your changes; saving over a
  newer file asks first.
- **Driving a session**, in its tab:
  - **Send**: Enter sends, Shift+Enter is a new line. Up and Down walk past
    prompts. `/` lists the slash commands. Pick model, effort and
    permission mode per message.
  - **Queue**: a message sent while a reply runs goes out when it ends.
  - **Stop**: interrupts the turn. Background agents and timers stay.
  - **Questions**: questions and tool approvals open as a panel to answer or
    decline.
  - **New**: start a session in a project directory; it opens empty, and
    your first message starts it.
  - **Fork** and **Rewind**, on your messages in a session's log: a new
    session from just before that message, with its text in the message
    box to edit and send. Rewind also archives the original. Files stay as
    they are.
  - **Archive / Restore**: moves a session to `~/.claude/archive` and back.
  - **Export / Import**: right-click a session, Export, to download it with
    its subagents and artifacts. Import sessions (Agents pane) adds them
    here, optionally in another folder: paths in them follow, so
    `claude --resume` works.
    From a shell: `jmpdsk session export [--cwd DIR] [ID...] > s.tar.gz`
    (`--cwd`: every session in DIR or below, archived too), then
    `jmpdsk session import s.tar.gz [--cwd NEW]` on the other machine.
  - A session active elsewhere in the last 3 minutes (e.g. in VS Code) asks
    before you send.

## Issues

Why not GitHub or Jira? Those track a team's work in public. jmpdsk's
issues are your own list, shared only with the agents you work with: no
account, no round trip, nothing published. Filing one takes a second, so
nothing you or an agent notices gets dropped, and an issue ref in a message
saves explaining it again. Agents use them from the CLI (`jmpdsk issue`, see
AGENTS.md). They live beside the workspace file (see Workspace file); a
repo's issues can be exported.

## Artifacts

Agents publish files, folders and local web servers with `jmpdsk artifact`
(see AGENTS.md). Each one shows under its session in the Agents tree, or
under Artifacts when its session is not listed, and opens in a tab. The x
on its row removes it; the files stay. The list is kept in
`~/.config/jmpdsk/artifacts.json`. Like docs, artifacts run in your browser
with jmpdsk's rights.

## Security

jmpdsk shows your transcripts and runs Claude with full tool access. Only holders of its token get in.

- **The URL**: `jmpdsk serve` prints
  `jmpdsk at https://<host>:<port>/?token=<token> certificate SHA-256 <fp>`.
  Open it once per browser; it signs the browser in with a cookie and drops
  the token from the address bar. `jmpdsk url` prints it again. Keep it
  secret.
- **The fingerprint**: the default certificate is self-signed, so the
  browser warns. Before you accept it, compare its SHA-256 fingerprint (the
  lock icon, certificate details) with the printed one. Equal: it is your
  server.
- **Trusting the certificate**: some browsers (Brave) show the page after
  the warning but fail the app's requests. The app then shows a banner:
  download the certificate (`/_cert`), import it in
  `brave://certificate-manager/localcerts/usercerts` (Chrome:
  `chrome://`) under Trusted Certificates, reload. Each server has its own
  certificate.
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
  `--http-port N` adds plain HTTP on `127.0.0.1:N` beside HTTPS.
- Browsers can only POST from jmpdsk's own pages (the `Origin` check).
- The files live in `~/.config/jmpdsk/` (`$JMPDSK_CONFIG`), readable by
  you only.
- jmpdsk runs Claude with the permission mode you pick. The default is
  `bypassPermissions`: Claude runs tools without asking.
- Usage polling reads the Claude login token from
  `~/.claude/.credentials.json` and sends it only to `api.anthropic.com`.
- API and OpenRouter keys (see Agents) are read fresh for each session and
  passed only to the `claude` processes of sessions on that account. They
  are never logged or shown. No session gets the server's own
  `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` or `ANTHROPIC_BASE_URL`.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). The Lucide icons in
`app/src/icons/lucide/` are under the ISC license in that folder.

# For agents

Agents working in a workspace follow [AGENTS.md](AGENTS.md): status lines,
artifacts, the doc rules. `jmpdsk guide` prints it.

## New kinds of agent

A new kind of agent (another vendor's CLI) is one new file in
`jmpdsk/agents/`. What it must provide is in API.md, "Agents". The app
shows only the actions an agent lists.
