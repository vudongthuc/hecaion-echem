/* LZMA, the compression of .xz and .7z files, as browsers do not bring it: the packs are 40 % smaller than with gzip.
   Input: a raw LZMA1 stream (lc 3, lp 0, pb 2) as Python's lzma module writes it; size: length of the unpacked data. */
function __lzma(src, size) {
  const d = __unlzma(src, size);
  return d.go(Infinity), d.end();
}
/* The same piece by piece, while src is still being filled: go(n) unpacks what the first n bytes allow. */
function __unlzma(src, size) {
  const out = new Uint8Array(size), P = new Uint16Array(1860 + 0x300 * 8).fill(1024);
  // places in P: 0 match, 192 rep, 204 rep0, 216 rep1, 228 rep2, 240 short rep, 432 distance slots, 688 distances,
  // 816 low distance bits, 832 and 1346 lengths, 1860 literals
  let at = 0, range = 0xffffffff, code = 0;
  const bit = (i) => {
    const p = P[i], bound = (range >>> 11) * p;
    let b;
    if (code < bound) { range = bound; P[i] = p + ((2048 - p) >>> 5); b = 0; }
    else { range -= bound; code -= bound; P[i] = p - (p >>> 5); b = 1; }
    if (range < 0x1000000) { range = (range << 8) >>> 0; code = ((code << 8) | src[at++]) >>> 0; }
    return b;
  };
  const tree = (o, n) => { let m = 1; for (let k = n; k; k--) m = (m << 1) | bit(o + m); return m - (1 << n); };
  const back = (o, n) => { let m = 1, v = 0; for (let k = 0; k < n; k++) { const b = bit(o + m); m = (m << 1) | b; v |= b << k; } return v; };
  const length = (o, ps) => !bit(o) ? tree(o + 2 + (ps << 3), 3) : !bit(o + 1) ? 8 + tree(o + 130 + (ps << 3), 3) : 16 + tree(o + 258, 8);
  let pos = 0, state = 0, r0 = 0, r1 = 0, r2 = 0, r3 = 0;
  const go = (have) => {
  if (have < 40) return;
  if (!at) { code = ((src[1] << 24) | (src[2] << 16) | (src[3] << 8) | src[4]) >>> 0; at = 5; }
  const safe = have - 24;  // one round reads less than this
  while (pos < size && at < safe) {
    const ps = pos & 3;
    if (!bit((state << 4) + ps)) {
      const o = 1860 + 0x300 * ((pos ? out[pos - 1] : 0) >>> 5);
      let m = 1, rg = range, cd = code;
      if (state > 6) {
        let match = out[pos - r0 - 1];
        do {
          const mb = (match >>> 7) & 1, i = o + ((1 + mb) << 8) + m, p = P[i], bound = (rg >>> 11) * p;
          let b;
          match <<= 1;
          if (cd < bound) { rg = bound; P[i] = p + ((2048 - p) >>> 5); b = 0; }
          else { rg -= bound; cd -= bound; P[i] = p - (p >>> 5); b = 1; }
          if (rg < 0x1000000) { rg = (rg << 8) >>> 0; cd = ((cd << 8) | src[at++]) >>> 0; }
          m = (m << 1) | b;
          if (b !== mb) break;
        } while (m < 256);
      }
      while (m < 256) {
        const i = o + m, p = P[i], bound = (rg >>> 11) * p;
        if (cd < bound) { rg = bound; P[i] = p + ((2048 - p) >>> 5); m <<= 1; }
        else { rg -= bound; cd -= bound; P[i] = p - (p >>> 5); m = (m << 1) | 1; }
        if (rg < 0x1000000) { rg = (rg << 8) >>> 0; cd = ((cd << 8) | src[at++]) >>> 0; }
      }
      range = rg; code = cd;
      out[pos++] = m;
      state = state < 4 ? 0 : state < 10 ? state - 3 : state - 6;
      continue;
    }
    let len;
    if (bit(192 + state)) {
      if (!bit(204 + state)) {
        if (!bit(240 + (state << 4) + ps)) {
          state = state < 7 ? 9 : 11;
          out[pos] = out[pos - r0 - 1]; pos++;
          continue;
        }
      } else {
        let d;
        if (!bit(216 + state)) d = r1;
        else { if (!bit(228 + state)) d = r2; else { d = r3; r3 = r2; } r2 = r1; }
        r1 = r0; r0 = d;
      }
      len = length(1346, ps);
      state = state < 7 ? 8 : 11;
    } else {
      r3 = r2; r2 = r1; r1 = r0;
      len = length(832, ps);
      state = state < 7 ? 7 : 10;
      const slot = tree(432 + ((len < 3 ? len : 3) << 6), 6);
      if (slot < 4) r0 = slot;
      else {
        const n = (slot >> 1) - 1;
        r0 = (2 | (slot & 1)) << n;
        if (slot < 14) r0 += back(688 + r0 - slot, n);
        else {
          let v = 0;
          for (let k = n - 4; k; k--) {
            range >>>= 1;
            if (code >= range) { code -= range; v = (v << 1) | 1; } else v <<= 1;
            if (range < 0x1000000) { range = (range << 8) >>> 0; code = ((code << 8) | src[at++]) >>> 0; }
          }
          r0 = (r0 + v * 16 + back(816, 4)) >>> 0;
          if (r0 === 0xffffffff) break;
        }
      }
    }
    len += 2;
    let from = pos - r0 - 1;
    if (from < 0) throw new Error("damaged pack");
    const end = Math.min(pos + len, size);
    if (len > 48 && r0 >= len) { out.copyWithin(pos, from, from + end - pos); pos = end; }
    else while (pos < end) out[pos++] = out[from++];
  }
  };
  return {go, end: () => { if (pos !== size) throw new Error("damaged pack"); return out; }};
}
