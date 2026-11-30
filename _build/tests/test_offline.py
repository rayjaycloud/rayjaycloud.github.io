"""Offline test of the installed BUSTA BEAT build in headless Chrome.
Serves site/ on localhost, lets the service worker install, records from a fake microphone, saves a sample and a
song, backs the song up, then cuts the network AND stops the server and reopens the app: it must load, show its
fonts, list the song, and play the sample from the phone's storage. Finally deletes everything and imports the
backup."""
import asyncio, http.server, json, os, sys, threading, functools
from playwright.async_api import async_playwright

SITE = sys.argv[1]
PORT = 8765
errors = []


def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=SITE)
    http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


async def click(p, id_, twice=False):
    await p.evaluate("id => document.getElementById(id).click()", id_)
    if twice:
        await p.wait_for_timeout(80)
        await p.evaluate("id => document.getElementById(id).click()", id_)


async def txt(p, id_):
    return await p.evaluate("id => document.getElementById(id).textContent", id_)


async def main():
    srv = serve()
    url = f'http://127.0.0.1:{PORT}/'
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=[
            '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(viewport={'width': 400, 'height': 860}, accept_downloads=True, permissions=['microphone'])
        p = await ctx.new_page()
        p.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        p.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
        await p.goto(url)
        await p.evaluate("navigator.serviceWorker.ready")
        await p.reload()
        ctl = await p.evaluate("!!navigator.serviceWorker.controller")
        print('service worker controls page:', ctl)
        await p.wait_for_function("document.getElementById('libEmpty').textContent.includes('No saved songs')", timeout=8000)
        print('library hint:', await txt(p, 'libHint'))

        # record from the fake microphone
        await click(p, 'smRec')
        await p.wait_for_function("document.getElementById('smRec').textContent.includes('Stop')", timeout=5000)
        await p.wait_for_timeout(2600)
        print('while recording:', await txt(p, 'smTitle'), '|', await txt(p, 'smLen'))
        await click(p, 'smRec')
        await p.wait_for_function("document.getElementById('smMsg').textContent.includes('then Save')", timeout=10000)
        print('after recording:', await txt(p, 'smTitle'), '|', await txt(p, 'smLen'), '|', await txt(p, 'smMsg'))
        await click(p, 'smSave')
        await p.wait_for_function("document.getElementById('smMsg').textContent.startsWith('Saved')", timeout=10000)
        print('sample saved:', (await txt(p, 'smMsg'))[:60])
        await click(p, 'smToSong')
        await p.wait_for_timeout(400)

        # save the song
        await p.fill('#songName', 'Offline jam')
        await click(p, 'saveBtn')
        await p.wait_for_function("document.querySelectorAll('#libList .libitem').length === 1", timeout=8000)
        print('song list:', await p.evaluate("[...document.querySelectorAll('#libList strong')].map(x => x.textContent)"))

        # back up
        async with p.expect_download() as dl:
            await p.evaluate("document.querySelector('#libList [data-bak]').click()")
        d = await dl.value
        path = '/tmp/bb_backup.json'
        await d.save_as(path)
        bk = json.load(open(path))
        print('backup:', d.suggested_filename, '| song:', bk['song']['name'], '| samples:', len(bk['samples']), bk['samples'][0]['fmt'] if bk['samples'] else '', len(bk['samples'][0]['data']) if bk['samples'] else 0, 'chars')
        await p.wait_for_timeout(300)
        print('lib message:', await txt(p, 'libMsg'))

        # fully offline: no network, no server
        srv.shutdown(); srv.server_close()
        await ctx.set_offline(True)
        await p.reload()
        await p.wait_for_function("document.querySelectorAll('#libList .libitem').length === 1", timeout=8000)
        fonts = await p.evaluate("document.fonts.ready.then(() => ['Michroma','VT323','Permanent Marker','Barlow Condensed','Inter','Silkscreen'].map(f => f + ':' + document.fonts.check('600 16px \"' + f + '\"')))")
        print('offline reload ok · fonts:', fonts)
        print('offline song list:', await p.evaluate("[...document.querySelectorAll('#libList strong')].map(x => x.textContent)"))
        await p.evaluate("document.querySelector('#libList [data-load]').click()")
        await p.wait_for_timeout(200)
        await p.evaluate("const b = document.querySelector('#libList [data-load]'); if (b && b.textContent.includes('Tap again')) b.click()")
        await p.wait_for_timeout(1500)
        smlist = await p.evaluate("[document.getElementById('smCount').textContent, ...[...document.getElementById('smList').children].map(x => x.textContent.slice(0, 50))]")
        print('offline sample list:', smlist)
        print('timeline offline:', await p.evaluate("document.getElementById('ptPanel').textContent.includes('Missing sample') ? 'MISSING sample' : 'sample found'"))
        # the sampler can open and show the saved recording from phone storage
        await p.evaluate("const b = document.querySelector('#smList button'); b && b.click()")
        await p.wait_for_timeout(1500)
        print('offline sampler:', await txt(p, 'smTitle'), '|', await txt(p, 'smLen'))
        # play the song in Song mode for a moment without errors
        await p.evaluate("const m = document.querySelector('[data-mode=song]'); m && m.click(); document.getElementById('play').click()")
        await p.wait_for_timeout(1500)
        await p.evaluate("document.getElementById('stop').click()")

        # import: wipe phone storage, then bring the song back from the file
        await p.evaluate("""async () => { const d = await new Promise((ok) => { const r = indexedDB.open('busta-beat'); r.onsuccess = () => ok(r.result); });
          const t = d.transaction(['docs', 'blobs'], 'readwrite'); t.objectStore('docs').clear(); t.objectStore('blobs').clear();
          await new Promise((ok) => { t.oncomplete = ok; }); d.close(); }""")
        await p.reload()
        await p.wait_for_function("document.getElementById('libEmpty').textContent.includes('No saved songs')", timeout=8000)
        await p.set_input_files('#libFile', path)
        await p.wait_for_function("document.querySelectorAll('#libList .libitem').length === 1", timeout=10000)
        await p.wait_for_timeout(800)
        print('after import:', await txt(p, 'libMsg'))
        print('imported samples:', await p.evaluate("[document.getElementById('smCount').textContent, ...[...document.getElementById('smList').children].map(x => x.textContent.slice(0, 50))]"))
        print('timeline after import:', await p.evaluate("document.getElementById('ptPanel').textContent.includes('Missing sample') ? 'MISSING sample' : 'sample found'"))
        print('song name now:', await p.input_value('#songName'))
        await p.screenshot(path='/tmp/bb_songs.png')
        await b.close()
    print('ERRORS:', errors or 'none')


asyncio.run(main())
