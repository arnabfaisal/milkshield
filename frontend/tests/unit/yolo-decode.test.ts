import { describe, expect, it } from "vitest";
import { decodeYoloOutput, type ModelManifest } from "@/lib/vision/onnxVision";

const ANCHORS = 8400;

/** Build a [1, 4 + classes, 8400] YOLO head output with the given anchors set. */
function makeOutput(
  classes: number,
  boxes: Array<{ anchor: number; cx: number; cy: number; w: number; h: number; scores: number[] }>
): { data: Float32Array; dims: number[] } {
  const channels = 4 + classes;
  const data = new Float32Array(channels * ANCHORS);
  for (const box of boxes) {
    data[box.anchor] = box.cx;
    data[ANCHORS + box.anchor] = box.cy;
    data[2 * ANCHORS + box.anchor] = box.w;
    data[3 * ANCHORS + box.anchor] = box.h;
    box.scores.forEach((score, index) => {
      data[(4 + index) * ANCHORS + box.anchor] = score;
    });
  }
  return { data, dims: [1, channels, ANCHORS] };
}

const twoClass: ModelManifest = {
  model_version: "test-2class",
  calibrated: true,
  labels: ["healthy", "unhealthy"],
  confidence_threshold: 0.3,
  preprocess: "letterbox",
};

describe("YOLO decoder driven by the model manifest", () => {
  it("decodes a 2-class healthy/unhealthy head and reports the unhealthy share", () => {
    const { data, dims } = makeOutput(2, [
      { anchor: 10, cx: 100, cy: 100, w: 40, h: 40, scores: [0.9, 0.05] },
      { anchor: 20, cx: 300, cy: 300, w: 40, h: 40, scores: [0.1, 0.8] },
      { anchor: 30, cx: 500, cy: 500, w: 40, h: 40, scores: [0.2, 0.25] }, // below threshold
    ]);
    const decoded = decodeYoloOutput(data, dims, twoClass, null);
    expect(decoded.detections.map((d) => d.label).sort()).toEqual(["healthy", "unhealthy"]);
    expect(decoded.damagedKernelPct).toBe(50);
  });

  it("maps letterboxed boxes back onto the original photo", () => {
    // 4:3 landscape photo -> drawn 640x480, padded 80px top and bottom
    const frame = { offsetX: 0, offsetY: 80 / 640, scaleX: 1, scaleY: 480 / 640 };
    const { data, dims } = makeOutput(2, [
      { anchor: 5, cx: 320, cy: 320, w: 64, h: 48, scores: [0.1, 0.9] },
    ]);
    const [box] = decodeYoloOutput(data, dims, twoClass, frame).detections;
    expect(box.x + box.w / 2).toBeCloseTo(0.5, 5);
    expect(box.y + box.h / 2).toBeCloseTo(0.5, 5);
    expect(box.w).toBeCloseTo(0.1, 5);
    expect(box.h).toBeCloseTo(0.1, 5);
  });

  it("rejects a model whose output does not match the manifest labels", () => {
    const { data, dims } = makeOutput(5, []);
    expect(() => decodeYoloOutput(data, dims, twoClass, null)).toThrow(/expected 1x6xN/);
  });

  it("keeps the Phase 1 five-label layout when the manifest lists no labels", () => {
    const legacy: ModelManifest = { model_version: "phase1", calibrated: false };
    const { data, dims } = makeOutput(5, [
      { anchor: 1, cx: 200, cy: 200, w: 30, h: 30, scores: [0, 0, 0.9, 0, 0] },
    ]);
    const decoded = decodeYoloOutput(data, dims, legacy, null);
    expect(decoded.detections[0].label).toBe("mold_spot");
    expect(decoded.damagedKernelPct).toBe(100);
  });
});
