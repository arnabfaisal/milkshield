import { describe, expect, it } from "vitest";
import { playBanglaAlert } from "@/lib/audio/banglaPlayer";
import { computeLocalKinetics } from "@/lib/kinetics/localKinetics";
import { assessImageQuality, hasSingleKernelCaution } from "@/lib/vision/onnxVision";
import type { InterventionType } from "@/types/api";

function makeImageData(fill: (x: number, y: number) => number): ImageData {
  const width = 32;
  const height = 32;
  const data = new Uint8ClampedArray(width * height * 4);
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const offset = (y * width + x) * 4;
      const brightness = fill(x, y);
      data[offset] = brightness;
      data[offset + 1] = brightness;
      data[offset + 2] = brightness;
      data[offset + 3] = 255;
    }
  }
  return { data, width, height, colorSpace: "srgb" } as ImageData;
}

describe("farmer PWA safety and offline helpers", () => {
  it("abstains for dark, overexposed, and blurry images before inference", () => {
    expect(assessImageQuality(makeImageData(() => 20)).rejectionReason).toBe(
      "UNDEREXPOSED"
    );
    expect(assessImageQuality(makeImageData(() => 245)).rejectionReason).toBe(
      "OVEREXPOSED"
    );
    expect(assessImageQuality(makeImageData(() => 110)).rejectionReason).toBe("BLUR");
  });

  it("allows a sharp, daylight image through the quality gate", () => {
    const result = assessImageQuality(
      makeImageData((x, y) => ((x + y) % 2 === 0 ? 70 : 180))
    );
    expect(result.passed).toBe(true);
    expect(result.rejectionReason).toBeNull();
  });

  it("withholds risk when weather is missing and changes projections for storage toggles", () => {
    const missingWeather = computeLocalKinetics({
      damagedKernelPct: 34,
      storageDays: 21,
      tempC: 32,
      rhPct: 86,
      intervention: "none",
      weatherAvailable: false,
    });
    expect(missingWeather.tier).toBe("ABSTAIN");
    expect(missingWeather.trajectory).toHaveLength(0);

    const run = (intervention: InterventionType) =>
      computeLocalKinetics({
        damagedKernelPct: 34,
        storageDays: 21,
        tempC: 32,
        rhPct: 86,
        intervention,
      });
    expect(run("sundry").reductionPct).toBe(35);
    expect(run("pics").reductionPct).toBe(55);
    expect(run("pics").projectedMilkAfm1NgL).toBeLessThan(
      run("sundry").projectedMilkAfm1NgL
    );

    const lowRisk = computeLocalKinetics({
      damagedKernelPct: 0,
      storageDays: 1,
      tempC: 20,
      rhPct: 45,
      intervention: "none",
    });
    expect(lowRisk.daysUntilHighRisk).toBe(30);
  });

  it("uses the deterministic chime fallback when HTML audio is unavailable", async () => {
    let ended = false;
    const result = await playBanglaAlert("/audio/bn/red_02.ogg", "RED", () => {
      ended = true;
    });
    expect(result.mode).toBe("chime");
    expect(ended).toBe(true);
  });

  it("flags single-kernel detections for caution routing", () => {
    expect(hasSingleKernelCaution([])).toBe(false);
    expect(
      hasSingleKernelCaution([
        { x: 0.1, y: 0.1, w: 0.2, h: 0.2, label: "healthy", confidence: 0.85 },
      ])
    ).toBe(true);
    expect(
      hasSingleKernelCaution([
        { x: 0.1, y: 0.1, w: 0.2, h: 0.2, label: "healthy", confidence: 0.85 },
        { x: 0.4, y: 0.4, w: 0.2, h: 0.2, label: "healthy", confidence: 0.9 },
      ])
    ).toBe(false);
  });
});
