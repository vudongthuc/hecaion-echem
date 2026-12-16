"""Builds the browser version of Hecaion: plain files for any web host, no server of our own and no Streamlit Cloud.

Visitors' browsers run the app themselves (Python compiled to WebAssembly: Pyodide, with stlite as the browser build of
Streamlit 1.50). hecaion.com serves the folder this script writes.

  python3 web/build.py          write public_release/hecaion.com/ and hecaion-web.zip next to it
  python3 web/build.py serve    the same, then open it at http://127.0.0.1:8090 (like the web host does)
  python3 web/build.py site     the same, then commit the folder to the branch "site" (only the website, no source code);
                                after `git push origin site` the web host takes the new version by itself
  python3 web/build.py packs    rebuild the library packs (only when a library changes), see make_packs.html

The web host must be connected to the branch "site", never to "main". After a change of the app only two files differ:
index.html and pack/app.bin.
web/vendor/ holds the runtime and the packs (about 100 MB, not in Git): stlite 1.1.0 (Apache-2.0), Pyodide 0.28.2
(MPL-2.0), Liberation and Carlito fonts (OFL).
"""
import base64
import gzip
import hashlib
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VENDOR = os.path.join(HERE, "vendor")
OUT = os.path.join(ROOT, "public_release", "hecaion.com")
APP = ("app.py", "ui", "echem", "assets", "sample_data")
PYODIDE = ("pyodide.mjs", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json",
           "libopenblas-0.3.26.zip")
PAGES = "data|about|eis|tplus|cv|lsv|tafel|gcd|gitt|state"


def read(*p, mode="rb"):
    with open(os.path.join(*p), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as fh:
        return fh.read()


def write(data, *p):
    path = os.path.join(*p)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"expected once, found {text.count(old)}: {old[:80]}")
    return text.replace(old, new)


def pack(files) -> bytes:
    """Gzipped tar of (name, bytes), the same bytes for the same content."""
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as gz, \
            tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name, data in files:
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            tar.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def clean_mpt(data: bytes) -> bytes:
    """An EC-Lab file without the folder paths, network addresses and serial numbers of its header."""
    data = re.sub(rb"(?m)^((?:Loaded Setting File|\s*Directory|\s*Host|Address) : )[^\r\n]*", rb"\1(removed)", data)
    return re.sub(rb"(?m)^((?:Run on channel|Device) : [^\r\n]*\(SN )[^)\r\n]*\)", rb"\1removed)", data)


def app_pack() -> bytes:
    names = subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "-z", *APP], cwd=ROOT).decode()
    names = sorted(n for n in names.split("\0") if n and os.path.exists(os.path.join(ROOT, n)))
    files = {n: clean_mpt(read(ROOT, n)) if n.endswith(".mpt") else read(ROOT, n) for n in names}
    files["app.py"] = files["app.py"].replace(b"\nimport streamlit as st\n", b"\nimport hecaion_web\nimport streamlit as st\n", 1)
    if b"import hecaion_web" not in files["app.py"]:
        raise SystemExit("app.py: no place for the speed-ups")
    files["hecaion_web.py"] = read(HERE, "speedups.py")
    return pack([("home/pyodide/" + n, data) for n, data in sorted(files.items())])


def runtime():
    """stlite's page script and worker, changed to use our packs, our addresses and our name."""
    js = read(VENDOR, "stlite", "index-oObf_K8p.js", mode="r")
    m = re.search(r'"data:(?:text|application)/javascript;base64,([A-Za-z0-9+/=]+)"', js)
    worker = base64.b64decode(m.group(1)).decode("utf-8")
    js = js[:m.start()] + '"worker.js" + (window.HECAION_QUERY || "")' + js[m.end():]
    js = once(js, "g.basePath ?? window.location.pathname", 'g.basePath ?? "/"')  # pages open at their own address
    js = once(js, "this.handleWebSocketMessage?.(k);",
              "for (const part of Array.isArray(k) ? k : [k]) this.handleWebSocketMessage?.(part);")  # see worker_head.js
    js = once(js, 'return d || "Streamlit";', 'return d || "Hecaion";')
    js = once(js, "source: `Made with Streamlit ${BA.current.streamlitVersion}`",
              "source: `[Software and font licences](/LICENSES.txt)`")
    js = js.replace('to Streamlit server"', 'to the app"')
    if js.count('"https://stlite.invalid/"') != 2:
        raise SystemExit("page links: the runtime has changed")
    js = js.replace('"https://stlite.invalid/"', 'window.location.origin + "/"')  # links that open in a new tab
    js, n = re.subn(r"(\n  (?:async )?checkSourceUrlResponse\([^)]*\) \{)", r"\1\n    return;", js)
    if n != 1:  # it looks for downloads and components on the web host, where they are not
        raise SystemExit("checkSourceUrlResponse: the runtime has changed")

    a = worker.index('"pyarrow": """') + len('"pyarrow": """')
    stand_in = worker[a:worker.index('"""', a)]  # stlite's stand-in for PyArrow, which has no browser build
    a = worker.index('await n.loadPackage("micropip");')
    b = worker.index("await n.runPythonAsync(`\nimport importlib\nimportlib.invalidate_caches()")
    worker = worker[:a] + (
        'i("Unpacking.");const __b=n.loadPackage("libopenblas",{messageCallback:()=>{}});__untar(n.FS,await __packs.site,"");'
        '__untar(n.FS,await __packs.app,"");console.debug("unpacked");await __b;const v=null;') + worker[b:]
    worker = once(worker, 'c({type:"event:loadFinished"})',
                  'c({type:"event:loadFinished"}),self.postMessage({type:"hecaion:timing",data:__log})')
    worker = once(worker, "await import(m)", '(await __packs.start,await import(__script("pyodide.mjs")))')
    worker = re.sub(r"//# sourceMappingURL=.*", "", worker)
    return js, read(HERE, "worker_head.js", mode="r") + worker, stand_in


def scheduler(js: str) -> str:
    """Pyodide's callback scheduler with one queue. It opens a channel per callback, and WebKit (Safari's engine, also
    inside other apps) does not keep the order of messages of different channels: the page then gets its parts in the
    wrong order and stops. In Safari itself it uses timers instead, which are slow."""
    return once(js, '!gt&&!Oe&&typeof globalThis.MessageChannel=="function"){let e=new MessageChannel;e.port1.onmessage='
                    '()=>{e.port1.onmessage=null,e.port1.close(),e.port2.close(),t()},e.port2.postMessage("")}',
                'typeof globalThis.MessageChannel=="function"){let q=globalThis.__queue;if(!q){q=globalThis.__queue=[];'
                'q.channel=new MessageChannel;q.channel.port1.onmessage=()=>{q.shift()()}}'
                'q.push(t);q.channel.port2.postMessage("")}')


def start_pack() -> bytes:
    """Pyodide itself, see worker_head.js."""
    files = {f: read(VENDOR, "pyodide", f) for f in PYODIDE}
    files["pyodide.asm.js"] = scheduler(files["pyodide.asm.js"].decode("utf-8")).encode("utf-8")
    return pack(files.items())


def site_pack(stand_in) -> bytes:
    """The library pack plus Streamlit (stlite's compiled wheel) and its browser glue."""
    files = []
    with tarfile.open(os.path.join(VENDOR, "site.tar.gz")) as tar:
        files += [(m.name, tar.extractfile(m).read()) for m in tar.getmembers()]
    sp = "lib/python3.13/site-packages/"
    for wh in ("streamlit-1.50.0-cp313-none-any.whl", "stlite_lib-0.1.0-py3-none-any.whl"):
        with zipfile.ZipFile(os.path.join(VENDOR, "stlite", "wheels", wh)) as z:
            files += [(sp + f, z.read(f)) for f in z.namelist() if not f.endswith("/")]
    files.append((sp + "pyarrow/__init__.py", stand_in.encode("utf-8")))
    files.append((sp + "pyarrow-0.0.1.dist-info/METADATA", b"Metadata-Version: 2.1\nName: pyarrow\nVersion: 0.0.1\n"))
    return pack(files)


HTACCESS = f"""# written by web/build.py
DirectoryIndex index.html
Options -Indexes
AddType text/javascript .js .mjs
AddType application/wasm .wasm
AddType application/octet-stream .bin
<IfModule mod_rewrite.c>
RewriteEngine On
# source code and measured data are no part of the website, should such files ever be left in this folder
RewriteRule \\.(pdf|py|md|mpt|dta|xlsx?|csv|docx|command|bat|toml|example)$ - [F,L]
RewriteRule ^(ui|echem|assets|sample_data|tests|web|Dockerfile|requirements\\.txt|packages\\.txt)(/|$) - [F,L]
# every page of the app has an address of its own (hecaion.com/eis): they are all the same file
RewriteRule ^({PAGES})/?$ index.html [L]
</IfModule>
<IfModule mod_deflate.c>
AddOutputFilterByType DEFLATE text/html text/css text/javascript application/javascript application/json application/wasm image/svg+xml
</IfModule>
<IfModule mod_headers.c>
<FilesMatch "\\.(js|mjs|css|wasm|bin|woff2|zip|json)$">
Header set Cache-Control "public, max-age=31536000, immutable"
</FilesMatch>
<FilesMatch "\\.html$">
Header set Cache-Control "no-cache"
</FilesMatch>
</IfModule>
"""


STUB = """<!DOCTYPE html>
<meta charset="utf-8"><title>Hecaion</title><meta name="robots" content="noindex">
<script>location.replace("/?page=PAGE" + location.search.replace("?", "&") + location.hash)</script>
"""


def build():
    js, worker, stand_in = runtime()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(VENDOR, "stlite"), os.path.join(OUT, "stlite"),
                    ignore=shutil.ignore_patterns("wheels", "*.map"))
    # browsers keep these files for a year, so a changed file gets a new name
    main = "main-" + hashlib.sha256(js.encode("utf-8")).hexdigest()[:10] + ".js"
    os.remove(os.path.join(OUT, "stlite", "index-oObf_K8p.js"))
    write(js, OUT, "stlite", main)
    for f in os.listdir(os.path.join(OUT, "stlite")):
        if f.endswith(".js"):
            text = read(OUT, "stlite", f, mode="r")
            if "index-oObf_K8p.js" in text:
                write(text.replace("index-oObf_K8p.js", main), OUT, "stlite", f)
    write(worker, OUT, "stlite", "worker.js")
    packs = {"start": start_pack(), "site": site_pack(stand_in), "app": app_pack(), "export": read(VENDOR, "export.tar.gz")}
    info = {"page": main[5:-3], "worker": hashlib.sha256(worker.encode("utf-8")).hexdigest()[:10]}
    for k, data in packs.items():
        write(data, OUT, "pack", k + ".bin")
        info[k] = hashlib.sha256(data).hexdigest()[:10]
        info[k + "_size"] = len(data)
    index = once(read(HERE, "index.html", mode="r"), "/*PACKS*/{}", json.dumps(info))
    plots = [f for f in os.listdir(os.path.join(OUT, "stlite"))
             if f.startswith("index-") and b"plotly-logomark" in read(OUT, "stlite", f)]
    if len(plots) != 1:
        raise SystemExit(f"script of the charts: found {plots}")
    index = once(index, '/*PLOTS*/""', json.dumps(plots[0]))
    write(index, OUT, "index.html")
    write(HTACCESS, OUT, ".htaccess")
    for page in PAGES.split("|"):  # the same for a web host without .htaccess; these files never change
        write(STUB.replace("PAGE", page), OUT, page, "index.html")
    write(read(HERE, "LICENSES.txt"), OUT, "LICENSES.txt")
    for f in ("hecaion_logo.svg", "hecaion_icon.svg"):
        write(read(ROOT, "assets", f), OUT, f)
    zp = os.path.join(os.path.dirname(OUT), "hecaion-web.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for r, ds, fs in os.walk(OUT):
            ds.sort()
            for d in ds:
                z.write(os.path.join(r, d), os.path.relpath(os.path.join(r, d), OUT))
            for f in sorted(fs):
                p = os.path.join(r, f)
                z.write(p, os.path.relpath(p, OUT))
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(OUT) for f in fs)
    print(f"{OUT}: {size / 1e6:.0f} MB; packs " + ", ".join(f"{k} {len(v) / 1e6:.1f} MB" for k, v in packs.items())
          + f"; {zp}: {os.path.getsize(zp) / 1e6:.0f} MB")


def commit_site():
    """The built folder as a commit of the branch "site", made beside the working tree (with an index of its own)."""
    git = ["git", "-C", ROOT, "--work-tree", OUT]
    idx = os.path.join(subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--absolute-git-dir"]).decode().strip(),
                       "index-site")
    env = {**os.environ, "GIT_INDEX_FILE": idx}
    subprocess.run([*git, "read-tree", "--empty"], check=True, env=env)
    subprocess.run([*git, "-c", "core.autocrlf=false", "add", "-A", "-f", "--", OUT, ":(exclude,glob)**/.DS_Store"],
                   check=True, env=env, cwd=OUT)
    tree = subprocess.check_output([*git, "write-tree"], env=env).decode().strip()
    old = subprocess.run(["git", "-C", ROOT, "rev-parse", "-q", "--verify", "refs/heads/site"], capture_output=True)
    parent = old.stdout.decode().strip()
    if parent and subprocess.check_output(["git", "-C", ROOT, "rev-parse", parent + "^{tree}"]).decode().strip() == tree:
        print("branch site: nothing new")
        return
    c = subprocess.check_output(["git", "-C", ROOT, "commit-tree", tree, *(["-p", parent] if parent else []), "-m",
                                 "Website built by web/build.py"]).decode().strip()
    subprocess.run(["git", "-C", ROOT, "update-ref", "refs/heads/site", c], check=True)
    print("branch site:", c[:7], "→ git push origin site")


TYPES = {".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm", ".svg": "image/svg+xml",
         ".bin": "application/octet-stream"}


def serve(folder, port, put=None):
    """Static files as the web host serves them (pages of the app → index.html). put: folder for files sent back by
    make_packs.html."""
    class Handler(http.server.SimpleHTTPRequestHandler):
        extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, **TYPES}

        def __init__(self, *a, **k):
            super().__init__(*a, directory=folder, **k)

        def send_head(self):
            if re.fullmatch(rf"/({PAGES})/?", self.path.split("?")[0]):
                self.path = "/index.html"
            return super().send_head()

        def do_PUT(self):
            name = os.path.basename(self.path)
            if not put or name not in ("site.tar.gz", "export.tar.gz"):
                self.send_error(403)
                return
            write(self.rfile.read(int(self.headers["Content-Length"])), put, name)
            self.send_response(204)
            self.end_headers()

        def log_message(self, *a):
            pass

    print(f"http://127.0.0.1:{port}", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "packs":
        shutil.copy(os.path.join(HERE, "make_packs.html"), VENDOR)
        fonts = sorted(f for f in os.listdir(os.path.join(VENDOR, "fonts")) if f.endswith(".ttf"))
        write(json.dumps(fonts), VENDOR, "fonts", "list.json")
        serve(VENDOR, 8091, put=VENDOR)
    else:
        build()
        if what == "serve":
            serve(OUT, 8090)
        elif what == "site":
            commit_site()
