# jmpdsk notes extension

Issues on any page of the sites you list, kept in jmpdsk's issues (`/_issues`).
Chromium, MV3.  See `docs/notes.html` for the page UI and `docs/issues.html`
("Extension") for the issues.  A site must also be listed under a repo's `sites`
in the workspace's `repos` key.

## Install

1. Open the jmpdsk URL (default https://localhost:8253) once in the browser and
   accept its self-signed certificate.  Without that, every call from the
   extension fails.
2. Go to `chrome://extensions`, turn on Developer mode, *Load unpacked* and
   pick this folder.
3. Open the extension's *Details*, then *Extension options*.  Set the jmpdsk
   URL, the token (in `~/.config/jmpdsk/token`) and the sites, `host[:port]` one per line, e.g. `localhost:3000`.  Save and
   allow access to all sites: screenshots need it.  The scripts still run only
   on the listed sites.

Reload open pages of a site after adding it.

A `defaults.json` in this folder, e.g. `{"url": "http://localhost:8254", "token": "…"}`,
replaces the built-in defaults; saved options still win.
