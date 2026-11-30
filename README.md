# BUSTA BEAT

A phone-first studio for making electronic music. Open https://rayjaycloud.github.io/ on an Android phone in Chrome and choose
**Install app** (or **Add to Home screen**). After the first visit it works with no connection.

- The app page (`index.html`) is the same page as BUSTA BEAT on claude.ai, built for installing by `_build/build_standalone.py`.
- `bb-local.js` keeps songs and samples on the phone. `sw.js` keeps the app's files on the phone.
- Songs move between claude.ai and the installed app with **My songs → Back up** and **Import a song file**.

To rebuild after the claude.ai page changes: `python3 _build/build_standalone.py index-from-claude.html site/`,
then copy `site/` over the top of this folder (keeping `_build/` and `README.md`).
