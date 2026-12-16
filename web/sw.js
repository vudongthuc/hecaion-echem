/* Opens the app from a kept copy of the start page when the web host does not answer within two seconds; otherwise the page
   comes from the web host. See pack_worker.js for why that happens; the packs are kept there. index.html keeps the first copy.
   Nothing here may wait for the network in "install" or "activate": the browser holds every visit back until they are done. */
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
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.mode !== "navigate" || u.origin !== self.location.origin || !PAGE.test(u.pathname)) return;
  const net = load(e.request);
  net.catch(() => {});
  e.respondWith((async () => {
    const copy = await (await caches.open(KEEP)).match("/");
    if (!copy) return net;
    return Promise.race([net.catch(() => copy), new Promise((f) => setTimeout(() => f(copy), 2000))]);
  })());
});
