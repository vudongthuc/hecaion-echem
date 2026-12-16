/* Fetches the packs (one file in pack/, all packs one after the other) and unpacks them while they come, in a thread of
   its own (with lzma.js).
   Browsers speak HTTP/2 to a website they do not know yet, learn from the first answer that it also offers HTTP/3 and use
   that for later requests. Through some networks HTTP/3 hardly moves (measured from China: 0.1 MB/s and minutes of silence,
   where HTTP/2 gives 4 MB/s at the same moment). And over HTTP/2 one connection may be 20 times slower than the next: in
   7 s, one brought 1 to 16 MB, two 4 to 28 MB, three 22 to 30 MB. So four connections (lanes) are opened at the start of
   the page: two names of the website, each with and without credentials. Each asks once for all that the first page needs,
   beginning at another place of it (turns: files with the same bytes turned round), so any good one can do it alone.
   A lane that meets bytes which are here already, or has left the first page behind while some of it is missing, asks for
   another part, what nobody is fetching or a share of what the slowest has left, and leaves its old place only when the new
   one answers: the new request may go to HTTP/3 and never come.
   Finished packs stay in the browser's Cache storage, unpacked if every visit needs them (keep). */
self.onmessage = async ({data: {file, turns, parts, hosts, hot}}) => {
  const log = [], note = (s) => { log.push([Math.round(performance.now()), s]); self.postMessage({log}); };
  const sleep = (ms) => new Promise((f) => setTimeout(f, ms));
  const store = await (async () => self.caches ? await caches.open("hecaion") : null)().catch(() => null);
  const key = (p) => `${hosts[0]}/pack/${p.sha}${p.keep ? "?unpacked" : ""}`;
  const give = (p, b) => { p.given = true; self.postMessage({name: p.name, got: p.size, buffer: b.buffer}, [b.buffer]); };
  const total = Math.max(...parts.map((p) => p.from + p.size));
  // what is here: [from, to), in order and apart
  let here = [];
  const add = (a, b) => {
    const rest = here.filter(([x, y]) => y < a || x > b || (a = Math.min(a, x), b = Math.max(b, y), false));
    here = [...rest, [a, b]].sort((u, v) => u[0] - v[0]);
  };
  const drop = (a, b) => { here = here.flatMap(([x, y]) => [[x, Math.min(y, a)], [Math.max(x, b), y]].filter(([u, v]) => u < v)); };
  const until = (x) => { for (const [a, b] of here) if (a <= x && x < b) return b; return x; };
  const bytes = (p) => here.reduce((n, [a, b]) => n + Math.max(0, Math.min(b, p.from + p.size) - Math.max(a, p.from)), 0);

  const fresh = (p) => { p.all = new Uint8Array(p.size); p.out = p.keep ? __unlzma(p.all, p.raw) : null; p.have = 0; };
  const saved = [], checks = [];
  let damaged = 0, told = 0;
  const spoilt = (p) => {
    note("damaged " + p.name);
    damaged++;
    drop(p.from, p.from + p.size);
    fresh(p);
  };
  const finish = async (p) => {
    p.checking = true;
    let all = p.all;
    if (self.crypto && crypto.subtle) {
      const h = new Uint8Array(await crypto.subtle.digest("SHA-256", all));
      if (!Array.from(h, (x) => x.toString(16).padStart(2, "0")).join("").startsWith(p.sha)) {
        spoilt(p);
        p.checking = false;
        return;
      }
    }
    if (p.out) { p.out.go(Infinity); all = p.out.end(); }
    p.all = p.out = null;
    note("got " + p.name);
    if (store) saved.push(store.put(key(p), new Response(all)).catch(() => {}));
    give(p, all);
  };
  const put = (at, v) => {
    add(at, at + v.length);
    for (const p of parts) {
      if (p.given || p.checking) continue;
      const a = Math.max(at, p.from), b = Math.min(at + v.length, p.from + p.size);
      if (a >= b) continue;
      p.all.set(v.subarray(a - at, b - at), a - p.from);
      const have = Math.min(p.size, until(p.from) - p.from);
      if (have > p.have) {
        p.have = have;
        try {
          if (p.out) p.out.go(have);
        } catch (e) {
          spoilt(p);
          continue;
        }
      }
      if (have === p.size) checks.push(finish(p));
      else if (performance.now() - told > 100) { told = performance.now(); self.postMessage({name: p.name, got: bytes(p)}); }
    }
  };

  await Promise.all(parts.map(async (p) => {
    try {
      const hit = store && await store.match(key(p)), b = hit && new Uint8Array(await hit.arrayBuffer());
      if (b && b.length === (p.keep ? p.raw : p.size)) { add(p.from, p.from + p.size); give(p, b); }
    } catch (e) { /* as if it were not there */ }
  }));
  for (const p of parts) if (!p.given) fresh(p);
  const complete = () => parts.every((p) => p.given);

  // Where a lane goes on: first what the first page needs (hot), in the order of the file
  const all = [];
  const needed = Math.max(0, ...parts.filter((p) => hot.includes(p.name)).map((p) => p.from + p.size));
  const now = () => performance.now();
  const speed = (l) => Math.max(5, l.speed * Math.min(1, 400 / Math.max(1, now() - l.last)));  // bytes per ms
  const choose = (me) => {
    const busy = all.filter((l) => l !== me && l.at >= 0 && now() - l.last < 2000);
    for (const end of [needed, total]) {
      let most = 1200, at = -1;
      for (let a = until(0); a < end; a = until(a)) {
        const b = Math.min(end, ...here.map((r) => r[0]).filter((x) => x > a));  // missing: a to b
        const on = busy.filter((l) => l.at >= a && l.at < b).sort((x, y) => x.at - y.at);
        if (!on.length || on[0].at > a) return a;
        on.forEach((l, i) => {
          const len = (i + 1 < on.length ? on[i + 1].at : b) - l.at, his = speed(l), left = len / his;
          if (left <= most) return;
          most = left;
          const lead = Math.min(len / 2, 600 * his);  // what comes there before the first byte comes here
          at = Math.round(l.at + lead + (len - lead) * his / (his + Math.max(his, me.speed)));
          const p = parts.find((q) => Math.abs(q.from - at) < len / 8 && q.from > l.at);  // a whole pack is unpacked while it comes
          if (p) at = p.from;
        });
        a = b;
      }
      if (at >= 0) return at;
    }
    return -1;
  };

  // One request: for a turned file (turn: where it begins), or for the packs from a place on
  const ways = [[hosts[hosts.length - 1], "omit"], [hosts[hosts.length - 1], "include"], [hosts[0], "include"], [hosts[0], "omit"]];
  let gone = false;
  const over = () => gone || damaged > 3 || complete();
  const open = async (way, from, turn, ms, id) => {
    const [host, credentials] = ways[way % ways.length], stop = new AbortController();
    const timer = setTimeout(() => stop.abort(), ms);
    try {
      note(`lane ${id}: ${host} ${credentials} ${turn ? "turned" : "from"} ${from}`);
      // ?2: the web host's own cache must not mix up the answers with and without credentials
      const r = await fetch(`${host}/pack/${turn ? turn.file : file}${credentials === "include" ? "?2" : ""}`, {signal: stop.signal,
        credentials, cache: store ? "no-store" : "default", headers: from && !turn ? {Range: `bytes=${from}-`} : {}});
      if (r.status === 404) { gone = true; self.postMessage({gone: true}); }
      if (!r.ok) throw new Error(r.status);
      const whole = !turn && from > 0 && r.status !== 206;  // this web host only sends whole files
      const rd = r.body.getReader(), first = await rd.read();
      if (first.done) throw new Error("empty");
      return {rd, stop, whole, at: whole ? 0 : from, end: turn ? turn.size : total, turned: !!turn, left: turn ? turn.size : total,
        more: !!turn && turn.more,  // all other packs follow in this file
        reading: Promise.resolve(first)};
    } catch (e) {
      stop.abort();
      throw e;
    } finally { clearTimeout(timer); }
  };
  // how far a connection is from bytes that are missing
  const ahead = (c) => {
    let to = until(c.at), n = to - c.at;
    if (c.turned && to >= c.end) {
      to = until(0);
      n = c.end - c.at + to;
      if (n < c.left) return n;
      to = c.more ? until(c.end) : total;
      return to >= total ? Infinity : c.left + to - c.end;
    }
    return to >= c.end ? Infinity : n;
  };

  const lane = async (id, start) => {
    const me = {at: -1, last: 0, speed: 1000};
    all.push(me);
    for (let failed = 0, way = id; !over();) {
      const from = start ? start.from : choose(me);
      if (from < 0) { me.at = -1; await sleep(200); continue; }
      let c = null, moved = false, next = null, timer;
      me.at = from;
      me.last = now();
      try {
        c = await open(way, from, start, [5000, 8000, 12000][failed] || 20000, id);
        if (c.whole && all.some((l) => l !== me && l.at >= 0)) break;
        let t = now(), n = 0, twice = 0, tried = t, fresh = true;
        const quiet = {};
        while (!over()) {
          clearTimeout(timer);
          const silent = new Promise((f) => { timer = setTimeout(() => f(quiet), failed ? 12000 : 6000); });
          const what = await Promise.race([c.reading, silent, ...(next ? [next.came] : [])]);
          if (over()) break;
          if (next && next.over) {
            const jumped = next.c;
            next.lane.at = -1;
            all.splice(all.indexOf(next.lane), 1);
            next = null;
            if (jumped) {
              c.stop.abort();
              c = jumped;
              twice = 0;
            } else if (c.done) break;
            continue;
          }
          if (what === quiet) throw new Error("silent");
          if (what.done) {
            c.done = true;
            if (!next) break;
            c.reading = new Promise(() => {});  // all that remains is the new request
            continue;
          }
          const v = what.value;
          c.reading = c.rd.read();
          c.reading.catch(() => {});
          me.last = now();
          n += v.length;
          if (me.last - t > 300) {
            const s = n / (me.last - t);
            me.speed = fresh ? s : (s + me.speed) / 2;
            fresh = false;
            t = me.last;
            n = 0;
          }
          for (let rest = v; rest.length;) {
            const bit = c.turned ? rest.subarray(0, Math.min(c.end - c.at, c.left)) : rest;
            if (until(c.at) < c.at + bit.length) { moved = true; twice = 0; } else twice += bit.length;
            put(c.at, bit);
            c.at += bit.length;
            c.left -= bit.length;
            if (c.turned && c.at >= c.end) c.at = 0;
            if (c.turned && c.left <= 0) { c.turned = false; c.at = c.end; c.end = total; }
            rest = rest.subarray(bit.length);
          }
          me.at = c.at;
          if (c.whole || next) continue;
          const far = ahead(c), behind = c.at >= needed && until(0) < needed;
          if (far === Infinity) break;
          if ((far + twice > 3e5 + 1000 * me.speed || behind) && now() - tried > 500) {
            const to = choose(me);
            tried = now() + 2500;
            if (to < 0 || (to >= needed && until(0) < needed)) continue;
            const j = next = {over: false, c: null, lane: {at: to, last: now(), speed: me.speed}};
            all.push(j.lane);
            j.came = open(way, to, null, 5000, id).then((x) => { j.c = x; }, () => {}).then(() => { j.over = true; });
          }
        }
        if (moved) failed = 0;
      } catch (e) {
        if (over()) break;
        note(`lane ${id}: broken off at ${me.at}: ${e && e.message || e}`);
        failed = moved ? 1 : failed + 1;
        way++;
      } finally {
        clearTimeout(timer);
        if (c) c.stop.abort();
        if (next) {
          all.splice(all.indexOf(next.lane), 1);
          next.came.then(() => next.c && next.c.stop.abort());
        }
        me.at = -1;
      }
      start = null;
      if (failed > 8) break;
      if (failed) await sleep(250 * 2 ** Math.min(failed - 1, 5));
    }
    me.at = -1;
  };
  if (!complete()) {
    const none = parts.every((p) => !p.given);  // a first visit; later ones only fetch what is new
    await Promise.all(ways.map((w, i) => lane(i, none ? turns[i] : null)));
    if (!complete()) {
      if (!gone) self.postMessage({error: "the packs could not be fetched"});
      return;
    }
  }
  await Promise.all(checks);
  await Promise.all(saved);
  self.close();
};
