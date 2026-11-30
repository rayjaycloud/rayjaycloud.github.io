"""Stamp a new release of BUSTA BEAT after editing the app in this repo.

python3 _build/release.py

index.html at the top of this repo is the app's source (it used to be built from the claude.ai version, which is
now frozen). This rewrites sw.js with the list of the app's files and a version made from their contents, so phones
that have the app installed pick up the change the next time they open it online. Run it before every commit."""
import hashlib, json, os

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_TOP = {'_build', '.git', '.github', 'README.md', '.nojekyll', 'sw.js'}

files = ['./']
for d, dirs, names in os.walk(root):
    rel_d = os.path.relpath(d, root)
    if rel_d == '.':
        dirs[:] = sorted(x for x in dirs if x not in SKIP_TOP)
        names = [n for n in names if n not in SKIP_TOP]
    else:
        dirs.sort()
    for n in sorted(names):
        files.append(os.path.normpath(os.path.join(rel_d, n)) if rel_d != '.' else n)

h = hashlib.sha256()
for f in sorted(files[1:]):
    h.update(f.encode()); h.update(open(os.path.join(root, f), 'rb').read())
version = h.hexdigest()[:12]
tpl = open(os.path.join(root, '_build/standalone/sw.js')).read()
sw = tpl.replace("'__VERSION__'", repr(version)).replace('__FILES__', json.dumps(files))
open(os.path.join(root, 'sw.js'), 'w').write(sw)
print('release', version, '·', len(files), 'files')
