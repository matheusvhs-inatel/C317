/* Service worker do PWA.
 *  - Páginas: rede primeiro; sem conexão, mostra /offline.
 *  - Estáticos (/_next/static, /icons, /brand): cache primeiro.
 *  - Dados da API (outra origem): nunca interceptados, para a "fonte" e a "última atualização"
 *    exibidas nos gráficos refletirem sempre a publicação mais recente.
 * Para publicar uma nova versão do cache, incremente CACHE_VERSION.
 */
const CACHE_VERSION = "v2";
const CACHE = `obs-turismo-${CACHE_VERSION}`;
const PRECACHE = [
  "/offline",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/brand/observatorio.png",
  "/brand/prefeitura.png",
  "/brand/smcelt.png",
  "/brand/comtur.png",
  "/brand/circuito-mantiqueira.png",
  "/brand/minas-gerais.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;

  if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(() => caches.match("/offline")));
    return;
  }

  if (url.pathname.startsWith("/_next/static/") || url.pathname.startsWith("/icons/") || url.pathname.startsWith("/brand/")) {
    event.respondWith(
      caches.match(request).then(
        (cached) =>
          cached ||
          fetch(request).then((response) => {
            const copy = response.clone();
            caches.open(CACHE).then((cache) => cache.put(request, copy));
            return response;
          }),
      ),
    );
  }
});
