import Dexie, { type Table } from "dexie";
import { z } from "zod";
import { postScan, postScanBatch } from "@/lib/api/scanSync";
import { API_BASE_URL } from "@/lib/api/client";
import {
  ScanCreateRequestSchema,
  UnionWeatherSeriesSchema,
  type ScanCreateRequest,
  type ScanResponse,
  type UnionWeatherSeries,
} from "@/types/api";

type DeviceMetaKey = "device_client_id" | "union_id" | "api_base_url";

export interface DeviceMetaRecord {
  key: DeviceMetaKey;
  value: string;
}

export interface QueuedScanRecord {
  id?: number;
  clientScanId: string;
  payload: ScanCreateRequest;
  status: "pending" | "synced";
  createdAt: string;
  syncedAt?: string;
  lastError?: string;
}

export interface WeatherCacheRecord {
  unionId: string;
  weather: UnionWeatherSeries;
  cachedAt: string;
}

const QueuedScanRecordSchema = z.object({
  id: z.number().int().positive().optional(),
  clientScanId: z.string().uuid(),
  payload: ScanCreateRequestSchema,
  status: z.enum(["pending", "synced"]),
  createdAt: z.string().datetime(),
  syncedAt: z.string().datetime().optional(),
  lastError: z.string().optional(),
});

const DeviceClientIdSchema = z.string().uuid();
const UnionIdSchema = z.string().trim().min(1).max(64);

const WeatherCacheRecordSchema = z.object({
  unionId: z.string().min(1),
  weather: UnionWeatherSeriesSchema,
  cachedAt: z.string().datetime(),
});

class MilkShieldFarmerDB extends Dexie {
  deviceMeta!: Table<DeviceMetaRecord, DeviceMetaKey>;
  queuedScans!: Table<QueuedScanRecord, number>;
  weatherCache!: Table<WeatherCacheRecord, string>;

  constructor() {
    super("milkshield_farmer_db");
    this.version(1).stores({
      deviceMeta: "key",
      queuedScans: "++id, clientScanId, status, createdAt",
    });
    this.version(2).stores({
      deviceMeta: "key",
      queuedScans: "++id, clientScanId, status, createdAt",
      weatherCache: "unionId, cachedAt",
    });
  }
}

export const farmerDb = new MilkShieldFarmerDB();

function generateUuidV4(): string {
  if (typeof crypto === "undefined" || !crypto.randomUUID) {
    throw new Error("Secure UUID generation is unavailable in this browser");
  }
  return crypto.randomUUID();
}

export async function getOrCreateDeviceIdentity(
  defaultUnionId = "shahjadpur"
): Promise<{ deviceClientId: string; unionId: string }> {
  return farmerDb.transaction("rw", farmerDb.deviceMeta, async () => {
    const [existingId, existingUnion] = await Promise.all([
      farmerDb.deviceMeta.get("device_client_id"),
      farmerDb.deviceMeta.get("union_id"),
    ]);
    const deviceClientId = DeviceClientIdSchema.parse(
      existingId?.value ?? generateUuidV4()
    );
    const unionId = UnionIdSchema.parse(existingUnion?.value ?? defaultUnionId);

    if (!existingId) {
      await farmerDb.deviceMeta.put({
        key: "device_client_id",
        value: deviceClientId,
      });
    }
    if (!existingUnion) {
      await farmerDb.deviceMeta.put({ key: "union_id", value: unionId });
    }
    await farmerDb.deviceMeta.put({
      key: "api_base_url",
      value: API_BASE_URL.replace(/\/+$/, ""),
    });

    return { deviceClientId, unionId };
  });
}

export async function setSelectedUnionId(unionId: string): Promise<void> {
  const normalizedUnionId = unionId.trim();
  if (!normalizedUnionId) {
    throw new Error("A valid union must be selected");
  }
  await farmerDb.deviceMeta.put({ key: "union_id", value: normalizedUnionId });
}

export async function enqueueScan(
  rawPayload: ScanCreateRequest
): Promise<QueuedScanRecord> {
  const payload = ScanCreateRequestSchema.parse(rawPayload);
  const record = QueuedScanRecordSchema.parse({
    clientScanId: payload.client_scan_uuid,
    payload,
    status: "pending",
    createdAt: new Date().toISOString(),
  });
  const id = await farmerDb.queuedScans.add(record);
  return { ...record, id };
}

export async function getPendingScanCount(): Promise<number> {
  return farmerDb.queuedScans.where("status").equals("pending").count();
}

export async function getRecentQueuedScans(
  limit = 5
): Promise<QueuedScanRecord[]> {
  const records = await farmerDb.queuedScans
    .orderBy("id")
    .reverse()
    .limit(limit)
    .toArray();
  return records.map((record) => QueuedScanRecordSchema.parse(record));
}

export async function cacheUnionWeather(
  unionId: string,
  weather: UnionWeatherSeries
): Promise<void> {
  if (weather.union_id !== unionId) {
    throw new Error("Weather response does not match the selected union");
  }
  const record = WeatherCacheRecordSchema.parse({
    unionId,
    weather,
    cachedAt: new Date().toISOString(),
  });
  await farmerDb.weatherCache.put(record);
}

export async function getCachedUnionWeather(
  unionId: string
): Promise<WeatherCacheRecord | undefined> {
  const record = await farmerDb.weatherCache.get(unionId);
  return record ? WeatherCacheRecordSchema.parse(record) : undefined;
}

export interface ScanSyncResult {
  syncedCount: number;
  failedCount: number;
  responses: ScanResponse[];
  errors: string[];
}

let activeSync: Promise<ScanSyncResult> | null = null;

export function syncPendingScans(): Promise<ScanSyncResult> {
  if (activeSync) return activeSync;
  activeSync = performPendingScanSync().finally(() => {
    activeSync = null;
  });
  return activeSync;
}

async function performPendingScanSync(): Promise<ScanSyncResult> {
  const records = (await farmerDb.queuedScans
    .where("status")
    .equals("pending")
    .sortBy("createdAt")).map((record) => QueuedScanRecordSchema.parse(record));
  if (records.length === 0) {
    return { syncedCount: 0, failedCount: 0, responses: [], errors: [] };
  }
  if (typeof navigator !== "undefined" && !navigator.onLine) {
    return {
      syncedCount: 0,
      failedCount: records.length,
      responses: [],
      errors: ["Device is offline; scans remain queued"],
    };
  }

  const result: ScanSyncResult = {
    syncedCount: 0,
    failedCount: 0,
    responses: [],
    errors: [],
  };
  if (records.length === 1) {
    await syncSingleRecord(records[0], result);
    return result;
  }

  for (let offset = 0; offset < records.length; offset += 50) {
    const batch = records.slice(offset, offset + 50);
    try {
      const responses = await postScanBatch(batch.map((record) => record.payload));
      const responseById = new Map(
        responses.map((response) => [response.client_scan_uuid, response])
      );
      const syncedAt = new Date().toISOString();
      const acknowledged: Array<{
        record: QueuedScanRecord & { id: number };
        response: ScanResponse;
      }> = [];
      for (const record of batch) {
        const response = responseById.get(record.payload.client_scan_uuid);
        const id = record.id;
        if (!response || id === undefined) {
          throw new Error("A queued scan was not acknowledged for sync");
        }
        acknowledged.push({ record: { ...record, id }, response });
      }
      await farmerDb.transaction("rw", farmerDb.queuedScans, async () => {
        await Promise.all(
          acknowledged.map(({ record }) =>
            farmerDb.queuedScans.update(record.id, {
              status: "synced",
              syncedAt,
              lastError: undefined,
            })
          )
        );
      });
      result.responses.push(...acknowledged.map(({ response }) => response));
      result.syncedCount += acknowledged.length;
    } catch (error) {
      const message = errorMessage(error);
      result.failedCount += batch.length;
      result.errors.push(message);
      await Promise.all(
        batch.map((record) =>
          record.id === undefined
            ? Promise.resolve()
            : farmerDb.queuedScans.update(record.id, { lastError: message })
        )
      );
    }
  }
  return result;
}

async function syncSingleRecord(
  record: QueuedScanRecord,
  result: ScanSyncResult
): Promise<void> {
  if (record.id === undefined) {
    throw new Error("Queued scan is missing its IndexedDB key");
  }
  try {
    const response = await postScan(record.payload);
    await farmerDb.queuedScans.update(record.id, {
      status: "synced",
      syncedAt: new Date().toISOString(),
      lastError: undefined,
    });
    result.responses.push(response);
    result.syncedCount = 1;
  } catch (error) {
    const message = errorMessage(error);
    await farmerDb.queuedScans.update(record.id, { lastError: message });
    result.failedCount = 1;
    result.errors.push(message);
  }
}

export async function requestBackgroundScanSync(): Promise<boolean> {
  if (typeof navigator === "undefined" || !("serviceWorker" in navigator)) {
    return false;
  }
  const registration = await navigator.serviceWorker.ready;
  const syncRegistration = registration as ServiceWorkerRegistration & {
    sync?: { register: (tag: string) => Promise<void> };
  };
  if (!syncRegistration.sync) return false;
  await syncRegistration.sync.register("milkshield-scan-sync");
  return true;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Scan sync failed";
}
