import { z } from "zod";
import {
  BatchSyncResponseSchema,
  ScanCreateRequestSchema,
  ScanResponseSchema,
  type ScanCreateRequest,
  type ScanResponse,
} from "@/types/api";
import { API_BASE_URL } from "@/lib/api/client";

const BatchSyncRequestSchema = z.object({
  items: z.array(ScanCreateRequestSchema).min(1).max(50),
});

export async function postScan(payload: ScanCreateRequest): Promise<ScanResponse> {
  const parsedPayload = ScanCreateRequestSchema.parse(payload);
  const response = await fetch(`${API_BASE_URL}/api/v1/scans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(parsedPayload),
  });
  if (!response.ok) {
    throw new Error(`Scan sync failed with HTTP ${response.status}`);
  }

  const result = ScanResponseSchema.parse(await response.json());
  assertAcknowledgedScan(result, parsedPayload);
  return result;
}

export async function postScanBatch(
  payloads: ScanCreateRequest[]
): Promise<ScanResponse[]> {
  const request = BatchSyncRequestSchema.parse({ items: payloads });
  const response = await fetch(`${API_BASE_URL}/api/v1/scans/sync`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!response.ok) {
    throw new Error(`Batch scan sync failed with HTTP ${response.status}`);
  }

  const result = BatchSyncResponseSchema.parse(await response.json());
  if (result.processed_count !== request.items.length) {
    throw new Error("Batch scan sync acknowledged an unexpected item count");
  }
  const expected = new Map(
    request.items.map((item) => [item.client_scan_uuid, item.union_id])
  );
  if (result.results.length !== expected.size) {
    throw new Error("Batch scan sync did not acknowledge every queued scan");
  }
  const acknowledged = new Set<string>();
  for (const scan of result.results) {
    const expectedUnion = expected.get(scan.client_scan_uuid);
    if (!expectedUnion || scan.union_id !== expectedUnion) {
      throw new Error("Batch scan sync returned an unrequested scan");
    }
    acknowledged.add(scan.client_scan_uuid);
  }
  if (acknowledged.size !== expected.size) {
    throw new Error("Batch scan sync did not acknowledge every queued scan");
  }
  return result.results;
}

function assertAcknowledgedScan(
  response: ScanResponse,
  request: ScanCreateRequest
): void {
  if (
    response.client_scan_uuid !== request.client_scan_uuid ||
    response.union_id !== request.union_id
  ) {
    throw new Error("Scan sync response does not match the submitted scan");
  }
}
