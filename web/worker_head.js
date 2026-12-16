/* Start of Hecaion in the browser. The rest of this file is the worker of stlite 1.1.0 (Apache License 2.0,
   (c) Yuichiro Tachibana), changed by web/build.py: it unpacks ready-made packs of compiled Python instead of looking
   up and installing the packages one by one, which takes the start from about 50 s to a few seconds. */
const __log = [];
const __mark = (s) => __log.push([Math.round(performance.now()), String(s).slice(0, 90)]);
console.debug = (...a) => __mark(a[0]);

/* The page (index.html) fetches and unpacks the packs and hands them over. "start" is Pyodide, "core" the libraries of the
   first page, "app" Hecaion itself; the others come later, while the visitor reads: "tools" (SciPy and the rest of what the analyses use), "samples"
   (example data), "rest" (library parts the app has never needed so far) and "export" (Matplotlib); the last three stay packed until needed. If Python asks for a
   file of a pack that is not there yet, it is fetched on the spot, see hecaionNeed and speedups.py. */
const __list = HECAION_LIST, __origin = __list.origin;  // written in front of this file by index.html
const __packs = {}, __arrived = {}, __in = new Set();
let __FS = null, __arrow = false, __open = null;
for (const k of ["start", "core", "app"]) __packs[k] = new Promise((ok, no) => { __arrived[k] = {ok, no}; });
for (const k in __packs) __packs[k].catch(() => {});
const __later = {};  // packs that are here, but not unpacked
const __waiting = [];  // packs that came before Python was ready
self.addEventListener("message", (e) => {
  const d = e.data || {};
  if (typeof d.type !== "string" || !d.type.startsWith("hecaion:")) return;
  e.stopImmediatePropagation();
  if (d.type === "hecaion:arrow") __arrow = true;
  else if (d.error && __arrived[d.name]) __arrived[d.name].no(new Error(d.error));
  else if (d.error) __in.add("failed " + d.name);
  else if (__arrived[d.name]) __arrived[d.name].ok(d.buffer);
  else if (d.packed) __later[d.name] = new Uint8Array(d.buffer);
  else if (__FS) __unpack(d.name, d.buffer);
  else __waiting.push([d.name, d.buffer]);
  __look();
}, true);
function __unpack(name, buffer) {
  if (__in.has(name)) return;
  __untar(__FS, buffer, "");
  __in.add(name);
  __mark("unpacked " + name);
}
function __ready(FS) {  // Python's file system is there and holds "core"
  __FS = FS;
  for (const [name, buffer] of __waiting.splice(0)) __unpack(name, buffer);
  __look();
}

/* For speedups.py. hecaionNeed: have a pack now, whatever it takes (Python cannot wait for a message in the middle of an
   import). hecaionOpen and hecaionGate: are the tools there, and wait until they are. */
self.hecaionNeed = (name) => {
  if (__in.has(name)) return;
  const p = __list.packs[name];
  if (__later[name]) {
    __unpack(name, __lzma(__later[name], p.raw).buffer);
    delete __later[name];
    return;
  }
  __mark("needed " + name);
  self.postMessage({type: "hecaion:waiting", data: name});
  for (let n = 0; ; n++) {
    try {
      const req = new XMLHttpRequest();
      req.open("GET", __list.hosts[n % __list.hosts.length] + "/pack/" + p.file, false);
      req.setRequestHeader("Range", `bytes=${p.from}-${p.from + p.size - 1}`);
      req.responseType = "arraybuffer";
      req.send();
      const b = new Uint8Array(req.response || 0), own = req.status === 200 ? b.subarray(p.from, p.from + p.size) : b;
      if (own.length !== p.size) throw new Error(p.file + ": " + req.status);
      __unpack(name, __lzma(own, p.raw).buffer);
      self.postMessage({type: "hecaion:waiting", data: false});
      return;
    } catch (e) {
      if (n > 3) throw e;
    }
  }
};
self.hecaionOpen = () => __arrow && (__in.has("tools") || __in.has("failed tools"));
self.hecaionGate = () => new Promise((ok) => {
  self.postMessage({type: "hecaion:waiting", data: true});
  const before = __open;
  __open = () => { if (before) before(); ok(); };
  __look();
});
function __look() {
  if (!__open || !self.hecaionOpen()) return;
  const go = __open;
  __open = null;
  self.postMessage({type: "hecaion:waiting", data: false});
  go();
}

/* A pack into Pyodide's file system in memory. */
function __untar(FS, buffer, root) {
  const made = new Set(["", "/"]);
  const mkdir = (d) => {
    if (made.has(d)) return;
    mkdir(d.slice(0, d.lastIndexOf("/")));
    try { FS.mkdir(d); } catch (e) { /* there already */ }
    made.add(d);
  };
  for (const [name, data] of __tar(buffer)) {
    const p = root + "/" + name;
    mkdir(p.slice(0, p.lastIndexOf("/")));
    FS.writeFile(p, data, {canOwn: true});
  }
}

/* Pyodide finds its own files under /pyodide/, an address that exists only here. So the web host cannot give them a wrong
   type either (with .wasm as text/plain, as on Hostinger, Pyodide waits forever). */
let __files = null;
__packs.start = __packs.start.then((b) => { __files = new Map(__tar(b)); });
__packs.start.catch(() => {});
const __script = (name) => URL.createObjectURL(new Blob([__files.get(name)], {type: "text/javascript"}));
const __own = (url) => {
  const p = new URL(url, __origin).pathname;
  return p.startsWith("/pyodide/") ? p.slice(9) : null;
};
const __fetch = self.fetch.bind(self), __importScripts = self.importScripts.bind(self);
self.fetch = async (what, how) => {
  const name = __own(what && what.url || what);
  if (!name) return __fetch(what, how);
  await __packs.start;
  return __files.has(name) ? new Response(__files.get(name), {headers: {"Content-Type":
    name.endsWith(".wasm") ? "application/wasm" : "application/octet-stream"}}) : new Response(null, {status: 404});
};
self.importScripts = (...urls) => __importScripts(...urls.map((u) => __own(u) ? __script(__own(u)) : u));

// The parts of a page (up to 2000) go to the browser together: one by one, Safari would draw the page after each.
const __post = self.postMessage.bind(self);
let __parts = [], __hold = false;
self.hecaionHold = (on) => { __hold = on; if (!on) __sendParts(); };  // called by speedups.py
function __sendParts() {
  if (!__parts.length) return;
  const all = __parts;
  __parts = [];
  __post({type: "websocket:message", data: {payload: all}}, all.filter((p) => p instanceof ArrayBuffer));
}
self.postMessage = (msg, transfer) => {
  if (msg && msg.type === "websocket:message") {
    __parts.push(msg.data.payload);
    if (!__hold) __sendParts();
    return;
  }
  __sendParts();
  if (transfer) __post(msg, transfer); else __post(msg);
};
