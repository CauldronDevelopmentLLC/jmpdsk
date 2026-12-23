# jmpdsk

A local web app for working with coding agents across a workspace of repos.
The features of Claude Code, Claude Desktop, VS Code and Zed that matter
for agentic coding, in one place, without the editor-centric baggage. Built
for running many agents at once, seeing what they do and understanding the
code they write.

- **[Use Claude Code and OpenRouter agents](#agents)**
- **[Easily monitor your agents and subagents](#monitoring-agents)**
- **[Map the source code](#code-map)**
- **[Local issue tracker](#issues)**
- **[Local agent artifacts](#artifacts)**
- **[Files, docs and terminals](#files-docs-and-terminals)**
- **[Reduce your typing load](#less-typing)**

![jmpdsk: a session asking a question, beside the issue list](docs/screenshot.png)
*A session asks a question (left); the issue tracker (right).*

![The code map beside a terminal](docs/screenshot-map.png)
*The code map, showing which files agents are changing, beside a terminal.*

The HTTP API is in [API.md](API.md).

## Install

```sh
pipx install "jmpdsk @ git+https://github.com/CauldronDevelopmentLLC/jmpdsk"
```

Needs Python 3.11 or later, and Node.js with npm to build the web app.
Claude Code's hooks run `jmpdsk hook`, so `jmpdsk` must be on its `PATH`;
pipx sees to that.

Without Node.js, `bin/build-wheel` builds a wheel with the app inside:
`pipx install --force "$(realpath dist/jmpdsk-latest.whl)"`. From a clone,
build the app (`cd app && npm install && npm run build`), then run
`bin/jmpdsk`.

## Run

```sh
jmpdsk serve [<name>.jmpdsk] [--port N]
```

It prints the URL to open, with the access token, and the certificate's
fingerprint (see [Security](#security)). The workspace file defaults to the
one `*.jmpdsk` in the current folder (see [Workspace file](#workspace-file)).
The port is `--port`, else the workspace's `port`, else 8253. `jmpdsk --help`
lists all options.

`jmpdsk restart` (or Restart server in the app) restarts it under a
supervisor such as the sbx template's `serve`. Without one it just exits
(see API.md).

## Agents

Claude Code (`claude`) is the one kind of agent today, on by default. With
more than one, the tree groups sessions by agent.

### Accounts

Each session runs on an account of its own, so sessions on different
accounts run side by side:

- `subscription`: your Claude login (the CLI's, in `~/.claude`).
- `api`: a Claude API key, billed per token.
- `openrouter`: an OpenRouter key, billed per token.

Pick account, model, effort and permissions in the New session dialog, or
later in the session's settings (the model · effort · account button). The
default account is the subscription when logged in, else the first key.
Switching account restarts the session's Claude process, which ends its
background agents and timers. Sessions started elsewhere (VS Code, a
terminal) keep their own login.

Agents can start sessions on any account when you ask them to (`jmpdsk
session new`, see AGENTS.md). One on another account than its parent's
waits for your approval.

Name the keys in the workspace file, one way each:

```json
"agents": {"claude": {"api_key_env": "ANTHROPIC_API_KEY",
                       "openrouter_key_file": "~/.config/jmpdsk/openrouter-key"}}
```

Use `*_key_env` for a variable in jmpdsk's environment, or `*_key_file`
for a file holding only the key (`chmod 600`). `api_key` and
`openrouter_key` take the key itself, but then the workspace file holds a
secret: make it `chmod 600` and keep it out of git.

OpenRouter sessions follow OpenRouter's Claude Code setup. The model
aliases (opus, sonnet, haiku) map to its `~anthropic/claude-*-latest`
models. "Other…" takes any OpenRouter id, e.g.
`anthropic/claude-opus-5.5[1m]`.

### Login

The header shows the Claude login (`Claude Code: you@… · subscription` or
`Not logged in`) and the plan limit bars; with a key, token totals too.
**Log in** runs `claude auth login` on the server: open the sign-in page it
gives, sign in, and paste the code the page shows. An unfinished login ends
after 10 minutes. **Login expired** means a session failed to authenticate:
log in again. **Log out** runs `claude auth logout`.

## Using the app

The header shows the login, plan usage, Waiting on you, notifications,
timers and the tab group switch. The side panel on the left has Agents,
Files, Issues and Terminals; click an entry to open it in a tab, or focus
its tab if already open. Right-click a tab to lock it. Up to three tab
groups sit side by side; drag the dividers to resize.

### Driving a session

Enter sends, Shift+Enter is a new line, Up and Down walk past prompts, and
`/` lists the slash commands. Model, effort and permission mode can change
per message. A message sent while a reply runs is queued. **Stop**
interrupts the turn; background agents and timers keep going. Questions and
tool approvals open as a panel to answer.

Macro buttons under the message box send a message you use often, such as
"Commit". Add them in the settings, the cog at the top right; drag to reorder.

**New** starts a session in a project directory; your first message starts
it. **Fork** and **Rewind**, on your messages in the log, start a new
session from just before that message, with its text ready to edit.
Rewind also archives the original. Files stay as they are. **Archive**
moves a session to `~/.claude/archive`. A session used elsewhere (e.g. in
VS Code) in the last 3 minutes asks before you send.

**Export** (right-click a session) downloads it with its subagents and
artifacts; **Import sessions** (Agents pane) adds them, optionally in
another folder. Paths follow, so `claude --resume` works. From a shell:

```sh
jmpdsk session export [--cwd DIR] [ID...] > s.tar.gz
jmpdsk session import s.tar.gz [--cwd NEW]  # on the other machine
```

## Monitoring agents

The Agents tree shows every session with its subagents and timers, live:
working, waiting on you, finished or stopped. Logs stream as sessions run,
and the map's agents view shows which files each agent is changing.

**Waiting on you (N)**, in the header, lists every tool approval and
question of every session and agent. Allow or Deny (with a reason)
approvals right there; questions open their log. An alert icon marks the
agent and its session in the tree, and the page title counts them. The bell
turns on browser notifications while the page is hidden.

## Code map

The Map button in Files shows every repo's files as a zoomable map. It
updates as files, commits, issues and agents change.

Seven views: size, churn, dependencies, coupling, shared (imported by
many), issues and agents. Live agents show as a dot in each.

Click a file for its card (Ctrl+click: a browser tab), double-click to open
it, click a folder to zoom in. Right-click a file or folder to hide it, or
Shift+drag over siblings to hide or group them; the Hidden menu brings them
back. The layout is saved in `.jmpdsk/map.json`.

## Files, docs and terminals

**Files** open in view mode, rendered for markdown and HTML. The pencil
edits, Ctrl+S saves, and View goes back, asking first if there are unsaved
changes. If the file changes on disk while you edit, a banner offers to
reload it or keep yours. To open a file outside the repos, right-click the
tab bar and choose Open file….

**Docs** are the HTML and markdown files in a repo. Plan docs show live
progress charts and open decisions, built from the issues (see AGENTS.md).

**Terminals**: the Terminals pane's + opens a shell in a tab. Every
terminal is saved and starts again with jmpdsk. Configure one (right-click
its tab) with a name, folder and startup command.

## Issues

Why not GitHub or Jira? Those track a team's work in public. jmpdsk's
issues are your own list, shared only with the agents you work with.

No account, no round trip, nothing published. Filing one takes a second,
so nothing you or an agent notices gets dropped, and an issue ref saves
explaining it again (see [Less typing](#less-typing)). Agents use them from
the CLI (`jmpdsk issue`, see AGENTS.md).

## Artifacts

Agents publish files, folders and local web servers with `jmpdsk artifact`
(see AGENTS.md). Each shows under its session in the Agents tree and opens
in a tab. The x on its row removes it; the files stay. HTML
artifacts are [sandboxed](#html-pages).

## Less typing

Much of what you type to an agent is context: which issue, which file and
lines, what the page looked like, what the agent was doing. jmpdsk lets you
point instead.

An issue ref like `JD-12` stands for the issue's whole thread, refs and
screenshots. A file's copy button gives `repo/path:10-20`, and both open
with a click in a session's log. The browser extension files an issue from
any page of your site, with a screenshot and the element it points at (see
`extension/README.md`). The map and the board (in the Issues pane) show
which files and issues each agent is working on, so you can answer it
without asking first.

## Workspace file

A JSON file, usually `<name>.jmpdsk` (any name works), in the folder that
holds its repos:

```json
{"title": "My workspace", "port": 8253,
 "repos": {"myproject": {"prefix": "MP", "sites": ["localhost:3000"]},
           "otherproject": {}}}
```

Each repo is a subfolder beside the workspace file, served at
`/<repo>/<path>`, with its own issues. `prefix` starts its issue refs
(MP-12); it defaults to the initials of the repo's name (`other-project` is
OP). `sites` are the hosts the browser extension files issues from.
`agents` holds the agents' settings (see [Agents](#agents)). Changing
`port` or the set of agents needs a restart; all other edits apply at once.
The workspace folder's subfolders are offered for new sessions.

**Repos in the app**: the Files pane's + adds a folder beside the workspace
file as a repo. Right-click a repo for its settings or to remove it. Its
folder stays. Its issues stay, hidden until it is added again, or are
deleted for good: you choose.

**The store**: issues (`issues.db`, `shots/`), terminals and the map live in
`.jmpdsk/` beside the workspace file, whatever its name. One store per
folder, used by one server at a time. A store from before, in
`<name>.issues/`, moves there on start.

To move a repo's issues to another workspace, export them (`jmpdsk issue
export <repo> > file.json`, or right-click the repo in the Issues pane),
add the repo there with the same prefix, and import them there (`jmpdsk
issue import file.json`).

## Claude Code settings

`jmpdsk serve` adds these to `~/.claude/settings.json` when they are
missing. It keeps your other hooks and an existing `statusLine`.

<details><summary>The settings</summary>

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

</details>

The hooks report sessions, agents and tool calls; the status line reports
context size and plan usage. All send the token from
`~/.config/jmpdsk/token` and fail silently when jmpdsk is not running.

A hook gives up after 1 second and never blocks a tool call, except
PermissionRequest: an approval or question waits in the app until you
answer it, for up to an hour. Without jmpdsk, or after the hour, Claude
Code asks its own way.

**Finding the server**: client commands use `$JMPDSK_URL` (set in every
session and terminal jmpdsk starts), else the URL in
`~/.config/jmpdsk/url` (written by the server started last), else
`https://localhost:8253`.

## Security

jmpdsk shows your transcripts and runs Claude with full tool access. Only
holders of its token get in.

### Signing in

`jmpdsk serve` prints
`jmpdsk at https://<host>:<port>/?token=<token> certificate SHA-256 <fp>`.
Open it once per browser: it signs the browser in with a cookie and drops
the token from the address bar. `jmpdsk url` prints it again. Keep it
secret. `jmpdsk token --new` replaces the token and signs out every browser
and script at once.

The default certificate is self-signed, so the browser warns. Before you
accept it, compare its SHA-256 fingerprint (lock icon, certificate details)
with the printed one. Some browsers (Brave) then still fail the app's
requests; the app shows a banner. Download the certificate (`/_cert`),
import it under Trusted Certificates in
`brave://certificate-manager/localcerts/usercerts` (Chrome: `chrome://`)
and reload.

### Certificates and network

Use your own certificate with `--cert cert.pem --key key.pem`, e.g. from
`mkcert <host>` or `tailscale cert <machine>.<tailnet>.ts.net` (with
`--public-name <machine>.<tailnet>.ts.net`). Then delete the self-signed
`~/.config/jmpdsk/cert.pem` and `key.pem`, so the scripts trust the system
CAs.

In a container, `jmpdsk serve --host 0.0.0.0 --public-name <name>` listens
on all addresses. The public name goes into the URL and into the
self-signed certificate when it is first made; delete `cert.pem` and
`key.pem` to remake it.

`--http` serves plain HTTP, only on a loopback `--host` unless you add
`--insecure` (the token then crosses the network in the clear).
`--http-port N` adds plain HTTP on `127.0.0.1:N` beside HTTPS. Browsers can
only POST from jmpdsk's own pages (the `Origin` check).

### HTML pages

A page may come from a repo you cloned, so every HTML page runs sandboxed. Its
scripts can't reach jmpdsk, your sessions or your terminals. It can read only
web assets (images, styles, scripts, JSON) in its own repo. A page outside the
repos can read those in its folder and below. Opening a page's URL in a browser
tab shows it inside jmpdsk, still sandboxed.

When a page wants another site, such as a font server, a bar asks you.
**Allow** adds that site. **Allow All** adds every site, so the page could send
out what it can read. **Settings > Sites** lists what you allowed and takes it
back.

Proxied web servers are not sandboxed, as they already run code on the machine.

The sandbox covers pages, not agents. A session in a cloned repo still follows
its `CLAUDE.md` and runs the hooks in its `.claude/settings.json`. Look at both
before you start one.

### What jmpdsk holds

Its files live in `~/.config/jmpdsk/` (`$JMPDSK_CONFIG`), readable by you
only. It runs Claude with the permission mode you pick; the default,
`bypassPermissions`, runs tools without asking. Usage polling reads the
Claude login token from `~/.claude/.credentials.json` and sends it only to
`api.anthropic.com`. API and OpenRouter keys are read fresh for each
session and passed only to that account's `claude` processes; they are
never logged or shown. No session gets the server's own
`ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` or `ANTHROPIC_BASE_URL`.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). The Lucide icons in
`app/src/icons/lucide/` are under the ISC license in that folder.

## Agents

Agents working in a workspace follow [AGENTS.md](AGENTS.md): status lines,
artifacts, the doc rules. `jmpdsk guide` prints it.

## New kinds of agent

A new kind of agent (another vendor's CLI) is one new file in
`jmpdsk/agents/`. What it must provide is in API.md, "Agents". The app
shows only the actions an agent lists.
