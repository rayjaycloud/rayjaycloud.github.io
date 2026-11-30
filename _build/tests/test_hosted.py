"""The claude.ai build (index.html) with a stand-in for claude.ai's storage: Record still hands over to the phone's
recorder, a backup made by the installed app imports (song and sample), the sample plays through the /_blob/ path,
and backing the song up again gives the same audio back."""
import asyncio, http.server, json, sys, threading, functools
from playwright.async_api import async_playwright

ROOT, BACKUP, PORT = sys.argv[1], sys.argv[2], 8768
errors = []
shim = open(ROOT + '/standalone/bb-local.js').read()
mock = shim + """
;(() => { window.BB_STANDALONE = false; const res = window.BBLocal.res; delete window.BBLocal;
  const of = window.fetch.bind(window);
  window.fetch = (u, o) => (typeof u === 'string' && u.startsWith('/_blob/') ? res(u.slice(7)) : of(u, o)); })();
"""


async def main():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, accept_downloads=True)
        await ctx.add_init_script(mock)
        await ctx.route('https://fonts.googleapis.com/**', lambda r: r.abort())
        p = await ctx.new_page()
        p.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        p.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' and 'ERR_FAILED' not in m.text else None)
        await p.goto(f'http://127.0.0.1:{PORT}/index.html')
        await p.wait_for_function("document.getElementById('libEmpty').textContent.includes('No saved songs')", timeout=8000)
        print('standalone flag:', await p.evaluate("!!window.BB_STANDALONE"), '| hint:', await p.evaluate("document.getElementById('libHint').textContent"))
        print('record button:', await p.evaluate("document.getElementById('smRec').getAttribute('aria-label')"))
        picked = await p.evaluate("""() => new Promise((ok) => { const i = document.getElementById('smCap'); const o = i.click.bind(i);
            i.click = () => { i.click = o; ok('opened the phone recorder picker'); }; document.getElementById('smRec').click(); setTimeout(() => ok('picker NOT opened'), 1500); })""")
        print('record tap:', picked)
        await p.set_input_files('#libFile', BACKUP)
        await p.wait_for_function("document.querySelectorAll('#libList .libitem').length === 1", timeout=10000)
        await p.wait_for_timeout(1000)
        print('import:', await p.evaluate("document.getElementById('libMsg').textContent"))
        print('timeline:', await p.evaluate("document.getElementById('ptPanel').textContent.includes('Missing sample') ? 'MISSING sample' : 'sample found'"))
        await p.evaluate("document.querySelector('#smList button').click()")
        await p.wait_for_timeout(1200)
        await p.evaluate("document.getElementById('smPlay').click()")
        await p.wait_for_timeout(300)
        print('sampler play:', await p.evaluate("document.getElementById('smPlayT').textContent"), '|', await p.evaluate("document.getElementById('smTitle').textContent"))
        async with p.expect_download() as dl:
            await p.evaluate("document.querySelector('#libList [data-bak]').click()")
        d = await dl.value
        await d.save_as('/tmp/bb_backup2.json')
        a, z = json.load(open(BACKUP)), json.load(open('/tmp/bb_backup2.json'))
        print('round trip: same sample id', a['samples'][0]['id'] == z['samples'][0]['id'], '| same audio', a['samples'][0]['data'] == z['samples'][0]['data'],
              '| same song tracks', json.dumps(a['song']['tracks']) == json.dumps(z['song']['tracks']))
        # importing the same file again reuses the sample instead of copying it
        await p.set_input_files('#libFile', BACKUP)
        await p.wait_for_function("document.querySelectorAll('#libList .libitem').length === 2", timeout=10000)
        await p.wait_for_timeout(500)
        print('import again:', await p.evaluate("document.getElementById('libMsg').textContent"), '| samples:', await p.evaluate("document.getElementById('smCount').textContent"))
        # a file that isn't a backup
        await p.set_input_files('#libFile', files=[{'name': 'x.json', 'mimeType': 'application/json', 'buffer': b'{"a":1}'}])
        await p.wait_for_timeout(500)
        print('wrong file:', await p.evaluate("document.getElementById('libMsg').textContent"))
        await b.close()
    print('ERRORS:', errors or 'none')


asyncio.run(main())
