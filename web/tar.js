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
