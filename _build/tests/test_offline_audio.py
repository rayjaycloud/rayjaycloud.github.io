"""Second offline check: with the network off and the server stopped, the saved recording's audio is read back from
the phone's storage and decoded, the Sampler can play it, the fonts in use are the bundled ones, and screenshots of
My songs and the Sampler (mid-recording) look right on a phone-sized screen."""
import asyncio, http.server, sys, threading, functools
from playwright.async_api import async_playwright

SITE, PORT = sys.argv[1], 8767
errors = []


async def tool(p, label):
    await p.evaluate("l => [...document.querySelectorAll('#tnav button')].find(b => b.textContent.trim() === l).click()", label)
    await p.wait_for_timeout(900)


async def main():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=SITE)
    http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, accept_downloads=True, permissions=['microphone'])
        p = await ctx.new_page()
        p.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        p.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
        await p.goto(f'http://127.0.0.1:{PORT}/')
        await p.evaluate("navigator.serviceWorker.ready")
        await p.wait_for_timeout(800)
        await tool(p, 'Sampler')
        await p.evaluate("document.getElementById('smRec').click()")
        await p.wait_for_timeout(1800)
        await p.screenshot(path='/tmp/bb_sampler_rec.png')
        await p.evaluate("document.getElementById('smRec').click()")
        await p.wait_for_function("document.getElementById('smMsg').textContent.includes('then Save')", timeout=10000)
        await p.evaluate("document.getElementById('smSave').click()")
        await p.wait_for_function("document.getElementById('smMsg').textContent.startsWith('Saved')", timeout=10000)
        await p.evaluate("document.getElementById('demoBtn').click()")
        await p.wait_for_timeout(100)
        await p.evaluate("const b = document.getElementById('demoBtn'); if (b.textContent.includes('again')) b.click()")
        await p.fill('#songName', 'Night drive')
        await p.evaluate("document.getElementById('saveBtn').click()")
        await p.wait_for_function("document.querySelectorAll('#libList .libitem').length === 1", timeout=8000)

        srv.shutdown(); srv.server_close()
        await ctx.set_offline(True)
        await p.reload()
        await p.wait_for_function("document.querySelectorAll('#libList .libitem').length === 1", timeout=8000)
        loaded = await p.evaluate("document.fonts.ready.then(() => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/\"/g, '') + ' ' + f.weight))")
        print('fonts loaded offline:', sorted(set(loaded)))
        dur = await p.evaluate("""async () => {
          const d = await new Promise((ok) => { const r = indexedDB.open('busta-beat'); r.onsuccess = () => ok(r.result); });
          const docs = await new Promise((ok) => { const q = d.transaction('docs').objectStore('docs').getAll(); q.onsuccess = () => ok(q.result); });
          d.close();
          const smp = docs.find((x) => x.parent.endsWith('/samples'));
          const r = await window.BBLocal.res(smp.data.asset);
          const buf = await new OfflineAudioContext(1, 1, 48000).decodeAudioData(await r.arrayBuffer());
          return [smp.data.fmt, r.headers.get('Content-Type'), +buf.duration.toFixed(2)];
        }""")
        print('recording read back offline (format, type, seconds):', dur)
        await tool(p, 'Sampler')
        await p.evaluate("document.querySelector('#smList button').click()")
        await p.wait_for_timeout(1200)
        await p.evaluate("document.getElementById('smPlay').click()")
        await p.wait_for_timeout(300)
        print('sampler play button offline:', await p.evaluate("document.getElementById('smPlayT').textContent"))
        await p.wait_for_timeout(2500)
        await tool(p, 'My songs')
        await p.screenshot(path='/tmp/bb_songs.png')
        await b.close()
    print('ERRORS:', errors or 'none')


asyncio.run(main())
