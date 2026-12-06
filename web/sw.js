// Tiny service worker: keeps the page shell cached so a returning visitor sees Vaada (and the
// "waking up the free server" message) instantly while the free server spins up.
const CACHE = "vaada-shell-v1";
const SHELL = ["/", "/static/styles.css", "/static/app.js", "/static/voice.js", "/static/audio-worklets/capture.js"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/") || url.pathname === "/healthz") return;
  // network first (fresh code), fall back to the cached shell when the server is asleep
  e.respondWith(
    Promise.race([
      fetch(e.request).then((r) => { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); return r; }),
      new Promise((_, rej) => setTimeout(() => rej(new Error("slow")), 4000)),
    ]).catch(() => caches.match(e.request).then((r) => r || fetch(e.request)))
  );
});
