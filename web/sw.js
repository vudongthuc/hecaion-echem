/* Keeps a copy of the start page (index.html; the packs are kept by pack_worker.js). The page still comes from the web host;
   only when that does not answer within a few seconds, the copy opens the app. See pack_worker.js for why that happens. */
const KEEP = "hecaion-page", PAGE = /^\/(PAGES)?\/?$/;
const load = async (req) => {
  const r = await fetch(req, {cache: "no-cache"});
  const copy = r.clone();
  copy.text().then(async (t) => {  // not a notice of the web host
    if (r.ok && t.includes('id="pack_worker"')) (await caches.open(KEEP)).put("/", new Response(t, {headers: {"Content-Type": "text/html; charset=utf-8"}}));
  }).catch(() => {});
  return r;
};
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim().then(() => load("/")).catch(() => {})));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.mode !== "navigate" || u.origin !== self.location.origin || !PAGE.test(u.pathname)) return;
  const net = load(e.request);
  e.waitUntil(net.catch(() => {}));
  e.respondWith((async () => {
    const copy = await (await caches.open(KEEP)).match("/");
    if (!copy) return net;
    return Promise.race([net.catch(() => copy), new Promise((f) => setTimeout(() => f(copy), 2000))]);
  })());
});
