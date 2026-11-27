import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import {
  AdvisoryRegistryResponseSchema,
  DashboardOverviewResponseSchema,
  PassportVerifyResponseSchema,
  ScanResponseSchema,
  VisionResultSchema,
} from "@/types/api";
import { MOCK_ADVISORY_REGISTRY, mockApiAdapter } from "@/lib/api/mockAdapter";
import { runMockVisionPreset } from "@/lib/vision/mockVisionAdapter";

const REPO_ROOT = path.resolve(__dirname, "../../..");

describe("MilkShield Milestone 0 Contracts & Fixtures", () => {
  it("validates mockVisionAdapter presets against VisionResultSchema and abstention rule", () => {
    const sirajganj = VisionResultSchema.parse(runMockVisionPreset("sirajganj"));
    expect(sirajganj.status).toBe("OK");
    expect(sirajganj.damagedKernelPct).toBe(34);

    const blurry = VisionResultSchema.parse(runMockVisionPreset("blurry"));
    expect(blurry.status).toBe("ABSTAIN");
    expect(blurry.quality.passed).toBe(false);
    expect(blurry.quality.rejectionReason).toBe("BLUR");
  });

  it("matches docs/contracts/advisories.v1.json and forbids 'toxin-free' / '100% safe' claims", () => {
    const raw = fs.readFileSync(
      path.join(REPO_ROOT, "docs", "contracts", "advisories.v1.json"),
      "utf-8"
    );
    const parsedDisk = JSON.parse(raw) as {
      disclaimer_text: string;
      scripts: Record<
        string,
        {
          tier: string;
          badge_label: string;
          audio_asset_path: string;
          bangla_text: string;
          english_text: string;
          allow_sync: boolean;
        }
      >;
    };

    const parsedMock = AdvisoryRegistryResponseSchema.parse(MOCK_ADVISORY_REGISTRY);
    expect(parsedMock.disclaimer_text).toBe(parsedDisk.disclaimer_text);

    for (const [id, entry] of Object.entries(parsedDisk.scripts)) {
      const mockEntry = parsedMock.scripts[id as keyof typeof parsedMock.scripts];
      expect(mockEntry.tier).toBe(entry.tier);
      expect(mockEntry.bangla_text).toBe(entry.bangla_text);
      expect(mockEntry.english_text).toBe(entry.english_text);
      expect(mockEntry.audio_asset_path).toBe(entry.audio_asset_path);

      const combined = `${entry.english_text} ${entry.bangla_text}`.toLowerCase();
      expect(combined).not.toContain("toxin-free");
      expect(combined).not.toContain("100% safe");
    }
  });

  it("validates mockApiAdapter dashboard, verify, and blurry scan abstention", async () => {
    const overview = DashboardOverviewResponseSchema.parse(
      await mockApiAdapter.getDashboardOverview()
    );
    expect(overview.villages).toHaveLength(6);
    expect(JSON.stringify(overview)).not.toContain("device_client_id");

    const passport = PassportVerifyResponseSchema.parse(
      await mockApiAdapter.verifyLotPassport("MS-BD-2026-8841")
    );
    expect(passport.status).toBe("VALID");

    const scanRes = ScanResponseSchema.parse(
      await mockApiAdapter.submitScan({
        client_scan_uuid: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        device_client_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        union_id: "sherpur",
        feed_type: "maize",
        vision_summary: {
          status: "ABSTAIN",
          quality_passed: false,
          rejection_reason: "BLUR",
          damaged_kernel_pct: 0,
          model_version: "yolov11n-maize-int8-v1.0",
        },
        days_stored: 4,
        intervention: "none",
        share_photo_opt_in: false,
        photo_b64: "secret-photo-bytes",
      })
    );
    expect(scanRes.advisory.tier).toBe("ABSTAIN");
    expect(scanRes.advisory.allow_sync).toBe(false);
    expect(scanRes.photo_retained).toBe(false);
  });

  it("verifies bd_dairy_belt.geojson contains Bangladesh boundary + 6 dairy union centroids", () => {
    const geoRaw = fs.readFileSync(
      path.join(REPO_ROOT, "frontend", "public", "geo", "bd_dairy_belt.geojson"),
      "utf-8"
    );
    const geo = JSON.parse(geoRaw) as {
      type: string;
      features: Array<{
        properties: { feature_kind: string; union_id?: string };
        geometry: { type: string };
      }>;
    };
    expect(geo.type).toBe("FeatureCollection");
    const boundaries = geo.features.filter(
      (f) => f.properties.feature_kind === "country_boundary"
    );
    const unions = geo.features.filter(
      (f) => f.properties.feature_kind === "dairy_union"
    );
    expect(boundaries).toHaveLength(1);
    expect(unions).toHaveLength(6);
    const unionIds = unions.map((u) => u.properties.union_id).sort();
    expect(unionIds).toEqual([
      "bera",
      "patiya",
      "savar",
      "shahjadpur",
      "sherpur",
      "sirajdikhan",
    ]);
  });
});
