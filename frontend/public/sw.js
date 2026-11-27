const CACHE_NAME = "milkshield-pwa-v1";
const PRECACHE_ASSETS = [
  "/farmer",
  "/dashboard",
  "/manifest.json",
  "/icon.svg",
  "/models/yolov11n_maize_int8.onnx",
  "/geo/bd_dairy_belt.geojson",
  "/audio/bn/red_01.ogg",
  "/audio/bn/amber_01.ogg",
  "/audio/bn/green_01.ogg",
  "/audio/bn/abstain_photo_01.ogg",
  "/audio/bn/abstain_weather_01.ogg"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.pathname.startsWith("/api/")) return;

  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) return cached;
      return fetch(event.request).then((response) => {
        if (response && response.status === 200 && url.origin === self.location.origin) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
        }
        return response;
      });
    })
  );
});
