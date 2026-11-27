import { afterEach, describe, expect, it, vi } from "vitest";
import { MOCK_ADVISORY_REGISTRY } from "@/lib/api/mockAdapter";
import { postScan, postScanBatch } from "@/lib/api/scanSync";
import type { ScanCreateRequest } from "@/types/api";

const DEVICE_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";

function makePayload(uuid: string, unionId = "shahjadpur"): ScanCreateRequest {
  return {
    client_scan_uuid: uuid,
    device_client_id: DEVICE_ID,
    union_id: unionId,
    feed_type: "maize",
    vision_summary: {
      status: "OK",
      quality_passed: true,
      damaged_kernel_pct: 12,
      model_version: "test-calibrated-model",
    },
    days_stored: 5,
    intervention: "none",
    share_photo_opt_in: false,
  };
}

function makeResponse(payload: ScanCreateRequest) {
  return {
    client_scan_uuid: payload.client_scan_uuid,
    union_id: payload.union_id,
    kinetics: {
      status: "OK",
      abstention_reason: null,
      estimated_feed_afb1_ug_kg: 12,
      projected_milk_afm1_ng_l: 40,
      days_to_high_risk: 9,
      trajectory_7d: [],
      eu_limit_ng_l: 50,
    },
    advisory: MOCK_ADVISORY_REGISTRY.scripts.MS_AMBER_01,
    photo_retained: false,
    synced_at_utc: "2026-11-28T00:00:00Z",
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("farmer scan API sync", () => {
  it("posts a single scan to the single-scan endpoint and validates its acknowledgement", async () => {
    const payload = makePayload("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(makeResponse(payload)), { status: 201 })
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(postScan(payload)).resolves.toMatchObject({
      client_scan_uuid: payload.client_scan_uuid,
    });
    expect(fetchMock.mock.calls[0][0]).toContain("/api/v1/scans");
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toMatchObject(payload);
  });

  it("posts queued scans using the backend batch { items } contract", async () => {
    const payloads = [
      makePayload("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
      makePayload("cccccccc-cccc-4ccc-8ccc-cccccccccccc", "savar"),
    ];
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          processed_count: payloads.length,
          results: payloads.map(makeResponse),
        }),
        { status: 200 }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(postScanBatch(payloads)).resolves.toHaveLength(2);
    expect(fetchMock.mock.calls[0][0]).toContain("/api/v1/scans/sync");
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual({
      items: payloads,
    });
  });

  it("rejects malformed or partial batch acknowledgements instead of clearing the queue", async () => {
    const payloads = [
      makePayload("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
      makePayload("cccccccc-cccc-4ccc-8ccc-cccccccccccc", "savar"),
    ];
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          processed_count: 1,
          results: [makeResponse(payloads[0])],
        }),
        { status: 200 }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(postScanBatch(payloads)).rejects.toThrow(
      "acknowledged an unexpected item count"
    );
  });
});
