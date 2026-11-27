import { VisionResult, VisionResultSchema } from "@/types/api";

export type VisionPresetId = "sirajganj" | "savar" | "bogura" | "blurry";
export type MockPresetName = VisionPresetId;

function makeZeroGrid(): number[][] {
  return Array.from({ length: 16 }, () => Array.from({ length: 16 }, () => 0));
}

function makePeakGrid(cx: number, cy: number, intensity: number): number[][] {
  return Array.from({ length: 16 }, (_, y) =>
    Array.from({ length: 16 }, (__, x) => {
      const d2 = (x - cx) ** 2 + (y - cy) ** 2;
      const val = intensity * Math.exp(-d2 / 8.0);
      return Number(Math.min(1, Math.max(0.02, val)).toFixed(2));
    })
  );
}

const VISION_PRESETS: Record<VisionPresetId, VisionResult> = {
  sirajganj: VisionResultSchema.parse({
    status: "OK",
    quality: {
      laplacianVariance: 142.8,
      meanLuminance: 128.4,
      passed: true,
      rejectionReason: null,
    },
    damagedKernelPct: 34.0,
    detections: [
      { x: 0.14, y: 0.18, w: 0.12, h: 0.15, label: "mold_spot", confidence: 0.91 },
      { x: 0.42, y: 0.28, w: 0.14, h: 0.13, label: "cracked", confidence: 0.87 },
      { x: 0.63, y: 0.51, w: 0.11, h: 0.14, label: "insect_hole", confidence: 0.84 },
    ],
    heatmapGrid: makePeakGrid(4, 4, 0.95),
    inferenceMs: 62.4,
    modelVersion: "yolov11n-maize-int8-v1.0",
  }),
  savar: VisionResultSchema.parse({
    status: "OK",
    quality: {
      laplacianVariance: 118.2,
      meanLuminance: 134.1,
      passed: true,
      rejectionReason: null,
    },
    damagedKernelPct: 14.0,
    detections: [
      { x: 0.24, y: 0.31, w: 0.11, h: 0.12, label: "discolored", confidence: 0.81 },
      { x: 0.55, y: 0.44, w: 0.12, h: 0.11, label: "cracked", confidence: 0.77 },
    ],
    heatmapGrid: makePeakGrid(6, 7, 0.58),
    inferenceMs: 58.9,
    modelVersion: "yolov11n-maize-int8-v1.0",
  }),
  bogura: VisionResultSchema.parse({
    status: "OK",
    quality: {
      laplacianVariance: 165.4,
      meanLuminance: 141.2,
      passed: true,
      rejectionReason: null,
    },
    damagedKernelPct: 3.0,
    detections: [
      { x: 0.21, y: 0.22, w: 0.11, h: 0.11, label: "intact", confidence: 0.96 },
    ],
    heatmapGrid: makePeakGrid(10, 9, 0.21),
    inferenceMs: 55.1,
    modelVersion: "yolov11n-maize-int8-v1.0",
  }),
  blurry: VisionResultSchema.parse({
    status: "ABSTAIN",
    quality: {
      laplacianVariance: 18.4,
      meanLuminance: 38.5,
      passed: false,
      rejectionReason: "BLUR",
    },
    damagedKernelPct: 0.0,
    detections: [],
    heatmapGrid: makeZeroGrid(),
    inferenceMs: 4.2,
    modelVersion: "yolov11n-maize-int8-v1.0",
  }),
};

export function runMockVisionPreset(presetId: VisionPresetId): VisionResult {
  return VISION_PRESETS[presetId];
}
