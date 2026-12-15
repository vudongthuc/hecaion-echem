/* Start of Hecaion in the browser. The rest of this file is the worker of stlite 1.1.0 (Apache License 2.0,
   (c) Yuichiro Tachibana), changed by web/build.py: it unpacks ready-made packs of compiled Python instead of looking
   up and installing the packages one by one, which takes the start from about 50 s to a few seconds. */
const __log = [], __q = new URL(self.location.href).searchParams;
const __mark = (s) => __log.push([Math.round(performance.now()), String(s).slice(0, 90)]);
console.debug = (...a) => __mark(a[0]);

/* Downloads. The packs come one after the other: side by side on a slow connection, the largest starves the others until
   the browser gives them up. A download that breaks off or falls silent goes on where it stopped. Finished packs stay
   in the browser's Cache storage, whatever the web host says about caching; an address always has the same content. */
const __SILENT = 12000, __TRIES = 6;
const __packInfo = (name) => ({url: new URL(`../pack/${name}.bin?v=${__q.get(name) || ""}`, self.location.href).href,
  size: +__q.get(name + "_size") || 0});
const __all = ["start", "app", "site"].reduce((n, k) => n + __packInfo(k).size, 0);
let __got = 0;
const __progress = (n) => { __got += n; self.postMessage({type: "hecaion:progress", data: {got: __got, all: __all}}); };
const __store = (async () => self.caches ? await caches.open("hecaion") : null)().catch(() => null);

async function __get({url, size}) {
  const store = await __store;
  try {
    const hit = store && await store.match(url), b = hit && await hit.blob();
    if (b && b.size === size) { __progress(size); return b; }
  } catch (e) { /* as if it were not there */ }
  let parts = [], got = 0, tag = "";
  const again = () => { __progress(-got); parts = []; got = 0; };
  for (let failed = 0; ;) {
    const stop = new AbortController(), before = got;
    let timer;
    const watch = () => { clearTimeout(timer); timer = setTimeout(() => stop.abort(), __SILENT); };
    try {
      watch();
      const r = await fetch(url, {signal: stop.signal, headers: got ? {Range: `bytes=${got}-`, "If-Range": tag} : {}});
      if (!r.ok) throw new Error(url + ": " + r.status);
      if (got && r.status !== 206) again();
      // what the server compresses on the way cannot be continued in the middle
      tag = r.headers.get("Content-Encoding") ? "" : r.headers.get("ETag") || "";
      if (tag.startsWith("W/")) tag = r.headers.get("Last-Modified") || "";
      for (const rd = r.body.getReader(); ;) {
        const {done, value} = await rd.read();
        if (done) break;
        watch();
        parts.push(value); got += value.length; __progress(value.length);
      }
      clearTimeout(timer);
      break;
    } catch (e) {
      clearTimeout(timer);
      __mark("broken off at " + got + ": " + e);
      failed = got > before && tag ? 1 : failed + 1;
      if (failed > __TRIES) throw e;
      if (!tag) again();
      await new Promise((f) => setTimeout(f, 500 * 2 ** failed));
    }
  }
  const blob = new Blob(parts);
  if (store && got === size) store.put(url, new Response(blob)).catch(() => {});
  return blob;
}

/* A pack is a gzipped tar. Some servers unzip .gz files on the way, so look at the first bytes. */
const __pack = async (name) => {
  let b = await __get(__packInfo(name));
  const h = new Uint8Array(await b.slice(0, 2).arrayBuffer());
  if (h[0] === 0x1f && h[1] === 0x8b) b = new Response(b.stream().pipeThrough(new DecompressionStream("gzip")));
  const out = await b.arrayBuffer();
  __mark("fetched " + name);
  return out;
};

/* Tar (ustar, pax and GNU long names): name and bytes of every file. */
function* __tar(buffer) {
  const u = new Uint8Array(buffer), td = new TextDecoder();
  const str = (o, n) => { let e = o; while (e < o + n && u[e]) e++; return td.decode(u.subarray(o, e)); };
  let o = 0, long = null;
  while (o + 512 <= u.length && u[o]) {
    const size = parseInt(str(o + 124, 12).trim() || "0", 8), type = String.fromCharCode(u[o + 156] || 48);
    const pre = str(o + 257, 5) === "ustar" ? str(o + 345, 155) : "", body = o + 512;
    if (type === "x") {
      const m = /(?:^|\n)\d+ path=([^\n]*)\n/.exec(td.decode(u.subarray(body, body + size)));
      long = m ? m[1] : null;
    } else if (type === "L") {
      long = str(body, size);
    } else {
      const name = long || (pre ? pre + "/" : "") + str(o, 100);
      long = null;
      if (type === "0") yield [name, u.subarray(body, body + size)];
    }
    o = body + Math.ceil(size / 512) * 512;
  }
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

/* Pyodide's own files are the pack "start": Pyodide finds them under /pyodide/, an address that exists only here. So the
   web host cannot give them a wrong type either (with .wasm as text/plain, as on Hostinger, Pyodide waits forever). */
const __packs = {};
let __files = null;
__packs.start = __pack("start").then((b) => { __files = new Map(__tar(b)); });
__packs.app = __packs.start.then(() => __pack("app"));
__packs.site = __packs.app.then(() => __pack("site"));
for (const k in __packs) __packs[k].catch(() => {});
__packs.site.then(async () => {  // packs of earlier versions
  const store = await __store, now = ["start", "app", "site"].map((k) => __packInfo(k).url);
  if (store) for (const r of await store.keys()) if (!now.includes(r.url)) await store.delete(r);
}).catch(() => {});
const __script = (name) => URL.createObjectURL(new Blob([__files.get(name)], {type: "text/javascript"}));
const __own = (url) => {
  const p = new URL(url, self.location.href).pathname;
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
