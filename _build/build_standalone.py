"""Build the installable, offline BUSTA BEAT from the same page that runs on claude.ai.

python3 build_standalone.py index.html site/

The page is the same; the build only changes its <head>: fonts come from files beside it instead of Google Fonts,
it links the app manifest and icons, and loads bb-local.js (storage on the phone, service worker) before the app.
sw.js gets a version made from every file's contents, so a phone picks up a new version once it's online."""
import hashlib, json, os, shutil, sys

src, out = sys.argv[1], sys.argv[2].rstrip('/')
here = os.path.dirname(os.path.abspath(__file__))
sa = os.path.join(here, 'standalone')
WANT = {  # family: (package, weights)
    'Barlow Condensed': ('barlow-condensed', [500, 600, 700]),
    'Inter': ('inter', [400, 500, 600]),
    'Michroma': ('michroma', [400]),
    'Permanent Marker': ('permanent-marker', [400]),
    'VT323': ('vt323', [400]),
    'Silkscreen': ('silkscreen', [400, 700]),
}
LATIN = ('U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,'
         'U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD')

if os.path.exists(out):
    shutil.rmtree(out)
os.makedirs(out + '/fonts')
shutil.copytree(sa + '/icons', out + '/icons')
shutil.copy(sa + '/bb-local.js', out + '/bb-local.js')
open(out + '/.nojekyll', 'w').close()

css = ['/* BUSTA BEAT fonts, kept beside the app so it looks right with no connection. From Fontsource (SIL OFL). */']
for fam, (pkg, weights) in WANT.items():
    for w in weights:
        f = f'{pkg}-latin-{w}-normal.woff2'
        shutil.copy(f'{sa}/fonts/{f}', f'{out}/fonts/{f}')
        css.append(f"@font-face{{font-family:'{fam}';font-style:normal;font-weight:{w};font-display:swap;src:url({f}) format('woff2');unicode-range:{LATIN}}}")
open(out + '/fonts/fonts.css', 'w').write('\n'.join(css) + '\n')

page = open(src, encoding='utf-8').read()
old_fonts = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
             '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=Inter:wght@400;500;600&family=Michroma&family=Permanent+Marker&family=VT323&family=Silkscreen:wght@400;700&display=swap">\n')
assert page.count(old_fonts) == 1, 'font links changed'
head = ('<link rel="stylesheet" href="fonts/fonts.css">\n'
        '<link rel="manifest" href="manifest.webmanifest">\n'
        '<meta name="theme-color" content="#1A1411">\n'
        '<meta name="mobile-web-app-capable" content="yes">\n'
        '<link rel="icon" type="image/png" sizes="32x32" href="icons/favicon-32.png">\n'
        '<script src="bb-local.js"></script>\n')
page = page.replace(old_fonts, head)
assert 'https://fonts.g' not in page
open(out + '/index.html', 'w', encoding='utf-8').write(page)

manifest = {
    'name': 'BUSTA BEAT', 'short_name': 'BUSTA BEAT', 'id': './', 'start_url': './', 'scope': './',
    'description': 'A studio for making electronic music: drums, synth, bass, pads, a sampler and a song timeline.',
    'display': 'standalone', 'background_color': '#1A1411', 'theme_color': '#1A1411', 'categories': ['music'],
    'icons': [
        {'src': 'icons/icon-192.png', 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any'},
        {'src': 'icons/icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
        {'src': 'icons/icon-maskable-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
    ],
}
open(out + '/manifest.webmanifest', 'w').write(json.dumps(manifest, indent=2) + '\n')

files = ['./']
for root, _, names in os.walk(out):
    for n in sorted(names):
        rel = os.path.relpath(os.path.join(root, n), out)
        if rel in ('.nojekyll', 'sw.js') or rel.startswith('.git'):
            continue
        files.append(rel)
h = hashlib.sha256()
for f in sorted(files[1:]):
    h.update(f.encode()); h.update(open(os.path.join(out, f), 'rb').read())
version = h.hexdigest()[:12]
sw = open(sa + '/sw.js').read().replace("'__VERSION__'", repr(version)).replace('__FILES__', json.dumps(files))
open(out + '/sw.js', 'w').write(sw)
print('built', out, 'version', version, len(files), 'files')
