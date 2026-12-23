# jmpdsk HTTP API

`jmpdsk serve [<name>.jmpdsk] [--port N] [--host H]
[--public-name N] [--cert F --key F] [--http [--insecure]] [--http-port N]` serves one
workspace over HTTPS on 127.0.0.1 (default port: the workspace's `port`, else
8253). JSON bodies and responses. `Cache-Control: no-store` everywhere.

## Auth

Every request needs one of:

- `Authorization: Bearer <token>`: scripts and hooks.
- The session cookie `jmpdsk-<port>`: browsers. `GET <any path>?token=<token>`
  sets it (`HttpOnly; Secure; SameSite=Strict; Path=/`, 400 days) and answers
  200 with a page that moves to the same URL without `token` (not a 302: after
  one, browsers would not send the Strict cookie when the link was on another
  site).

Else 401 with a short HTML page. Three GETs need neither:

- `/_cert`: the server's certificate (`application/x-x509-ca-cert`, saved as
  `jmpdsk-<port>.crt`), to trust in a browser; 404 with `--http`.
- `/_/...`: the widgets, but not `/_/progress.json`.
- `/_p/<key>/...`: a sandboxed page and its assets; the key signs it in (see
  Pages).

A wrong `?token=` is a 401 even with a valid
cookie. The cookie is an HMAC of the token with a server secret: a new token
(`jmpdsk token --new`) ends every session, also on a running server, and
ends open SSE streams. A POST with the cookie also needs `Origin` (else
`Referer`) to be the server's own origin (`https://<Host>`), else 403.
Bearer requests need no `Origin`.

Files in `$JMPDSK_CONFIG`, else `~/.config/jmpdsk/` (0700, files 0600):
`token`, `secret`, `url` (see Clients), and the self-signed `cert.pem`, `key.pem` (made once with
`openssl`: EC P-256, 10 years, SAN: the public name, `localhost`,
`127.0.0.1`, the `--host` IP). `--cert`/`--key` use other files instead. TLS
1.2 or later. `--http`: plain HTTP, only on a loopback `--host` unless
`--insecure`; the cookie then has no `Secure`. `--http-port N`: plain HTTP on
127.0.0.1:N too, beside the main port; `url` stays the main one.

- `jmpdsk serve` prints `jmpdsk at https://<name>:<port>/?token=<token>
  certificate SHA-256 <fingerprint>`. `<name>`: `--public-name`, else
  `localhost` for a loopback `--host`, else the host name.
- `jmpdsk url [same options]` prints that line without starting.
- `jmpdsk token [--new]` prints the token; `--new` replaces it.
- `jmpdsk guide` prints the agent guide, `AGENTS.md`.
- `jmpdsk restart [--yes]` restarts the running server (see POST /_restart).
  With sessions working it lists them and asks, unless `--yes`.

### Clients

The client commands (`jmpdsk hook`, `status`, `statusline`, `issue`,
`artifact`, `account`, `session`, `restart`) talk to `$JMPDSK_URL`, else the URL in
`url`, else `https://localhost:8253`. The server sets `JMPDSK_URL` in the
environment of every session and terminal it starts, and writes `url` (e.g.
`https://localhost:8253`) once it listens: with two servers, commands run
outside them reach the one started last.

## Workspace

A JSON file, usually `<name>.jmpdsk`. Without one named, `jmpdsk serve`
takes the one `*.jmpdsk` in the current folder. Its repos are folders beside it:

```json
{"title": "My workspace", "port": 8253,
 "repos": {"myproject": {"prefix": "MP", "sites": ["localhost:3000"]},
           "otherproject": {}}}
```

`repos`: each repo, a subfolder of the workspace file's folder, with its
issues (see Issues): `prefix` of its refs, default its name's initials in
capitals (`other-project`: `OP`); two repos with one prefix stop the server
at start (a later edit with a clash is ignored, with a message). `sites`:
hosts whose pages file issues to it. The server watches the file; edits
apply without a restart (`port` and the list of `agents` need one).
`agents`: the agents to use and their settings (see Agents), e.g.
`"agents": {"claude": {"api_key_file": "~/.config/jmpdsk/anthropic-key"}}`.

## Static paths

- `/<repo>/<path>`: any file of a repo, e.g. `/myproject/docs/plan.html`
  (see Files).
- `/_/widgets.js`, `/_/widgets.css`, `/_/page.js`: the shared widgets, served
  without signing in. `/_/progress.json`: built from the issues,
  `GET /_issues/progress` (see Issues).
- `/`: the app (`app/dist/`). Other paths under `/` that are not a file in
  `app/dist/` and have no extension get `app/dist/index.html` (history
  routing).

## GET /_workspace

```json
{"title": "My workspace", "folder": "/home/me/projects", "home": "/home/me",
  "repos": [{"key": "myproject", "prefix": "MP", "sites": ["localhost:3000"]},
  {"key": "otherproject", "prefix": "OP", "sites": []}]}
```

## GET /_workspace/folders

`{"folders": ["newproject"]}`: the folders beside the workspace file that are
not repos, hidden ones left out.

## POST /_workspace/repos/add, /_workspace/repos/edit, /_workspace/repos/remove

`add` `{"name": "newproject", "prefix": "NP", "sites": ["localhost:3000"]}`
lists an existing folder beside the workspace file as a repo; `prefix`
(default its initials) and `sites` are optional. `edit`, the same body,
replaces a repo's `prefix` and `sites`; a new prefix renames its issues (NP-12
becomes XX-12), not the refs written in text. `remove` `{"name": ...}` drops a
repo from the workspace file; its folder and its issues stay, hidden from the
issues API (lists, search, projects, progress, refs) until it is added again
(`DELETE /_issues/repos/<repo>` deletes them instead).
All rewrite the workspace file, keeping its other keys, and answer
`{"name": ...}`; the `workspace` event follows. Errors: 404 no such folder or repo, 409 a repo
already or a prefix taken, 400 a bad prefix (capitals and digits).

## GET /_settings, POST /_settings

The app's settings, for every session and browser, in
`~/.config/jmpdsk/settings.json`. `macros` are the message box's buttons;
`icon` is a Lucide name:

```json
{"macros": [{"text": "Commit", "icon": "git-commit-horizontal", "color": "#6ea2f2"}],
 "sites": {"/myproject/docs/plan.html": ["https://fonts.googleapis.com"]}}
```

`sites` are the outside sites a page may load from, `*` for any (see Pages). POST either or
both: each replaces the old one whole. It answers the settings; the `settings`
event follows. 400 for a blank text, a bad icon name, a color not `#rrggbb` or
a site that is neither an origin nor `*`.

## POST /_restart

`{}` → `{}`, then, half a second later, the server stops as on SIGTERM: its
process group (the sessions) gets SIGTERM, if it leads one, and its terminals
hang up. It then exits with code 75 (`core.RESTART`) instead of dying by the
signal. A supervisor that starts it again on 75 makes this a restart: the sbx
template's `serve` does. Terminals come back (see Terminals); open
pages reconnect and reload their state. Without a supervisor, e.g. a plain
`jmpdsk serve` on a host, the server just exits.

## Files

Any file in a repo, or outside them. Docs are just files.

- `GET /_files?repo=<key>[&all=1]`: `{"repo": "myproject", "files":
  ["README.md", "src/a.py", ...], "all": false, "truncated": false}`, paths
  relative to the repo folder, sorted. Git's view: tracked and untracked
  files, not ignored ones (`git ls-files --cached --others
  --exclude-standard`); a folder that is not in git is walked without `.git`,
  `node_modules`, `__pycache__`, `.venv`, `dist` and `build`. `all=1`: every
  file but `.git`, at most 50000 (`truncated: true` past that). Cached for
  5 s. 404 for an unknown repo.
- `GET /_files?repo=<key>&dir=<path>`: `{"repo", "dir", "stats": {"<name>":
  [lines, mtime]}}` for the files directly in folder `path` (`.`: the repo's
  root), for the directory view; `lines` is `null` for a binary file. 404 for
  a missing folder, `..` or `.git`.
- `/_f/<absolute path>`: a file outside the repos, for `GET` and `PUT` as
  below.
- `GET /_files/complete?path=<typed>`: `{"url": "/_f/tmp/a.md", "names":
  ["a.md"], "up": "/"}` for a path as typed: absolute, `~/` or relative to the
  workspace's folder. `url`: where the file is, in its repo if it has one;
  `null` if it is no file. `names`: at most 50 in its folder that start with
  its last part, any case, folders ending in `/`; hidden ones only after a `.`.
  `up`: the folder above that one, absolute; `null` at `/`.
- `GET /<repo>/<path>[?head=N]`: the file, ignored ones too. A folder URL
  serves its `index.html` or `plan.html` (redirected to end in `/`).
  `head=N`: only its first N bytes, as is. `X-File-Size`: its whole size.
  At this URL no scripts run (`Content-Security-Policy: sandbox`, all but
  PDFs); see Pages. `Content-Type`: the real type for HTML, CSS,
  JavaScript, PDF and images; else `text/plain; charset=utf-8`, or for a binary file (a NUL in its
  first 8 KiB) its type, else `application/octet-stream`. 404 for a path
  outside the repo (after `..` and symlinks), in `.git`, or not a file.
  `X-File-Version`: its version, an opaque string (from its mtime, inode
  and size), as of before the read.
- `PUT /<repo>/<path>`, the body the file's new bytes: replaces the file
  atomically (a temp file beside it, its mode kept, then a rename); a
  symlink is written through to its target. With `If-Match: <version>`
  other than the file's `X-File-Version`, 409 `{"error": "Changed on disk",
  "version": "<current>"}`; without it, the write is unconditional. 200
  `{"version": "<new>"}`. 404 as for GET: no new files. A browser must send
  it from a page of this server (403).

The last 100 files served are watched: a change sends `/<repo>/<path>`
(as requested, unquoted) on `/_events`.

## Pages

An HTML page may be someone else's code, so it runs sandboxed: in an origin of
its own, without the cookie. Proxied artifacts are not: a server already runs
code.

- `GET <file URL>?page`: 302 to `/_p/<key>/<file URL>?page` for HTML, SVG and a
  folder. Without `?page`, a browser tab opening such a file (`Sec-Fetch-Dest:
  document`) goes to the app, `/#view=<item>`.
- `GET /_p/<n>-<hmac>/<path>`: no sign-in, the key is enough. It opens `path`
  under its first `n` parts, the page's scope: its repo, its artifact or, outside
  both, its folder. Only web assets (HTML, CSS, JavaScript, JSON, images, fonts,
  media), or any file of an artifact; no hidden files. Else 404. A new token
  ends every key.
- `GET /_p/<key>/<scope>/?progress`: `/_/progress.json`, only its repo's.
- A page's policy lets it load from its scope, `/_/` and the `sites` of the
  settings. `/_/page.js`, put first in each page, reloads it when a file it uses
  changes and passes links, zoom and blocked sites to the app by `postMessage`.

## GET /_events (SSE)

- Unnamed (`onmessage`): `["/myproject/docs/plan.html", ...]`, the URLs
  of changed files: a repo file served lately (see Files), a widgets file,
  `/_/progress.json` on each issues change. Live reload reloads a page when
  one of them is the page or a resource it loaded, and keeps its scroll
  position.
- `workspace`: the `/_workspace` body, when the workspace file changes.
- `agents` (only with `?agents`): the `/_agents` body on every change.
- `settings` (only with `?agents`): the `/_settings` body on every change.
- `artifacts` (only with `?agents`): the `/_artifacts` body on every change.
- `terminals` (only with `?agents`): the `/_remote/terminal/list` body on every
  change. See Terminals.
- `remote` (only with `?agents`): the `/_remote/runs` body on every change,
  at most ~10/s while text streams. See Remote actions.
- `open` (only with `?agents&open`, the app's main window): `"artifact:<id>"`
  for each `POST /_artifacts/open`; the app shows it in its rightmost pane.
- `terminal` (only with `?stream=<id>`, an id the client picks): the output
  of the terminals the stream watches. See Terminals.
- `issues`: `{"ref": "CO-12"}` or `{"project": "<key>", "repo": "<repo>"}`,
  on each change of an issue, or of a project or a repo's labels. See Issues.
- `map` (only with `?agents`): the parts of the last `/_map` gone stale,
  `["map"]` (all of it), `["agents"]` and/or `["groups"]`. See GET /_map.
- `: ping` every 15 s. No event on connect: fetch the GETs first.

The browser allows only 6 HTTP/1.1 connections per host, and every open
stream holds one, so an app window (main or popped out) opens one
(`/_events?agents&stream=<id>`, with `&open` in the main window) and its pages
none.

## GET /_map[?days=N][&repo=R][&part=agents|groups]

The project map: every repo's files with size, class, history and links,
built from the repos on each request (`jmpdsk/map/`). Paths are workspace
paths, `<repo>/<path>`. `repo=R` (repeatable): only those repos.
`part=agents`: `{"agents": [...]}` only, as below; agents touch files often.
`part=groups`: `{"groups": [...], "hidden": [...]}` only.

```json
{"repos": [{"key": "jmpdsk", "head": "<git HEAD or null>"}],
 "files": [{"path": "jmpdsk/jmpdsk/issues.py", "lines": 1185, "bytes": 45012,
            "class": "code", "lang": "py",
            "churn": {"commits": 12, "added": 300, "deleted": 80, "last": 1765630000}}],
 "deps": [{"from": "<path>", "to": "<path>"}],
 "cycles": [["<folder>", "<folder>"]],
 "coupling": [{"a": "<path>", "b": "<path>", "n": 7, "score": 0.6}],
 "issues": [{"id": "JD-12", "title": "...", "status": "doing", "files": ["<path>"]}],
 "docs": [{"doc": "<path>", "files": ["<path>"]}],
 "agents": [{"session": "<id>", "title": "...", "run": true,
             "files": {"<path>": {"read": 1765630000, "edit": 1765630100}}}],
 "bulk": ["asset", "data", "generated"],
 "groups": [{"dir": "cbang/src", "name": "vendor", "kids": ["boost", "sqlite3.c"], "hidden": true}],
 "hidden": ["cbang/src/re2"],
 "since": 1757854000}
```

- `class`: `code`, `test`, `doc`, `data`, `generated`, `config` or `asset`,
  from git attributes (`linguist-generated`, ...), names, folders and content.
- `churn`: commits since `since` (`days`, default 90), following renames;
  absent on a file without any.
- `deps`: imports between files of one repo (Python, JS, Vue, C, C++).
  `cycles`: folders that import each other.
- `bulk`: classes big by nature, damped on the map and left out of
  `coupling`.
- `coupling`: files changed together in at least 5 commits; bulk files left
  out.
- `issues`: open issues naming the file; `status` is `todo`, `blocked`,
  `doing`, `review` or `done`. `docs`: docs naming it. `agents`: files
  sessions read or edited in the last day; `run` while working.
- `groups`: named groups of siblings (`kids`, names in folder `dir`);
  `hidden` leaves its members off the map. `hidden` (top level): folders
  and files left off the map. Saved in `.jmpdsk/map.json` beside the workspace file.

Files, imports and doc links are cached per file size and mtime, history
per HEAD, so a repeated request is fast. After a request, while an app
window listens on `/_events?agents`, the server checks each second for
edited, added or removed files and a moved HEAD (`"map"`) and files agents
touched (`"agents"`), and sends one `map` event per part until that part is
fetched again. Saving the groups sends `"groups"`.

## POST /_map/groups

`{"groups": [...], "hidden": [...]}` as in GET /_map: replaces them all.
Answers the saved value; 400 when malformed.

## Agents

Sessions and their agents come from the kinds of agent jmpdsk knows (see
Agents, below); Claude Code (`claude`) is the only one today. Claude Code hooks (`jmpdsk hook`) POST to
`/_hook` (all events), the
statusLine command (`jmpdsk statusline`) POSTs to `/_statusline`,
`jmpdsk status "<name>" "<line>"` POSTs `name`, `line` (form encoded) to
`/_status`. Each answers an empty 200. `jmpdsk hook` on PermissionRequest
asks the owner instead (see Approvals). All three send the token as a bearer
token to the server (see Clients) and trust the self-signed `cert.pem` if
there is one. `jmpdsk hook` posts nothing
when `JMPDSK_PROBE` is set: the CLI jmpdsk starts only to read its commands
and models is no session.

### GET /_agents

```json
{"sessions": [{"id", "agent", "path", "cwd", "repo", "title", "started", "last",
   "state": "idle|working|ended", "tool": {"name", "input"} | null,
   "busy": epoch s | null, "model", "ctx", "keep"?, "account"?, "settings"?, "timers": [...],
   "asks": [ask, ...],      // what waits on the owner: see Approvals
   "agents": [{"id", "agent", "path", "started", "last", "finished", "stopped",
     "desc", "type", "tool", "busy", "model", "ctx", "asks"}]}],
 "archived": [{"id", "agent", "path", "cwd", "repo", "title", "started", "last",
   "state": "archived", "agents": []}],
 "status": {"<name>": [[epoch s, "line"], ...]},   // last 5 per name
 "agents": [{"id": "claude", "name": "Claude Code",
   "actions": ["send", "new", ...],  // remote actions
   "modes": ["bypassPermissions", ...],  // permission modes, default first
   "plan": true,               // a subscription login: plan limits apply
   "usage": {"limits": [{"kind", "group", "percent", "severity", "resets_at",
     "model"}], "updated"},    // {} when plan is false
   "login": {"loggedIn", "authMethod", "email", "subscriptionType", "expired"},
                               // Claude: from `claude auth status`
   "accounts": ["subscription", "api", "openrouter"],  // usable now
   "account": "subscription",  // the default for new sessions
   "tokens": {"five_hour": {"calls", "input", "cached", "output"}, "seven_day": {...}},
   "windows": {"<model id>": context window tokens}}],
 "usage": {...}, "tokens": {...},  // the first agent's that has them
 "windows": {...},                 // every agent's
 "mine": ["<session id>", ...]}
```

Times are epoch seconds. `agent`: the id of the kind of agent (in
`agents`) the session or subagent belongs to. Sessions: every one not archived, with all its subagents, however old. An ended Claude
session that never wrote a transcript is dropped. `busy`: when
the running tool call started (PreToolUse without PostToolUse yet).
`stopped`: an unfinished agent that died with its session's process (a
SessionStart or SessionEnd came, or it has been silent for 10 min at start),
or that its session stopped (its transcript ends with an interruption, or
the CLI reports its task killed).

`timers`: the session's Claude Code scheduled jobs (CronCreate), sorted by
`next`:

```json
{"id": "9c4fea2b", "cron": "*/13 * * * *", "prompt": "...",
 "recurring": true, "durable": false, "created": 1764800000.0,
 "next": 1764800780.0}
```

`next` is the next fire time computed from the 5-field cron in local time
(null if it never matches). A timer leaves on CronDelete, when a one-shot's
fire time passes, on SessionEnd, and 7 days after `created` (Claude Code's
own expiry for recurring jobs). Durable jobs are also read from
`<cwd>/.claude/scheduled_tasks.json`. On startup timers are rebuilt from the
transcripts of the sessions it lists.

### GET /_log?path=<transcript>&first=<i>&n=<n>

`{total, first, size, lines: [{type, t, message, ...}]}`: records `first` to
`first + n` (n: 200 by default, at most 1000) of the transcript's `total`, by
index; `first` < 0 (default): the last `n`. `size`: the file's bytes. The
server indexes each transcript once and extends the index as it grows. A
record: a user or assistant message (`meta: true` for text Claude Code adds,
`compact: true` for a compaction summary); a message sent during a turn
(`queued_command`) as a user record; a slash command's output (`system`,
`local_command`) as `{type: "user", t, message: {content: "<text>"}}` with
`<command-name>`, `<command-args>` or `<local-command-stdout>` tags; or
`{type: "context", t, parts: [[name, text]]}`: the system prompt and tools
when they change, and what Claude Code adds to a turn. Only an agent's
transcripts: for Claude, `.jsonl` under `~/.claude/projects` or
`~/.claude/archive`.

### GET /_image?path=<file>

An image file under the workspace's folder, a repo or `/tmp/`.

## Approvals

Tool approvals and questions (AskUserQuestion) waiting on the owner, from
every session and agent, in one store. Sources: `jmpdsk hook` on Claude
Code's PermissionRequest event, and the Agent SDK's
`can_use_tool` for sessions this server drives (their PermissionRequest
hooks get no answer: the SDK asks). A driven session in
bypassPermissions mode asks only questions: its tool approvals (what Claude
Code still guards, e.g. paths under `~/.claude`) are approved at once and
logged, one JSON line each, to `~/.cache/jmpdsk/approved.log`. Each ask is in
`/_agents` under its session (`asks`) or, from a subagent, its agent:

```json
{"id": "<uuid, or the tool_use id>", "session": "<session id>",
 "agent": "<agent id>" | null, "tool": "Bash" | null,
 "input": {"command": "..."},  // the tool input, strings cut to 20000
 "title": "",                  // the CLI's prompt sentence, may be ""
 "time": 1764800000.0}
```

`tool` null: a prompt only its terminal can answer (a Notification with
`notification_type` `permission_prompt` and nothing else waiting in that
session); `title` is its message. It leaves at the next hook event of
that session or agent.

- `POST /_approvals/answer` `{id, deny?, message?, answers?, notes?}` →
  `{}`. Allows, or with `deny: true` denies (`message`: why, for Claude;
  else "The user denied this." or, for a question, "The user declined to
  answer."). A question needs `answers` (as for `/_remote/answer`); they
  go into its input. 404 when it is gone, 409 for a terminal prompt, 400
  for a question without answers.
- `POST /_approvals/ask` (the PermissionRequest hook input) → `{id}`, or
  `{}` when no agent lists it (a session this server drives).
- `GET /_approvals/wait?id=<id>` → `{decision}` once answered, else `{}`
  after 25 s; 404 when gone. `decision` is the hook's: `{"behavior":
  "allow"}`, `{"behavior": "allow", "updatedInput": {...}}` (a question)
  or `{"behavior": "deny", "message": "..."}`.

`jmpdsk hook` on PermissionRequest asks, polls `wait` until it gets a
decision and prints
`{"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": ...}}`.
When jmpdsk is unreachable, the ask is gone or the hook is killed (its
`timeout`), it prints nothing and Claude Code asks its own way. An ask
leaves, unanswered, when:

- PostToolUse or PostToolUseFailure of the same session or agent has the
  same tool and input (answered in its terminal);
- its agent stops (Stop, SubagentStop), or its session starts again or ends
  (SessionStart, SessionEnd);
- a hook ask's hook has not polled for 60 s;
- a driven session's turn ends or is stopped.

## Artifacts

Files, folders and local web servers agents publish, by Claude session.
Registered, not copied. Kept in `$JMPDSK_CONFIG/artifacts.json`. Behind the
same auth as everything else.

```json
{"id": "report", "session": "<Claude session id>|unassigned", "title": "...",
 "kind": "file|dir|proxy", "created": 1764800000.0,
 "path": "/abs/path",       // proxy: the upstream base path, e.g. "/"
 "port": 5173,              // proxy only
 "archived": 1764900000.0,  // only when archived
 "url": "/_a/report/"}      // a file: /_a/<id>/<file name>
```

- `GET /_artifacts` → `[artifact, ...]`, oldest first.
- `POST /_artifacts/add` `{path, title?, session?}` → the artifact. A file
  or folder (absolute path). Its id is the file name without extension,
  lower case, made unique with `-2`, `-3`, ... The same path and session
  again updates the title and restores it. 400 when the path does not exist.
- `POST /_artifacts/proxy` `{name, port, path?, title?, session?}` → the
  artifact. `name` is its id: `[a-z0-9][a-z0-9_.-]*`, up to 64. The same
  name again replaces a proxy, archived or not; 409 when a file or folder
  has it.
- `POST /_artifacts/open` `{id}` → `{windows}`: sends `open` to the app
  windows; `windows` counts them. 404 when unknown.
- `POST /_artifacts/archive` `{id}`, `POST /_artifacts/restore` `{id}` →
  the artifact, `archived` set or dropped. Archived, it is still served.
  404 when unknown.
- `DELETE /_artifacts/<id>` → `{}`: unregisters it, archived or not. 404
  when unknown. The files stay.
- `/_a/<id>/...`: a file artifact at `/_a/<id>/` and `/_a/<id>/<file
  name>`; a folder's files, a folder URL serving its `index.html` (or
  `plan.html`), else a list of links. HTML is sandboxed (see
  Pages). The watcher sends changed artifact
  files under `/_a/` like docs (a folder's `index.html` also as the folder
  URL).
- A proxy passes any method on `/_a/<name>/<rest>?<query>` to
  `http://127.0.0.1:<port><path>/<rest>?<query>` and streams the answer
  back (SSE works). Not passed on: hop-by-hop headers, `Authorization`,
  jmpdsk's cookie. Added: `X-Forwarded-Prefix: /_a/<name>`,
  `X-Forwarded-Host`, `X-Forwarded-Proto`. A `Location` on the upstream
  origin or under `path` maps into `/_a/<name>/`. 502 when nothing answers.
  WebSockets are not proxied. Only loopback: the target is always
  `127.0.0.1`.
- Other methods on a file or folder artifact: 405.

`jmpdsk artifact add <path> | proxy <name> <port> [--path P]` (both with
`[--title T] [--session ID]`), `list`, `archive <id>`, `restore <id>`,
`remove <id>`: the CLI for these,
with the token as a bearer token, to the server (see Clients), trusting
`cert.pem` if there is one. The session defaults to `$CLAUDE_CODE_SESSION_ID` (Claude Code sets it
for its tools; subagents get their parent's), else `unassigned`. In the
app, a session's artifacts are rows under it; those of no listed session
are under Artifacts. Archived ones are in an Archived group there; only
they can be deleted (unregistered).

## Issues

The workspace's issues (design: `jmpdsk/docs/issues.html`). The store is
SQLite beside the workspace file, `<dir>/.jmpdsk/issues.db` whatever the
file's name, screenshots in its `shots/`; a second server on the same folder
exits. A store in the old place, `<dir>/<stem>.issues/`, moves there
on start. The server is the only writer; each change is one transaction
with its events.

The workspace's `repos` are the top-level projects (see Workspace):

```json
"repos": {"camotics-online": {"prefix": "CO", "sites": ["camotics.org", "localhost:3000"]},
          "jmpdsk": {"prefix": "JD"}, "cbang": {}}
```

An issue's ref is its repo's prefix and its number in the repo, `CO-12`.
Where a ref is taken, `<key>@<project>` (`P1.2@plan-p1`) works too.

Project keys are unique per repo; a repo's key is the workspace's. Where a
project is taken, `<R>/<key>` names it in repo `R` (its prefix or key:
`CO/cam`, `P1.2@CO/plan-p1`). A bare key is found in the context's repo (the
issue's, else the request's `repo` or `site` parameter), else it must be the
only project with that key; otherwise 400 `project cam: which one? CO/cam,
JS/cam`.

```json
Issue   {"ref": "CO-12", "repo": "camotics-online", "n": 12, "project": "<key>", "key": "R3" | null,
         "parent": "CO-3" | null, "title", "body", "edited", "editor", "priority": "high|normal|low",
         "size": "S|M|L|", "labels": [], "state": "open|closed",
         "resolution": "completed|not planned|duplicate" | null, "session": "<id>" | null,
         "status": "todo|doing|review|done|dropped", "anchor": {...} | null,
         "chart": {"lane", "col", "label", "span", "opt"} | null, "depends": ["CO-3"],
         "refs": ["/doc/path.html#card", "artifact:<id>", "repo@sha", "JD-4"], "blocked": bool,
         "children": ["CO-13"], "comments": n, "questions": n, "shots": [{"name", "url", "path"}],
         "author", "created", "updated", "closed"}
Event   {"id", "at", "author", "kind", "data"}
Project {"key", "repo", "parent": "<key>" | null, "title", "body", "doc", "state", "next", "chart",
         "prefix", "sites", "counts": {"open", "closed"}}
Label   {"repo", "name", "color": "#d73a4a", "description"}
```

- `labels`: names of the repo's labels, as on GitHub. A new repo gets
  `task`, `decision`, `bug`, `usability`, `documentation`, `feature`,
  `visual`, `text`, `note` (the extension's issues). An unknown name on an issue makes the label, gray
  (`#ededed`). `decision` is special: answering the issue's question closes
  it, and progress.json lists it under `decisions`. Names: no `/`, `@` or
  `,`, at most 50 characters.
- `edited`, `editor`: the time and author of the last `body` edit, else null.
- `blocked`: a `depends` issue is not closed. `children`: the issues whose
  `parent` this is. `questions`: the open ones. `comments`: their count.
- `status`: the work status, derived, never set. Closed: `done` when
  completed, else `dropped`. Open: `review` after a `review` event; `doing`
  once worked on (a `work` or `review` event), after a reopen or the owner's
  comment too: the owner's comment on an issue in review sends it back; else
  `todo`.
  `session`: the session of its last `work` event, else null.
- A parent is closed when all its children are (completed if any is, else
  not planned), else open. Its `status` is its children's: `review` when
  the open ones all are, `doing` when any is doing, in review or done.
- `shots[].path`: the file's absolute path, for agents on this machine.
- `anchor`: the extension's element record; `anchor.page.url` is the page.
- Project `state`: `paused`, `stopped`, `report`, `idea` or `null`.
  `prefix` and `sites` only on repos. `counts` include subprojects.
- Event `data` by `kind`: `created {}`, `comment {text}`, `edit {field,
  old, new}`, `state {old, new, resolution}`, `depends {add|remove: ref}`,
  `ref {add|remove: ref}`, `question {questions}` (AskUserQuestion's),
  `answer {question: <event id>, answers, notes}`, `withdrawn {question}`,
  `image {name}`, `session {id, title}` (an agent session about the issue),
  `work {session}` (working on it; the agent's session id, else null),
  `review {}` (ready for review). Old `state` events may name the states
  `doing` and `done` and the resolutions `fixed` and `dropped`.
  An edited comment has `edited` (the last edit's time) and `edits: [{at,
  by, old}]`, oldest first: each edit's time, author and the text it
  replaced.
- `closed`: the time of the last close, null when open.
- Times are ISO 8601 UTC. Nothing is deleted (close as `not planned`), but a
  whole repo's issues (`DELETE /_issues/repos/<repo>`).

Requests:

- `GET /_issues?project=&state=&label=&q=&repo=&site=&page=` → `{issues}`,
  last updated first. `state`: a comma list, default `open`; `all`. `project` includes subprojects. `label`, repeatable: issues with
  all of them. `q`: an FTS5 query over title, body and comments. `repo`:
  one repo's (its key); `site`: the repo listing it; `page`: only issues
  whose anchor's page has this path.
- `GET /_issues/<ref>` → the issue with `events`, oldest first, and
  `blocks`: the issues that depend on it.
- `POST /_issues` `{"issue": {...}}` → the issue. `title` and `project`
  (a key), `repo` or `site` (its repo) required; `repo` and `site` are the
  context of `project`. Any field `PATCH` takes. The server sets `ref`,
  `n`, `author` and the times.
- `PATCH /_issues/<ref>` `{field: value, ...}` → the issue. Any of
  `title`, `body`, `priority`, `size`, `labels`, `state`,
  `resolution`, `anchor`, `chart`, `key`, `parent`, `project` (in the same
  repo), `depends`, `refs` (whole lists). One event per change. `closed`
  needs a `resolution`; `open` clears it.
- `POST /_issues/<ref>/comments` `{text}`, `/questions` `{questions}`,
  `/answers` `{question, answers, notes}` → the event. A question takes
  one answer. Answering a `decision` closes it as `completed`.
  `/withdrawals` `{question}` → the event: the question is withdrawn, no longer
  open and not answerable; it stays in the thread. `/sessions` `{id,
  title}` → the event: a session started about the issue (the app starts
  it first; `jmpdsk session new --issue CO-12` does both). `/work` and
  `/review` `{}` → the event: working on it (`X-Jmpdsk-Session` the
  session), ready for review; 400 on a closed issue.
- `PATCH /_issues/<ref>/comments/<event id>` `{text}` → the event, edited.
  The owner edits any comment, an agent (`X-Jmpdsk-Session`) only its own,
  else 403. The search index follows.
- `PUT /_issues/<ref>/shots/<name>.png` (`image/png`) → `{name, url}`;
  `GET` the url serves it. Names: letters, digits, `_` and `-`.
- `GET /_issues/projects` → `{projects}`, flat, parents first.
- `POST /_issues/projects?repo=` `{"project": {key, parent, ...}}` → the
  project, in its parent's repo. No `title`: the key is the title.
- `PATCH /_issues/projects/<key>?repo=` `{field: value, ...}` → the project: any
  of `key` (its issues stay), `parent` (same repo), `title`, `body`, `doc`,
  `state`, `next`, `chart`. A repo's key, parent, prefix and sites are the
  workspace's.
- `DELETE /_issues/projects/<key>?repo=` → `{}`: its issues (one `edit`
  event each) and subprojects go to its parent. 400 on a repo, or if an
  issue's key is taken there.
- `GET /_issues/labels?repo=|site=` → `{labels}`: the repo's (key or
  prefix), else every repo's, by repo and name.
- `PUT /_issues/labels/<repo>/<name>` `{name, color, description}`, all
  optional → `{labels}` of the repo: makes or changes the label; a new
  `name` renames it on the repo's issues too. 400 if the name is taken.
- `DELETE /_issues/labels/<repo>/<name>` → `{labels}`: removes it, from the
  issues too. Renames and removals add no events.
- `POST /_issues/import` `{progress.json}` → `{projects, issues}`, the
  counts. One transaction; 400 if one of its projects exists. Each project
  goes under its `repo`, else the repo of its doc (`/camotics-online/...`),
  `groups`, `lanes` and `columns` in its `chart`. Items become issues with
  their `key`; `lane`, `col`, `label`, `span`, `opt` in `chart`; `note` the
  first comment; `date` the time of their state event (none without a
  date). States: `todo` open, `doing` open with a work event, `done` closed
  completed, `dropped` closed not planned; an item with parts is closed
  completed when they are all done, else open. `parts` become child issues, key `<item>/<part>`, `chart.lane`
  the part's key. An edge `[a, b]`: `b` depends on `a`. Decisions become
  issues labelled `decision` in the first project with their doc (else the repo):
  `q` the title, `text` the body, a ref to the doc, `layers` in `chart`, a
  question event (`options` as labels, `recommend` as an extra key of the
  question) and, when settled, an answer `{q: choice}` with notes
  `{q: rejected}`; settled is closed completed. `when`: that item depends on
  the decision.
- `GET /_issues/export?repo=` → a repo's issues as one file, to move them to
  another workspace: `{"format": "jmpdsk-issues", "version": 1, repo, prefix,
  exported, projects, labels, issues}`. The repo (key or prefix) must be in
  the workspace. `projects`: the repo's row and its projects, `{key, parent,
  title, body, doc, state, next, chart}`. `labels`: `{name, color,
  description}`. `issues`: by number, each `{n, key, project, parent, title,
  body, priority, size, labels, state, resolution, anchor, chart, depends,
  refs, author, created, updated, closed, events, shots}`; `events` the
  thread as `GET /_issues/<ref>` has it, `shots` `[{name, created, data}]`,
  `data` the image in base64 (null if its file is missing).
- `POST /_issues/import?repo=` `{an export}` → `{repo, issues, events,
  dropped}`. One transaction. The issues keep their numbers, threads,
  authors and times; projects and labels are the file's. The file's repo
  must be in the workspace with the same prefix and no issues; `repo`, if
  given, must be it; else 400. A parent, dependency or issue ref outside the
  file is dropped; `dropped` lists them (`JD-2 depends on CO-1`).
- `DELETE /_issues/repos/<repo>` → `{repo, issues}`: the repo's issues with
  their events, links and screenshots, its projects and labels, deleted for
  good; then it is removed from the workspace file (if listed). Other repos'
  links to them go too.
- `GET /_issues/progress` → progress.json built from the store, the reverse:
  projects under the repos, each with its `repo` (ids are per repo), items
  with parts from children, edges and `when` from dependencies, decisions
  by their first doc ref. States from `status`: `todo`, `doing`, `review`
  `done` with `"unconfirmed": true`, `done`, `dropped`; decisions closed not
  planned or duplicate are left out. `date`: the day of the last state,
  work or review event or the owner's comment that sent it back, unless
  todo. It is `/_/progress.json`, and each issues change also sends
  `["/_/progress.json"]` on `/_events`, so pages reload their charts.

Errors: `{error}` with 400, 403, or 404 for an unknown issue, project, label or path.
The author is the session's title for a request with `X-Jmpdsk-Session:
<session id>` (the CLI sends `$CLAUDE_CODE_SESSION_ID`), else its id;
without the header `owner`.

`jmpdsk issue list|search|show|new|comment|set|project|label|ask|export|import`: see `jmpdsk issue
--help` and AGENTS.md. `jmpdsk issue export <repo> > file.json` and `jmpdsk issue import
file.json` move a repo's issues; `import` takes a progress.json too.

## Remote actions

Each action goes to the agent of session `id`, else of `agent` (POST
body or GET query), else the first agent that has it; an agent's
`actions` in `/_agents` list what it takes, other actions are 404. The
rest of this section is the Claude agent.

The server drives Claude Code sessions through the Claude Agent SDK
(a dependency of jmpdsk). One long-lived
SDK client (one `claude` process) per session: the first turn starts it and
it stays until jmpdsk exits or the session is archived. Each new prompt goes
to it. Background agents and timers live in that process, so their
completions and timer fires start turns by themselves; those stream like any
other turn. At most one turn per session runs at a time. Auth as above.

### Accounts

Each session the server drives runs on one account, `account` in its
`/_agents` entry:

- `subscription`: the CLI's Claude login. No auth variables.
- `api`: `ANTHROPIC_API_KEY=<key>`, from `agents.claude` `api_key_env` (a
  variable name), `api_key_file` (a path) or `api_key`.
- `openrouter`: OpenRouter's Claude Code setup:
  `ANTHROPIC_BASE_URL=https://openrouter.ai/api`,
  `ANTHROPIC_AUTH_TOKEN=<key>`, `ANTHROPIC_API_KEY=""` and
  `ANTHROPIC_DEFAULT_{FABLE,OPUS,SONNET,HAIKU}_MODEL=~anthropic/claude-<x>-latest`
  (`[1m]` except Haiku), the targets of the CLI's model aliases. Key from
  `openrouter_key_env`, `openrouter_key_file` or `openrouter_key`.

At start the server takes `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` and
`ANTHROPIC_BASE_URL` out of its own environment (an `*_key_env` may still
name them): a session gets only its account's. `accounts` in `agents[]`
lists the usable ones: `subscription` when logged in, a key account when
the workspace file names its key. `account` is the default for a session
that has none: the first usable one, else `subscription`. A session keeps
its account in `~/.cache/jmpdsk/accounts.json`. Keys are read fresh for
each new client and never logged or returned; a session's client restarts
at its next turn when its key changes. A key that is named but missing
fails the turn. The commands/models probes run on the default account.
`plan` is true with a subscription login; then plan limits are polled.

### Login

`login` in `agents[]` is `claude auth status --json`, read at start, every
150 s and after a login or logout. `authMethod`: `claude.ai` for a
subscription, `none` when logged out. `expired`: a subscription session
failed to authenticate since the last login; `loggedIn` is then false. The CLI is the one the Agent SDK
bundles, else `claude` on PATH, with the server's config directory
(`CLAUDE_CONFIG_DIR`, else `~/.claude`).

`claude auth login` (subscription) runs in a pseudo-terminal, without a
browser on the server. It prints a sign-in URL; signing in there shows a
code, which goes back to the CLI. One login at a time; one left unfinished
is killed after 10 minutes.

### State in /_agents

- `mine`: ids of sessions this server has driven since it started.
- Sessions this server runs a turn for are `working`, then `idle`. New
  and restored sessions have `keep: true`: listed even before they write a
  transcript.
- `archived[]`: every session under `~/.claude/archive/<project dir>/`, not
  in `sessions`. `/_log` reads these too.

### GET /_remote/runs

The whole turn state; the `remote` event on `/_events?agents` carries it on
every change:

```json
{"<session id>": {
  "running": true,            // a turn runs; false after it ends
  "started": 1764800000.0,    // turn start, epoch s
  "partial": "text so far",   // top-level assistant text being streamed;
                              // "" when the message lands in the transcript
  "asks": {"<ask id>": {      // open questions and tool approvals
    "tool": "AskUserQuestion",// or a tool needing approval (Bash, Edit, ...)
    "input": {"questions": [{"question": "...", "header": "...",
      "multiSelect": false, "options": [{"label": "...", "description": "..."}]}]},
    "title": ""}},            // CLI prompt sentence for approvals, may be ""
  "error": null,              // SDK/CLI error + stderr tail, result errors,
                              // or "Stopped."
  "stopping": false,          // the owner pressed Stop
  "activity": {               // what the turn does now; null when idle
    "kind": "tool",           // tool, thinking or writing
    "name": "Bash",           // tool only: name and input (strings cut
    "input": {"command": "npm run build"},  // to 200 characters)
    "since": 1764800120.0},   // when it started doing this
  "queue": [{                 // messages not yet in the transcript, in order
    "qid": "<uuid>", "prompt": "...",
    "opts": {"cwd", "model"?, "effort"?, "permission_mode"},
    "created": 1764800100.0,
    "state": "queued",        // queued, sending, delivered or failed
    "error": null}]}}         // why it failed
```

A session with only queued messages has an entry with `running: false`.

- Run start: the entry appears or `running` turns `true` (`error` resets),
  also for a turn the session starts by itself (an agent finished, a timer
  fired).
- Streaming: `partial` grows; the finished message comes from `/_log`; the
  server also bumps `agents`, so pages re-pull it.
- Question asked: a new key in `asks` (the tool_use id), the ask as in
  Approvals. Answered or declined: the key leaves.
- Activity: from the stream. `thinking` from the request until a block
  starts and after tool results go back, `writing` while text streams,
  `tool` from a tool_use block's start (input `{}` until the block is whole).
- Run end: `running: false`, `partial: ""`, `activity: null`, `error` set
  if it failed.

### Message queue

Every prompt (`send`, `new`) joins its session's queue as `queued`. The first
one goes out (`sending`) when no turn runs, so one at a time, in order: at
once when idle, else when the running turn ends (also one the session
started itself). It is `delivered` once a user record with its text (a
slash command: its `<command-name>`) is in the transcript, and leaves the
queue when its turn ends. A message still `sending` when its turn ends, or
whose send raised, is `failed` with `error`; it holds the messages behind it
until it is retried or cancelled. The queue is kept in
`~/.cache/jmpdsk/queue.json`; on start, every message not in the transcript
is `queued` again and sent.

### POST

Errors: `{"error": "..."}` with 400/404/409/500.

- `/_remote/send` `{id, prompt, model?, effort?, mode?, force?}` →
  `{id, qid}`. Queues the prompt for session `id`, resumed in its cwd, also
  while a turn runs: then it goes into that turn at once, for steering (the
  CLI reads it at its next step and records it as a `queued_command`
  attachment). The session's own `settings` apply; a session without them
  (started elsewhere) keeps this message's options as its settings.
  `model`: alias or id; `effort`: low, medium, high, xhigh, max (a new
  effort restarts the session's client, which ends its background agents
  and timers); `mode`: default, acceptEdits, plan, auto, dontAsk,
  bypassPermissions (default bypassPermissions). 409 `{"warn": "recent"}` when the session was
  not driven by this server and had a hook event or transcript write in the
  last 3 minutes: confirm, then resend with `force: true`.
- `/_remote/new` `{cwd, prompt?, agent?, account?, model?, effort?, mode?}`
  → `{id, qid?}`. A new session in directory `cwd`, on `account` (default:
  the agent's `account`), with these settings; it is in `sessions` at
  once. Without `prompt` it waits for its first `send`; until then it has
  no transcript and does not survive a restart.
- `/_remote/branch` `{id, at, rewind?}` → `{id, prompt}`. A new session
  with session `id`'s transcript up to just before its message `at` (a
  record's `uuid` in `/_log`), on the same account and settings; `prompt`
  is that message's text. With `rewind` the original is archived (409
  while a turn runs). Files are not rewound.
- `/_remote/settings` `{id, model?, effort?, mode?}` → `{}`. Sets the
  session's `settings`, kept in `~/.cache/jmpdsk/settings.json`; they apply
  from its next message.
- `/_remote/spawn` `{parent, cwd, prompt, account?, model?, effort?}` → as
  `new`, for agents (`jmpdsk session new`); `account` defaults to the
  parent session's. On another account than the parent's (or one not
  driven here) it asks the owner first, as tool `Start session`, and
  returns `{ask}`: poll `/_remote/spawned`.
- `/_remote/account` `{id, account}` → `{}`. Moves the session to another
  account. Ends its client, with its background agents and timers; the
  next turn starts one on the new account. 409 while a turn runs.
- `/_remote/login` `{}` → `{url}`: starts a login (or returns the running
  one's URL). `{code}` → `{}` once the CLI accepted it, else 400 with the
  CLI's last line (the login is then over). `{cancel: true}` → `{}`: kills
  it. 409 for a code with no login running; 504 when the CLI does not
  answer.
- `/_remote/logout` `{}` → `{}`. Runs `claude auth logout`.
- `/_remote/cancel` `{id, qid}` → `{}`. Removes a `queued` or `failed`
  message. 404 when it is not one.
- `/_remote/retry` `{id, qid}` → `{}`. Queues a `failed` message again, in
  its place. 404 when it is not one.
- `/_remote/answer` `{id, ask, answers?, notes?, deny?, message?}` → `{}`:
  `/_approvals/answer` for ask `ask` of session `id`.
  AskUserQuestion: `answers` maps each question text to the chosen label,
  labels joined with ", " for multiSelect, or the "Other" text; `notes` maps
  question text to a note. Tool approval: `{}` allows. `deny: true` declines
  a question or denies a tool. 404 when the ask is gone.
- `/_remote/stop` `{id}` → `{}`. Interrupts the turn and denies open asks.
  The client, its background agents and timers stay. 404 when no turn runs.
- `/_remote/stop_agent` `{id, agent}` → `{}`. Stops background agent `agent`
  of session `id` (`stop_task`; its task id is its agent id). It shows as
  `stopped` once the CLI reports it killed. 404 unless the session's client
  runs and the agent is neither finished nor stopped.
- `/_remote/archive` `{id}` → `{}`. Moves `<id>.jsonl` and `<id>/` to
  `~/.claude/archive/<project dir>/`. 409 while a turn runs; ends the
  session's client first; never overwrites. A session with no transcript
  only leaves the list.
- `/_remote/restore` `{id}` → `{}`. Moves an archived session back. 409 if
  the original path exists.
- `/_remote/delete` `{id}` → `{}`. Deletes an archived session's
  `<id>.jsonl` and `<id>/` for good. 404 unless archived.
- `/_remote/import?cwd=<dir>`, the body a session export (not JSON) →
  `{sessions: [{id, title, cwd, archived}], artifacts: [{id, title, kind,
  at, kept}], skipped: [{id, title, why}]}`. Each session goes under the
  project dir of its new cwd: the export's `root` moved to `cwd` (default:
  where it was). Every path under the old root, in its files, is
  rewritten. Archived sessions come back archived. A file or folder
  artifact goes to its path with the root moved, if it was under it, else
  to `~/.local/share/jmpdsk/artifacts/<id>/`; something already there is
  kept (`kept`) and registered instead. Proxies are registered as they
  were; one whose id is taken is skipped. Each keeps its session, title
  and archived state; its id may change. 409 naming the session ids that
  exist here; 400 when it is not an export.

### GET

- `/_remote/dirs` → `["<folder>/<dir>", ...]`: the folders beside the workspace file.
- `/_remote/export?ids=<id>,<id>&cwd=<dir>&agent=<id>` → a session export,
  `application/gzip`: sessions `ids` and, with `cwd`, every session (live
  or archived) whose cwd is `<dir>` or below. A `.tar.gz` of
  `manifest.json` (`{version: 1, root, sessions: [{id, title, cwd,
  archived, artifacts}]}`; `root`: `cwd`, else the sessions' common folder;
  `artifacts`: the session's registry entries, its agents' too, each with
  `missing` when its path is gone), then each session's `<id>.jsonl` and
  `<id>/` (subagents, tool results), and each file or folder artifact's
  contents in `artifacts/<id>/`. 500 with
  the error for an unknown id. `jmpdsk session export [--cwd DIR] [ID...] >
  file` and `jmpdsk session import <file> [--cwd NEW]` call these.
- `/_remote/commands?cwd=<dir>&agent=<id>` → `[{name, description, hint}]`: the slash
  commands the CLI offers there, without a model call; cached per directory for
  10 minutes. Insert as `/<name> `.
- `/_remote/models?cwd=<dir>&agent=<id>` →
  `[{value, model, name, description, efforts}]`:
  the models the CLI offers (value: alias or id to send as `model`; model: the
  version it resolves to; efforts: supported effort levels). Same cache, the
  newest answer of any directory.
- `/_remote/accounts?parent=<id>` → `{accounts, default, current}`: the
  usable accounts, the default and session `parent`'s (null if none).
- `/_remote/spawned?ask=<id>` → `{}` until the owner answers a spawn ask
  (long poll, up to 25 s), then `new`'s answer, `{error}` when denied.
- `/_remote/wait?id=<id>` → `{running, reply, error}` once the session's
  turn ends and its queue is empty (long poll, up to 25 s). `reply`: its
  last assistant text since this server started.

### Terminals

The owner's shell (`$SHELL`,
else `/bin/bash`) in a pseudo-terminal, `TERM=xterm-256color`, started in
the workspace's folder, with `JMPDSK_URL` (see Clients). A terminal lives until it is closed or jmpdsk exits
(the shells get SIGHUP when their terminals close). Every terminal is saved
in `.jmpdsk/terminals.json` beside the workspace file and started again, with
its id and name, on each jmpdsk start before any browser connects: a new
shell in the workspace's folder, or a configured one's (see configure). Its output is counted in bytes from 0,
across restarts; the last 4 MB are kept for viewers catching up.

- `POST /_remote/terminal/new` `{cols?, rows?}` → `{id}`.
- `POST /_remote/terminal/write` `{id, data, binary?}` → `{}`: keyboard input,
  UTF-8 (`binary`: Latin-1, one byte per character). 409 once the shell
  exited. Send one at a time to keep the order.
- `POST /_remote/terminal/resize` `{id, cols, rows}` → `{}`.
- `POST /_remote/terminal/restart` `{id, cols?, rows?}` → `{}`: a new shell
  in the exited one's last folder (Linux; elsewhere the first one's). 409
  while it runs.
- `POST /_remote/terminal/rename` `{id, name}` → `{}`: the name the app
  shows instead of the shell's title; `""` shows the title again. Kept by
  restart.
- `POST /_remote/terminal/configure` `{id, name, cwd, cmd}` → `{}`: saves
  it with its name, folder `cwd` (relative to the workspace's folder; 400 if no such folder)
  and startup command `cmd` (may be `""`). Its restarts, and each jmpdsk
  start before any browser connects, run a new shell in `cwd` with `cmd`
  typed in, so Ctrl+C leaves the shell. If `cwd` is gone: in the
  workspace's folder, without `cmd`. It keeps its id, so its tabs find it again. `{id}` alone: not
  configured any more.
- `POST /_remote/terminal/close` `{id}` → `{}`: SIGHUP to the shell's
  process group, SIGKILL after 2 s. No longer saved.
- `GET /_remote/terminal/list` → `[{id, name, title, cwd, exit, started, conf}]`,
  oldest first: `name` as renamed (else `""`), `title` the shell's last OSC
  0/2 title (else `""`), `cwd` its folder as of its last output (Linux;
  elsewhere the first one's), `exit` as below, `started` Unix time (of
  this server's run), `conf` `{cwd, cmd}` if configured,
  else `null`.
- `POST /_remote/terminal/watch` `{stream, id, at?, started?}` → `{}`: the
  `/_events` stream `stream` (its `?stream=`) follows terminal `id` from byte
  `at`, from 0 when `started` (that of the output the client has) is not the
  terminal's; without `at` it stops. 404 when no such stream is open: watch again on the
  stream's open event (a reconnect is a new stream). The stream's `terminal`
  events, per watched terminal: its state first and on every change, then its
  output from the offset, ~50 events/s at most, up to 256 KB each:

```json
{"id": "<id>", "exit": null, "started": 1765630000.5}
                                       // running; the exit code once it
                                       // exited (128 + n: killed by signal n)
{"id": "<id>", "at": 1024, "data": "<base64>"}  // output from byte at
{"id": "<id>", "gone": true}           // closed, or this server never had it
```

`at` is past the asked offset when that much output is no longer kept.
The app keeps each terminal's output in IndexedDB (`jmpdsk-terminals`,
about the last 100,000 lines) and asks from where it ends; a new `started`
clears it.
Of the windows showing a terminal only the one with the focus sends input,
so a query (cursor position, colors) gets one answer.

## Agents

Each kind of agent is a file (or package) in `jmpdsk/agents/`, found at
start. The workspace file's `agents` names the ones to use and holds their
settings; without it, the ones with `DEFAULT`. `agents.config(ID)` reads an
agent's settings fresh. An agent provides:

- `ID`, `NAME`: its id (`agent` in `/_agents`, the key in the workspace
  file) and display name. `DEFAULT`: used without `agents`.
- `MODES`: permission modes `mode` takes, the default first; `[]` for none.
- `setup()`: once at start: read state from disk, start threads.
- `listing()` → `{sessions, archived, mine?}`: as in `/_agents`, without
  `agent`.
- `owns(id)` → true when session (or archived session) `id` is its own.
- `read_log(path, first, n)` → the `/_log` body, or `None` when the file is
  not its own.
- `HOOKS`: `{"/_<path>": f(body)}`, the POST paths it takes events on;
  each answers an empty 200.
- `ask(body)` (optional) → `{session, agent, tool, inp}` for a hook's
  approval request (`/_approvals/ask`) to list, else `None`. Its own asks go
  to `approvals.add`, answered through a callback.
- `POST`, `GET`: remote actions, `{name: f(q)}`. A POST one returns
  `(code, body)`, a GET one the body. Their names are its `actions`. The
  app uses `send`, `stop`, `stop_agent`, `cancel`, `retry`, `answer`, `new`,
  `archive`, `restore`, `delete`, `account`, `login`, `logout`, `commands` and
  `models`, and only those an agent has.
- `runs()` → its sessions' turn state, as in `/_remote/runs`.
- `usage()` → `{plan, usage?, tokens?, windows?, login?, accounts?,
  account?}`, as in `agents[]`. The header shows `login`, `usage.limits`
  bars when `plan`, and `tokens` totals unless `plan` is the only account.

`listing`, `usage`, `runs` and the `HOOKS` functions run holding
`core.cond`; call `core.bump('agents')` (or `'remote'`) after a change
made outside them. Claude Code is `jmpdsk/agents/claude_code/`.
