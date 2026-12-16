/* Fetches the packs of one file (pack/*.bin, several packs one after the other) and unpacks them while they come, in a
   thread of its own (with lzma.js).
   Why one long download and not many: browsers speak HTTP/2 to a website they do not know yet, learn from the first answer
   that it also offers HTTP/3 and use that for later requests. Through some networks HTTP/3 hardly moves (measured from
   China: 0.1 MB/s and minutes of silence, where HTTP/2 gives 4 MB/s at the same moment). So everything is asked for at
   once, at the start of the page, and at the other name of the website (begin: 1), which a new browser does not know yet.
   A download that breaks off or falls silent goes on where it stopped, at the next name (hecaion.com, www.hecaion.com).
   Finished packs stay in the browser's Cache storage, unpacked if every visit needs them (keep). */
self.onmessage = async ({data: {file, parts, hosts, begin}}) => {
  const log = [], note = (s) => { log.push([Math.round(performance.now()), s]); self.postMessage({log}); };
  const store = await (async () => self.caches ? await caches.open("hecaion") : null)().catch(() => null);
  const key = (p) => `${hosts[0]}/pack/${p.sha}${p.keep ? "?unpacked" : ""}`;
  const give = (p, b) => self.postMessage({name: p.name, got: p.size, buffer: b.buffer, log: log.slice()}, [b.buffer]);
  const hits = await Promise.all(parts.map(async (p) => {
    try {
      const hit = store && await store.match(key(p)), b = hit && new Uint8Array(await hit.arrayBuffer());
      if (b && b.length === (p.keep ? p.raw : p.size)) { give(p, b); return true; }
    } catch (e) { /* as if it were not there */ }
    return false;
  }));
  const todo = parts.filter((p, i) => !hits[i]);
  const saved = [];
  let at = 0, all = null, out = null, got = 0, told = 0;  // the pack being filled
  const fresh = () => { const p = todo[at]; got = 0; all = p && new Uint8Array(p.size); out = p && p.keep ? __unlzma(all, p.raw) : null; };
  fresh();
  for (let failed = 0, n = begin; at < todo.length; n++) {
    const stop = new AbortController(), from = todo[at].from + got;
    let timer, pos = 0, moved = false;
    const watch = (ms) => { clearTimeout(timer); timer = setTimeout(() => stop.abort(), ms); };
    try {
      watch([4000, 8000, 12000][failed] || 20000);
      note(`${hosts[n % hosts.length]} ${file} from ${from}`);
      const r = await fetch(`${hosts[n % hosts.length]}/pack/${file}`,
        {signal: stop.signal, cache: store ? "no-store" : "default", headers: from ? {Range: `bytes=${from}-`} : {}});
      if (r.status === 404) { self.postMessage({gone: true}); return; }
      if (!r.ok) throw new Error(file + ": " + r.status);
      pos = r.status === 206 ? from : 0;
      const rd = r.body.getReader();
      for (let more = true; more && at < todo.length;) {
        const {done, value} = await rd.read();
        if (done) break;
        watch(failed ? 12000 : 6000);
        let v = value;
        while (v.length && at < todo.length) {
          const p = todo[at], want = p.from + got;
          if (pos < want) {  // not ours: a pack that is here already
            if (want - pos > 2e6 && from !== want) { more = false; break; }
            const skip = Math.min(want - pos, v.length);
            pos += skip;
            v = v.subarray(skip);
            continue;
          }
          const take = Math.min(p.size - got, v.length);
          all.set(v.subarray(0, take), got);
          got += take;
          pos += take;
          v = v.subarray(take);
          moved = true;
          if (out) out.go(got);
          if (performance.now() - told > 100) { told = performance.now(); self.postMessage({name: p.name, got}); }
          if (got < p.size) continue;
          if (self.crypto && crypto.subtle) {
            const h = new Uint8Array(await crypto.subtle.digest("SHA-256", all));
            if (!Array.from(h, (x) => x.toString(16).padStart(2, "0")).join("").startsWith(p.sha)) {
              fresh();
              moved = false;
              throw new Error(p.name + ": damaged");
            }
          }
          if (out) { out.go(Infinity); all = out.end(); }
          note("got " + p.name);
          if (store) saved.push(store.put(key(p), new Response(all)).catch(() => {}));
          give(p, all);
          at++;
          fresh();
        }
      }
      clearTimeout(timer);
      stop.abort();
      if (moved) failed = 0;
      else if (at < todo.length && ++failed > 8) throw new Error(file + ": nothing came");
    } catch (e) {
      clearTimeout(timer);
      stop.abort();
      note(`broken off at ${pos}: ${e && e.message || e}`);
      failed = moved ? 1 : failed + 1;
      if (failed > 8) { self.postMessage({error: String(e && e.message || e)}); return; }
      await new Promise((f) => setTimeout(f, 250 * 2 ** Math.min(failed - 1, 5)));
    }
  }
  await Promise.all(saved);
  self.postMessage({finished: true, log});
  self.close();
};
