const CACHE_NAME = "milkshield-pwa-v8";
const DATABASE_NAME = "milkshield_farmer_db";
const PRECACHE_ASSETS = [
  "/",
  "/farmer",
  "/images/maize-pile.jpg",
  "/images/feed-oilcake.jpg",
  "/images/feed-pellets.jpg",
  "/images/feed-woman.jpg",
  "/images/maize-example.jpg",
  "/images/damage-none.jpg",
  "/images/damage-little.jpg",
  "/images/damage-quarter.jpg",
  "/images/damage-half.jpg",
  "/dashboard",
  "/manifest.json",
  "/icon.svg",
  "/models/yolov11n_maize_fp32.onnx",
  "/models/manifest.json",
  "/geo/bd_dairy_belt.geojson",
  "/audio/bn/red_02.ogg",
  "/audio/bn/red_feed_01.ogg",
  "/audio/bn/amber_02.ogg",
  "/audio/bn/green_02.ogg",
  "/audio/bn/abstain_photo_02.ogg",
  "/audio/bn/abstain_weather_02.ogg",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      // cache: "reload" bypasses the browser HTTP cache, so long-lived (immutable)
      // copies of an older asset can never be copied into a new worker's cache.
      .then((cache) =>
        cache.addAll(PRECACHE_ASSETS.map((url) => new Request(url, { cache: "reload" })))
      )
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key.startsWith("milkshield-pwa-") && key !== CACHE_NAME)
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const requestUrl = new URL(event.request.url);
  if (requestUrl.pathname.startsWith("/api/")) return;

  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      if (cachedResponse) return cachedResponse;
      return fetch(event.request).then((response) => {
        if (response.status === 200 && requestUrl.origin === self.location.origin) {
          const responseCopy = response.clone();
          void caches
            .open(CACHE_NAME)
            .then((cache) => cache.put(event.request, responseCopy))
            .catch((error) => console.error("MilkShield cache update failed", error));
        }
        return response;
      });
    })
  );
});

// The page sends the hashed build assets (JS chunks, ONNX Runtime WASM) it loaded
// before this worker took control, so offline inference works after the first visit.
self.addEventListener("message", (event) => {
  const data = event.data;
  if (!data || data.type !== "MILKSHIELD_PRECACHE" || !Array.isArray(data.urls)) return;
  const urls = data.urls.filter((url) => {
    try {
      const parsed = new URL(url);
      return parsed.origin === self.location.origin && parsed.pathname.startsWith("/_next/static/");
    } catch {
      return false;
    }
  });
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all(
        urls.map((url) =>
          cache.match(url).then((hit) =>
            hit ? undefined : cache.add(url).catch((error) => console.error("MilkShield precache failed", url, error))
          )
        )
      )
    )
  );
});

self.addEventListener("sync", (event) => {
  if (event.tag === "milkshield-scan-sync") {
    event.waitUntil(syncQueuedScans());
  }
});

function openDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DATABASE_NAME);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("IndexedDB open failed"));
    request.onupgradeneeded = () => {
      request.transaction?.abort();
      reject(new Error("Farmer IndexedDB has not been initialized"));
    };
  });
}

async function readAll(storeName) {
  const database = await openDatabase();
  try {
    return await new Promise((resolve, reject) => {
      const transaction = database.transaction(storeName, "readonly");
      const request = transaction.objectStore(storeName).getAll();
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error ?? new Error("IndexedDB read failed"));
      transaction.onabort = () => reject(transaction.error ?? new Error("IndexedDB read aborted"));
    });
  } finally {
    database.close();
  }
}

async function readApiBaseUrl() {
  const records = await readAll("deviceMeta");
  const value = records.find((record) => record.key === "api_base_url")?.value;
  if (typeof value !== "string" || value.length === 0) {
    throw new Error("Scan API endpoint is not configured in IndexedDB");
  }
  return value.replace(/\/+$/, "");
}

async function saveQueueRecord(record) {
  const database = await openDatabase();
  try {
    await new Promise((resolve, reject) => {
      const transaction = database.transaction("queuedScans", "readwrite");
      transaction.objectStore("queuedScans").put(record);
      transaction.oncomplete = () => resolve();
      transaction.onerror = () =>
        reject(transaction.error ?? new Error("IndexedDB update failed"));
      transaction.onabort = () =>
        reject(transaction.error ?? new Error("IndexedDB update aborted"));
    });
  } finally {
    database.close();
  }
}

function isScanResponse(value, record) {
  return (
    typeof value === "object" &&
    value !== null &&
    value.client_scan_uuid === record.payload.client_scan_uuid &&
    value.union_id === record.payload.union_id &&
    typeof value.synced_at_utc === "string" &&
    typeof value.photo_retained === "boolean" &&
    typeof value.kinetics === "object" &&
    value.kinetics !== null &&
    typeof value.advisory === "object" &&
    value.advisory !== null
  );
}

async function syncQueuedScans() {
  const records = await readAll("queuedScans");
  const pending = records.filter((record) => record.status === "pending");
  if (pending.length === 0) return;

  const apiBaseUrl = await readApiBaseUrl();
  const headers = { "Content-Type": "application/json" };
  const batchSize = pending.length === 1 ? 1 : 50;

  for (let offset = 0; offset < pending.length; offset += batchSize) {
    const batch = pending.slice(offset, offset + batchSize);
    try {
      const isSingle = pending.length === 1;
      const response = await fetch(
        `${apiBaseUrl}/api/v1/scans${isSingle ? "" : "/sync"}`,
        {
          method: "POST",
          headers,
          body: JSON.stringify(
            isSingle
              ? batch[0].payload
              : { items: batch.map((record) => record.payload) }
          ),
        }
      );
      if (!response.ok) {
        throw new Error(`Scan background sync failed with HTTP ${response.status}`);
      }

      const body = await response.json();
      const responses = isSingle
        ? [body]
        : body?.results;
      if (
        !Array.isArray(responses) ||
        (!isSingle && body.processed_count !== batch.length) ||
        responses.length !== batch.length
      ) {
        throw new Error("Scan background sync returned an invalid acknowledgement");
      }

      const byId = new Map(
        batch.map((record) => [record.payload.client_scan_uuid, record])
      );
      const acknowledgements = [];
      for (const result of responses) {
        const record = byId.get(result?.client_scan_uuid);
        if (!record || !isScanResponse(result, record)) {
          throw new Error("Scan background sync acknowledged an unknown record");
        }
        byId.delete(record.payload.client_scan_uuid);
        acknowledgements.push({
          ...record,
          status: "synced",
          syncedAt: result.synced_at_utc,
          lastError: undefined,
        });
      }
      if (byId.size !== 0) {
        throw new Error("Scan background sync omitted a queued record");
      }
      await Promise.all(acknowledgements.map(saveQueueRecord));
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Scan background sync failed";
      await Promise.all(
        batch.map((record) => saveQueueRecord({ ...record, lastError: message }))
      );
      throw error;
    }
  }
}
