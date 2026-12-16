"""Builds the browser version of Hecaion: plain files for any web host, no server of our own and no Streamlit Cloud.

Visitors' browsers run the app themselves (Python compiled to WebAssembly: Pyodide, with stlite as the browser build of
Streamlit 1.50). hecaion.com serves the folder this script writes.

  python3 web/build.py          write public_release/hecaion.com/ and hecaion-web.zip next to it
  python3 web/build.py serve    the same, then open it at http://127.0.0.1:8090 (like the web host does)
  python3 web/build.py site     the same, then commit the folder to the branch "site" (only the website, no source code);
                                after `git push origin site` the web host takes the new version by itself
  python3 web/build.py packs    rebuild the library packs (only when a library changes), see make_packs.html

The web host must be connected to the branch "site", never to "main".

What a visitor downloads is cut into packs (LZMA), in the order in which they are needed, so that the first page shows
after about 13 MB and the rest comes in the background. They lie one after the other in one file (folder pack/, a new name
for every new content; a browser keeps the packs apart and only fetches the new ones): see ORDER and TIERS below, pack_worker.js (downloads), worker_head.js and speedups.py (a module
whose pack has not come yet) and sw.js (the start page when the web host does not answer). web/modules.txt lists the library
files the first page ("core") and the analyses ("tools") load, as recorded in the browser; a file in neither list goes to
the pack "rest" and still works, only later.
web/vendor/ holds the runtime and the packs (about 100 MB, not in Git): stlite 1.1.0 (Apache-2.0), Pyodide 0.28.2
(MPL-2.0), Liberation and Carlito fonts (OFL).
"""
import base64
import gzip
import hashlib
import http.server
import io
import json
import lzma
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
PYODIDE = ("pyodide.mjs", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
HOSTS = ["https://hecaion.com", "https://www.hecaion.com"]  # two names of the same website
SITE = "lib/python3.13/site-packages/"
# scripts for charts, tables and number fields with a calendar: after the first page
CHARTS = ("index-CECyqIrl-C4oeFZfg.js", "index-8B5BiglZ-Cq8kohhv.js", "index-DQpSdbfe-BtE5M398.js", "timepicker-Buj3NwSV-Bji7_6Y4.js")
# the order of the packs in the download: the first four are what the first page needs
ORDER = ("page", "app", "start", "core", "tools", "arrow", "charts", "samples", "export", "rest")
# the letters and icons of the app's design
FONTS = [f + ".woff2" for f in ("0462f03bdf9d9e26", "f28c23acad0b6d75", "eae34984b3dc1874", "5916a24fa3ab2b17", "b4230e7e83f57db8",
                                "a804e71d97445f8d", "512f7db3dabc21be", "73f43276a79ab4fb")]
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
    """Tar of (name, bytes), the same bytes for the same content."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name, data in files:
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            tar.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def squeeze(raw: bytes) -> bytes:
    """What lzma.js reads. The results are kept in web/vendor/lzma/, as this takes a minute."""
    keep = os.path.join(VENDOR, "lzma", hashlib.sha256(raw).hexdigest()[:24])
    if not os.path.exists(keep):
        write(lzma.compress(raw, format=lzma.FORMAT_RAW, filters=[
            {"id": lzma.FILTER_LZMA1, "preset": 9 | lzma.PRESET_EXTREME, "dict_size": 1 << 26, "lc": 3, "lp": 0, "pb": 2}]), keep)
    return read(keep)


def clean_mpt(data: bytes) -> bytes:
    """An EC-Lab file without the folder paths, network addresses and serial numbers of its header."""
    data = re.sub(rb"(?m)^((?:Loaded Setting File|\s*Directory|\s*Host|Address) : )[^\r\n]*", rb"\1(removed)", data)
    return re.sub(rb"(?m)^((?:Run on channel|Device) : [^\r\n]*\(SN )[^)\r\n]*\)", rb"\1removed)", data)


def app_files() -> dict:
    names = subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "-z", *APP], cwd=ROOT).decode()
    names = sorted(n for n in names.split("\0") if n and os.path.exists(os.path.join(ROOT, n)))
    files = {n: clean_mpt(read(ROOT, n)) if n.endswith(".mpt") else read(ROOT, n) for n in names}
    files["app.py"] = files["app.py"].replace(b"\nimport streamlit as st\n", b"\nimport hecaion_web\nimport streamlit as st\n", 1)
    if b"import hecaion_web" not in files["app.py"]:
        raise SystemExit("app.py: no place for the speed-ups")
    files["hecaion_web.py"] = read(HERE, "speedups.py")
    return files


def runtime():
    """stlite's page script and worker, changed to use our packs, our addresses and our name."""
    js = read(VENDOR, "stlite", "index-oObf_K8p.js", mode="r")
    m = re.search(r'"data:(?:text|application)/javascript;base64,([A-Za-z0-9+/=]+)"', js)
    worker = base64.b64decode(m.group(1)).decode("utf-8")
    js = js[:m.start()] + '"worker.js"' + js[m.end():]
    js = once(js, "\n__wbg_init();", "\n__wbg_init(window.HECAION_ARROW).then(window.HECAION_ARROW_OK, window.HECAION_ARROW_OK);")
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
        'i("Unpacking.");__untar(n.FS,await __packs.core,"");__untar(n.FS,await __packs.app,"");__ready(n.FS);console.debug("unpacked");const v=null;') + worker[b:]
    worker = once(worker, 'c({type:"event:loadFinished"})',
                  'c({type:"event:loadFinished"}),self.postMessage({type:"hecaion:timing",data:__log})')
    worker = once(worker, "await import(m)", '(await __packs.start,await import(__script("pyodide.mjs")))')
    worker = re.sub(r"//# sourceMappingURL=.*", "", worker)
    head = "".join(read(HERE, f, mode="r") for f in ("worker_head.js", "lzma.js", "tar.js"))
    return js, head + worker, stand_in


def scheduler(js: str) -> str:
    """Pyodide's callback scheduler with one queue. It opens a channel per callback, and WebKit (Safari's engine, also
    inside other apps) does not keep the order of messages of different channels: the page then gets its parts in the
    wrong order and stops. In Safari itself it uses timers instead, which are slow."""
    return once(js, '!gt&&!Oe&&typeof globalThis.MessageChannel=="function"){let e=new MessageChannel;e.port1.onmessage='
                    '()=>{e.port1.onmessage=null,e.port1.close(),e.port2.close(),t()},e.port2.postMessage("")}',
                'typeof globalThis.MessageChannel=="function"){let q=globalThis.__queue;if(!q){q=globalThis.__queue=[];'
                'q.channel=new MessageChannel;q.channel.port1.onmessage=()=>{q.shift()()}}'
                'q.push(t);q.channel.port2.postMessage("")}')


def start_files() -> dict:
    """Pyodide itself, see worker_head.js. The standard library is a zip; stored, it packs better with the others."""
    files = {f: read(VENDOR, "pyodide", f) for f in PYODIDE}
    files["pyodide.asm.js"] = scheduler(files["pyodide.asm.js"].decode("utf-8")).encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(files["python_stdlib.zip"])) as old, zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as new:
        for i in sorted(old.infolist(), key=lambda i: i.filename):
            new.writestr(zipfile.ZipInfo(i.filename, (2025, 1, 1, 0, 0, 0)), old.read(i))
    files["python_stdlib.zip"] = buf.getvalue()
    return files


def library_files(stand_in) -> dict:
    """The libraries plus Streamlit (stlite's compiled wheel) and its browser glue."""
    with tarfile.open(os.path.join(VENDOR, "site.tar.gz")) as tar:
        files = {m.name: tar.extractfile(m).read() for m in tar.getmembers()}
    for wh in ("streamlit-1.50.0-cp313-none-any.whl", "stlite_lib-0.1.0-py3-none-any.whl"):
        with zipfile.ZipFile(os.path.join(VENDOR, "stlite", "wheels", wh)) as z:
            files.update({SITE + f: z.read(f) for f in z.namelist() if not f.endswith("/")})
    files[SITE + "pyarrow/__init__.py"] = stand_in.encode("utf-8")
    files[SITE + "pyarrow-0.0.1.dist-info/METADATA"] = b"Metadata-Version: 2.1\nName: pyarrow\nVersion: 0.0.1\n"
    return files


def module(name):
    """lib/…/site-packages/scipy/signal/__init__.pyc → scipy.signal; None for a file that is no module."""
    m = re.fullmatch(re.escape(SITE) + r"([\w/]+?)(?:\.pyc?|(?:\.cpython-[\w-]+)?\.so)", name)
    return re.sub(r"\.__init__$", "", m.group(1).replace("/", ".")) if m else None


def python_packs(stand_in) -> dict:
    """TIERS: app, core, tools, samples, rest, export (see worker_head.js)."""
    used = {}
    for line in read(HERE, "modules.txt", mode="r").split("\n"):
        if line and not line.startswith("#"):
            tier, name = line.split(" ", 1)
            used[SITE + name] = tier
    packs = {k: {} for k in ("app", "core", "tools", "samples", "export", "rest")}
    for n, data in library_files(stand_in).items():
        scipy = n.startswith(SITE + "scipy/")
        if module(n) is None:  # data of a package stay with it
            tier = "tools" if scipy else "core"
        else:
            tier = used.get(n, "rest")
        packs[tier][n] = data
    with zipfile.ZipFile(os.path.join(VENDOR, "pyodide", "libopenblas-0.3.26.zip")) as z:
        packs["tools"]["usr/lib/libopenblas.so"] = z.read("libopenblas.so")  # where Python's loader looks for it
    with tarfile.open(os.path.join(VENDOR, "export.tar.gz")) as tar:
        packs["export"] = {m.name: tar.extractfile(m).read() for m in tar.getmembers()}
    for n, data in app_files().items():
        packs["samples" if n.startswith("sample_data/") else "app"]["home/pyodide/" + n] = data
    late = {k: sorted(m for m in map(module, packs[k]) if m) for k in ("tools", "rest", "export")}
    packs["app"]["home/pyodide/hecaion_packs.json"] = json.dumps(late).encode("utf-8")
    return packs


def interface(js):
    """The page's modules: (pack "page", pack "charts", files left on the web host). They import each other by name
    (hecaion/…, see the import map in index.html) as the packed ones live in memory, without an address."""
    folder = os.path.join(VENDOR, "stlite")
    files = {f: js if f == "index-oObf_K8p.js" else read(folder, f, mode="r") for f in sorted(os.listdir(folder))
             if f.endswith(".js")}
    for f, text in files.items():
        text = re.sub(r"//# sourceMappingURL=.*", "", text)
        for g in re.findall(r"""["']\./([\w.-]+\.js)["']""", text):
            if g in files:
                text = text.replace(f'"./{g}"', f'"hecaion/{g}"').replace(f"'./{g}'", f"'hecaion/{g}'")
        files[f] = text.replace("import.meta.url", "window.HECAION_BASE")
        if "import.meta" in files[f]:
            raise SystemExit(f + ": import.meta")
    late = [f for f in files if f in CHARTS]
    if len(late) != len(CHARTS) or "plotly-logomark" not in files[CHARTS[0]]:
        raise SystemExit("scripts of charts and tables: the runtime has changed")
    page, charts, left = {}, {}, {}
    for f, text in files.items():
        if f in late:
            charts[f] = text
            names = []
            for part in re.findall(r"(?m)^export\s*\{([^}]*)\}", text):
                names += [x.strip().split(" as ")[-1].strip() for x in part.split(",") if x.strip()]
            if not names or re.search(r"(?m)^export\s+(?!\{)", text):
                raise SystemExit(f + ": exports")
            page[f] = (f'const m = await import(await window.HECAION_CHARTS("{f}"));\n'
                       + "".join(f"export default m.default;\n" if x == "default" else f"export const {x} = m.{x};\n" for x in names))
        elif len(text) < 80000 or f == "index-oObf_K8p.js":
            page[f] = text
        else:
            left[f] = text
    return page, charts, left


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
# the packs are fetched from hecaion.com and www.hecaion.com (see pack_worker.js): each allows the pages of the other
SetEnvIfNoCase Host "^www\\." HECAION_WWW
<FilesMatch "\\.bin$">
Header set Access-Control-Allow-Origin "https://www.hecaion.com"
Header set Access-Control-Allow-Origin "https://hecaion.com" env=HECAION_WWW
Header set Access-Control-Allow-Credentials "true"
Header set Access-Control-Allow-Headers "Range"
</FilesMatch>
<FilesMatch "\\.(js|mjs|css|wasm|bin|woff2|zip|json)$">
Header set Cache-Control "public, max-age=31536000, immutable"
</FilesMatch>
<FilesMatch "(\\.html|^sw\\.js)$">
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
    page, charts, left = interface(js)
    page["worker.js"] = worker
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(VENDOR, "stlite"), os.path.join(OUT, "stlite"),
                    ignore=shutil.ignore_patterns("wheels", "*.map", "*.js", "*.d.ts", "*.wasm"))
    for f, text in left.items():
        write(text, OUT, "stlite", f)
    parts = {f: t.encode("utf-8") for f, t in page.items()}
    parts["stlite.css"] = read(VENDOR, "stlite", "stlite.css")
    parts.update({"assets/" + f: read(VENDOR, "stlite", "assets", f) for f in FONTS})
    raw = {"page": pack(sorted(parts.items())),
           "charts": pack(sorted((f, t.encode("utf-8")) for f, t in charts.items())),
           "arrow": read(VENDOR, "stlite", "assets", "1b1a876c211e4f13.wasm"), "start": pack(sorted(start_files().items()))}
    raw.update({k: pack(sorted(files.items())) for k, files in python_packs(stand_in).items()})
    small = [squeeze(raw[k]) for k in ORDER]
    row = b"".join(small)
    name = "hecaion-" + hashlib.sha256(row).hexdigest()[:10]
    info = {k: {"file": name + ".bin", "from": sum(map(len, small[:i])), "size": len(small[i]), "raw": len(raw[k]),
                "sha": hashlib.sha256(small[i]).hexdigest()[:32], "keep": k not in ("samples", "export", "rest")}
            for i, k in enumerate(ORDER)}
    write(row, OUT, "pack", name + ".bin")
    # the packs of the first page once more, beginning at other places (see pack_worker.js)
    core = info["core"]
    hot = core["from"] + core["size"]
    turns = [{"file": name + ".bin", "from": 0, "size": len(row)}]
    for i, at in enumerate((core["from"], info["start"]["from"], core["from"] + core["size"] // 2), 1):
        more = i == 1  # with all other packs behind it
        write(row[at:hot] + row[:at] + (row[hot:] if more else b""), OUT, "pack", f"{name}-{i}.bin")
        turns.append({"file": f"{name}-{i}.bin", "from": at, "size": hot, "more": more})
    lists = {"packs": info, "hosts": HOSTS}
    index = read(HERE, "index.html", mode="r")
    index = once(index, "/*PACKS*/{}", json.dumps({**lists, "file": name + ".bin", "turns": turns, "left": sorted(left)}))
    index = once(index, "/*PACK_WORKER*/", read(HERE, "lzma.js", mode="r") + read(HERE, "pack_worker.js", mode="r"))
    index = once(index, "/*LOGO*/", "data:image/svg+xml;base64," + base64.b64encode(read(ROOT, "assets", "hecaion_logo.svg")).decode())
    index = once(index, "/*TAR*/", read(HERE, "tar.js", mode="r"))
    write(index, OUT, "index.html")
    write(read(HERE, "sw.js", mode="r").replace("PAGES", PAGES), OUT, "sw.js")
    write(HTACCESS, OUT, ".htaccess")
    for page in PAGES.split("|"):  # the same for a web host without .htaccess; these files never change
        write(STUB.replace("PAGE", page), OUT, page, "index.html")
    write(read(HERE, "LICENSES.txt"), OUT, "LICENSES.txt")
    for f in ("hecaion_logo.svg", "hecaion_icon.svg"):
        write(read(ROOT, "assets", f), OUT, f)
    with zipfile.ZipFile(os.path.join(OUT, "sample_data.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in sorted(app_files().items()):
            if n.startswith("sample_data/"):
                z.writestr(zipfile.ZipInfo(n, (2025, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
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
    print(f"{OUT}: {size / 1e6:.0f} MB; packs " + ", ".join(f"{k} {v['size'] / 1e6:.1f} MB" for k, v in info.items())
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
