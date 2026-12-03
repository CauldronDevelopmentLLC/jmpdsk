# jmpdesk HTTP API

`jmpdesk serve [workspace.json] [--remote] [--port N] [--host H]
[--public-name N] [--cert F --key F] [--http [--insecure]]` serves one
workspace over HTTPS on 127.0.0.1 (default port: the workspace's `port`, else
8253). JSON bodies and responses. `Cache-Control: no-store` everywhere.

## Auth

Every request needs one of:

- `Authorization: Bearer <token>`: scripts and hooks.
- The session cookie `jmpdesk-<port>`: browsers. `GET <any path>?token=<token>`
  sets it (`HttpOnly; Secure; SameSite=Strict; Path=/`, 400 days) and answers
  302 to the same URL without `token`.

Else 401 with a short HTML page. A wrong `?token=` is a 401 even with a valid
cookie. The cookie is an HMAC of the token with a server secret: a new token
(`jmpdesk token --new`) ends every session, also on a running server, and
ends open SSE streams. A POST with the cookie also needs `Origin` (else
`Referer`) to be the server's own origin (`https://<Host>`), else 403.
Bearer requests need no `Origin`.

Files in `$JMPDESK_CONFIG`, else `~/.config/jmpdesk/` (0700, files 0600):
`token`, `secret`, and the self-signed `cert.pem`, `key.pem` (made once with
`openssl`: EC P-256, 10 years, SAN: the public name, `localhost`,
`127.0.0.1`, the `--host` IP). `--cert`/`--key` use other files instead. TLS
1.2 or later. `--http`: plain HTTP, only on a loopback `--host` unless
`--insecure`; the cookie then has no `Secure`.

- `jmpdesk serve` prints `jmpdesk at https://<name>:<port>/?token=<token>
  certificate SHA-256 <fingerprint>`. `<name>`: `--public-name`, else
  `localhost` for a loopback `--host`, else the host name.
- `jmpdesk url [same options]` prints that line without starting.
- `jmpdesk token [--new]` prints the token; `--new` replaces it.

## Workspace

Default file `~/projects/jmpdesk.json`; paths are relative to `projects`:

```json
{"title": "CAMotics", "projects": "~/projects",
 "docs": ["camotics-online/docs", "jmpsaas/design"],
 "progress": "camotics-online/docs/progress.json", "port": 8253}
```

The server watches the file; edits change the mounts without a restart
(`port` needs one).

## Static paths

- `/<doc path>/...`: each doc folder, e.g. `/camotics-online/docs/plan.html`,
  `/jmpsaas/design/email.html`. A folder URL serves its `index.html` or
  `plan.html`. Served HTML gets the live-reload script (below) unless the
  URL contains `noreload`.
- `/_/widgets.js`, `/_/widgets.css`, `/_/agents.js`, `/_/agents.html`: the
  shared widgets. `/_/progress.json`: the workspace's progress file.
- `/`: the app (`app/dist/`). Other paths under `/` that are not a file in
  `app/dist/` and have no extension get `app/dist/index.html` (history
  routing). Without `app/dist/`, `/` redirects to the first doc folder.

## GET /_workspace

```json
{"title": "CAMotics", "docs": [
  {"project": "camotics-online", "path": "camotics-online/docs",
   "url": "/camotics-online/docs/",
   "docs": [{"url": "/camotics-online/docs/plan.html", "title": "..."}]}]}
```

`title` is the page's `<title>`, else its file name. Docs in subfolders are
included (`/camotics-online/docs/engine/x.html`), sorted by URL.

## GET /_docs

`["/camotics-online/docs/plan.html", ...]`: every served HTML page.

## GET /_events (SSE)

- Unnamed (`onmessage`): `["/camotics-online/docs/plan.html", ...]`, the URLs
  of changed files. A widgets file or the progress file also appears under
  `/_/`. Live reload reloads a page when one of them is the page or a
  resource it loaded, and keeps its scroll position.
- `workspace`: the `/_workspace` body, when a doc is added, removed or
  retitled, or the workspace file changes.
- `agents` (only with `?agents`): the `/_agents` body on every change.
- `: ping` every 15 s. No event on connect: fetch the GETs first.

The injected script stores its EventSource in `window.DOCS_EVENTS`.

## Agents

Claude Code hooks (`bin/hook`) POST to `/_hook` (all events), the
statusLine command (`bin/statusline`) POSTs to `/_statusline`,
`bin/status "<name>" "<line>"` POSTs `name`, `line` (form encoded) to
`/_status`. Each answers an empty 200. All three send the token as a bearer
token to `$JMPDESK_URL`, else `https://localhost:$JMPDESK_PORT` (8253), and
trust the self-signed `cert.pem` if there is one.

### GET /_agents

```json
{"sessions": [{"id", "path", "cwd", "repo", "title", "started", "last",
   "state": "idle|working|ended", "tool": {"name", "input"} | null,
   "busy": epoch s | null, "model", "ctx", "keep"?, "timers": [...],
   "agents": [{"id", "path", "started", "last", "finished", "stopped",
     "desc", "type", "tool", "busy", "model", "ctx"}]}],
 "archived": [{"id", "path", "cwd", "repo", "title", "started", "last",
   "state": "archived", "agents": []}],
 "status": {"<name>": [[epoch s, "line"], ...]},   // last 5 per name
 "usage": {"limits": [{"kind", "group", "percent", "severity", "resets_at",
   "model"}], "updated"},
 "windows": {"<model id>": context window tokens},
 "tokens": {"five_hour": {"calls", "input", "cached", "output"}, "seven_day": {...}},
 "remote": false, "mine": ["<session id>", ...]}
```

Times are epoch seconds. Sessions: last 24 h, plus `keep` ones. `busy`: when
the running tool call started (PreToolUse without PostToolUse yet).
`stopped`: an unfinished agent that died with its session's process (a
SessionStart or SessionEnd came, or it has been silent for 10 min at start).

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

### GET /_log?path=<transcript>&offset=<n>

`{offset, size, lines: [{type, t, message, ask?}]}`. `offset` < 0 (default):
the last 200 records. User and assistant records, without `isMeta` ones. A
`system` record with subtype `local_command` (a slash command's output, e.g.
`/usage`) comes as `{type: "user", t, message: {content: "<text>"}}`; the
text holds `<command-name>`, `<command-args>` or `<local-command-stdout>`
tags. Only `.jsonl` under `~/.claude/projects` or
`~/.claude/archive`.

### GET /_image?path=<file>

An image file under the projects folder or `/tmp/claude-<uid>/`.

## Remote mode (`--remote`)

The server drives Claude Code sessions through the Claude Agent SDK
(`.venv`; `bin/jmpdesk` re-runs itself under that Python). One long-lived
SDK client (one `claude` process) per session: the first turn starts it and
it stays until jmpdesk exits or the session is archived. Each new prompt goes
to it. Background agents and timers live in that process, so their
completions and timer fires start turns by themselves; those stream like any
other turn. At most one turn per session runs at a time. Without
`--remote` every `/_remote/*` path is 404. Auth as above.

### State in /_agents (all modes)

- `remote`: `true` in remote mode.
- `mine`: ids of sessions this server has driven since it started.
- Sessions this server runs a turn for are `working`, then `idle`. New
  sessions have `keep: true` and are listed even when older than 24 h;
  restored ones too.
- `archived[]`: every session under `~/.claude/archive/<project dir>/`, not
  in `sessions`. `/_log` reads these too.

### GET /_remote/events (SSE)

Unnamed events, each the whole turn state, on every change (at most ~10/s
while text streams), the first one on connect; `: ping` every 15 s:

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
- Question asked: a new key in `asks` (the tool_use id). Answered or
  declined: the key leaves.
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
`~/.cache/jmpdesk/queue.json`; on start, every message not in the transcript
is `queued` again and sent.

### POST

Errors: `{"error": "..."}` with 400/404/409/500.

- `/_remote/send` `{id, prompt, model?, effort?, mode?, force?}` →
  `{id, qid}`. Queues the prompt for session `id`, resumed in its cwd, also
  while a turn runs: then it goes into that turn at once, for steering (the
  CLI reads it at its next step and records it as a `queued_command`
  attachment), and the options are not applied. `model`: alias or id; `effort`: low, medium, high,
  xhigh, max (a new effort restarts the session's client, which ends its
  background agents and timers); `mode`: default, acceptEdits, plan, auto,
  dontAsk, bypassPermissions (default bypassPermissions). The options apply
  when the message goes out. 409 `{"warn": "recent"}` when the session was
  not driven by this server and had a hook event or transcript write in the
  last 3 minutes: confirm, then resend with `force: true`.
- `/_remote/new` `{cwd, prompt, model?, effort?, mode?}` → `{id, qid}`. A
  new session in directory `cwd`; it is in `sessions` at once.
- `/_remote/cancel` `{id, qid}` → `{}`. Removes a `queued` or `failed`
  message. 404 when it is not one.
- `/_remote/retry` `{id, qid}` → `{}`. Queues a `failed` message again, in
  its place. 404 when it is not one.
- `/_remote/answer` `{id, ask, answers?, notes?, deny?}` → `{}`.
  AskUserQuestion: `answers` maps each question text to the chosen label,
  labels joined with ", " for multiSelect, or the "Other" text; `notes` maps
  question text to a note. Tool approval: `{}` allows. `deny: true` declines
  a question or denies a tool. 404 when the ask is gone.
- `/_remote/stop` `{id}` → `{}`. Interrupts the turn and denies open asks.
  The client, its background agents and timers stay. 404 when no turn runs.
- `/_remote/archive` `{id}` → `{}`. Moves `<id>.jsonl` and `<id>/` to
  `~/.claude/archive/<project dir>/`. 409 while a turn runs; ends the
  session's client first; never overwrites.
- `/_remote/restore` `{id}` → `{}`. Moves an archived session back. 409 if
  the original path exists.

### GET

- `/_remote/dirs` → `["<projects>/<dir>", ...]`: the workspace's projects.
- `/_remote/commands?cwd=<dir>` → `[{name, description, hint}]`: the slash
  commands the CLI offers there, without a model call; cached per directory.
  Insert as `/<name> `.
- `/_remote/models?cwd=<dir>` → `[{value, model, name, description, efforts}]`:
  the models the CLI offers (value: alias or id to send as `model`; model: the
  version it resolves to; efforts: supported effort levels). Same cache.
