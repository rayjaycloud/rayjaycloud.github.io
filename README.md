# BUSTA BEAT

A phone-first studio for making electronic music. Open https://rayjaycloud.github.io/ on an Android phone in Chrome
and choose **Install app** (or **Add to Home screen**). After the first visit it works with no connection.

This repo is the only home of BUSTA BEAT now. The older copy on claude.ai is frozen; its songs come over with
**My songs → Back up** there and **Songs → Import a song file** here.

## Changing the app
- `index.html` is the whole app (markup, styles and code in one file). Edit it here.
- `bb-local.js` keeps songs and samples on the phone (IndexedDB) and registers the service worker. The app was first
  written for claude.ai, so it still talks to storage through `claude.use(...)`, which this file answers.
- After any change, run `python3 _build/release.py`. It rewrites `sw.js` with a new version, so installed copies
  update the next time they open online. Then commit and push to `main`; GitHub Pages publishes it.
- `_build/standalone/sw.js` is the service worker template, `_build/make_icons.py` draws the icons, and
  `_build/tests/` holds headless Chrome checks (run with the repo folder as the argument).
