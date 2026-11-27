import * as ort from "onnxruntime-web";
import { z } from "zod";
import {
  KernelLabelSchema,
  VisionResultSchema,
  type KernelLabel,
  type VisionResult,
} from "@/types/api";

const MODEL_PATH = "/models/yolov11n_maize_int8.onnx";
const MANIFEST_PATH = "/models/manifest.json";
const INPUT_SIZE = 640;
const CONFIDENCE_THRESHOLD = 0.45;
const MODEL_LABELS: KernelLabel[] = [
  "cracked",
  "insect_hole",
  "mold_spot",
  "discolored",
  "intact",
];

const ModelManifestSchema = z.object({
  model_version: z.string().min(1),
  calibrated: z.boolean(),
});
export type ModelManifest = z.infer<typeof ModelManifestSchema>;

export interface ImageQualityMetrics {
  meanBrightness: number;
  blurVariance: number;
  passed: boolean;
  rejectionReason: "BLUR" | "UNDEREXPOSED" | "OVEREXPOSED" | null;
}

let cachedSession: ort.InferenceSession | null = null;
let sessionPromise: Promise<ort.InferenceSession> | null = null;
let modelManifest: ModelManifest | null = null;

export function assessImageQuality(
  imageData: Pick<ImageData, "data" | "width" | "height">
): ImageQualityMetrics {
  const { data, width, height } = imageData;
  const totalPixels = width * height;
  if (totalPixels < 9 || data.length < totalPixels * 4) {
    return {
      meanBrightness: 0,
      blurVariance: 0,
      passed: false,
      rejectionReason: "BLUR",
    };
  }

  const luma = new Float32Array(totalPixels);
  let sumLuma = 0;
  for (let pixel = 0; pixel < totalPixels; pixel += 1) {
    const offset = pixel * 4;
    const value =
      0.299 * data[offset] + 0.587 * data[offset + 1] + 0.114 * data[offset + 2];
    luma[pixel] = value;
    sumLuma += value;
  }
  const meanBrightness = sumLuma / totalPixels;

  let laplacianSum = 0;
  let laplacianSquareSum = 0;
  let samples = 0;
  const stride = Math.max(1, Math.floor(Math.min(width, height) / 120));
  for (let y = 1; y < height - 1; y += stride) {
    for (let x = 1; x < width - 1; x += stride) {
      const center = luma[y * width + x];
      const laplacian =
        luma[(y - 1) * width + x] +
        luma[(y + 1) * width + x] +
        luma[y * width + x - 1] +
        luma[y * width + x + 1] -
        4 * center;
      laplacianSum += laplacian;
      laplacianSquareSum += laplacian * laplacian;
      samples += 1;
    }
  }
  const meanLaplacian = samples > 0 ? laplacianSum / samples : 0;
  const blurVariance =
    samples > 0 ? laplacianSquareSum / samples - meanLaplacian ** 2 : 0;

  const rejectionReason =
    meanBrightness < 45
      ? "UNDEREXPOSED"
      : meanBrightness > 235
        ? "OVEREXPOSED"
        : blurVariance < 40
          ? "BLUR"
          : null;

  return {
    meanBrightness: Math.round(meanBrightness * 10) / 10,
    blurVariance: Math.max(0, Math.round(blurVariance * 10) / 10),
    passed: rejectionReason === null,
    rejectionReason,
  };
}

export async function warmupOnnxSession(): Promise<{
  ready: boolean;
  manifest: ModelManifest | null;
  error?: string;
}> {
  try {
    const [session, manifestResponse] = await Promise.all([
      loadSession(),
      fetch(MANIFEST_PATH, { cache: "force-cache" }),
    ]);
    if (!manifestResponse.ok) {
      throw new Error(`Vision model manifest unavailable (${manifestResponse.status})`);
    }
    const manifest = ModelManifestSchema.parse(await manifestResponse.json());
    if (session.inputNames.length !== 1 || session.outputNames.length !== 1) {
      throw new Error("Unsupported ONNX model interface");
    }
    modelManifest = manifest;
    cachedSession = session;
    return { ready: true, manifest };
  } catch (error) {
    return {
      ready: false,
      manifest: null,
      error: error instanceof Error ? error.message : "ONNX initialization failed",
    };
  }
}

export async function runOnnxFeedInference(
  source: HTMLImageElement | HTMLCanvasElement
): Promise<VisionResult> {
  const startedAt = performance.now();
  const canvas = document.createElement("canvas");
  canvas.width = INPUT_SIZE;
  canvas.height = INPUT_SIZE;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) throw new Error("Image quality gate could not initialize");
  context.drawImage(source, 0, 0, INPUT_SIZE, INPUT_SIZE);
  const imageData = context.getImageData(0, 0, INPUT_SIZE, INPUT_SIZE);
  const quality = assessImageQuality(imageData);
  if (!quality.passed) {
    return makeVisionResult({
      quality,
      status: "ABSTAIN",
      damagedKernelPct: 0,
      detections: [],
      heatmapGrid: emptyHeatmap(),
      inferenceMs: performance.now() - startedAt,
      modelVersion: modelManifest?.model_version ?? "unavailable",
    });
  }

  const session = cachedSession ?? (await loadSession());
  if (!modelManifest) {
    throw new Error("Vision model calibration manifest has not loaded");
  }
  const tensor = imageToTensor(imageData);
  const outputs = await session.run({
    [session.inputNames[0]]: tensor,
  });
  const output = outputs[session.outputNames[0]];
  if (!output || !(output.data instanceof Float32Array)) {
    throw new Error("ONNX model returned an unsupported output tensor");
  }

  const decoded = decodeYoloOutput(output.data, output.dims);
  if (!modelManifest.calibrated || decoded.detections.length === 0) {
    return makeVisionResult({
      quality,
      status: "ABSTAIN",
      damagedKernelPct: 0,
      detections: [],
      heatmapGrid: decoded.heatmapGrid,
      inferenceMs: performance.now() - startedAt,
      modelVersion: modelManifest.model_version,
    });
  }

  return makeVisionResult({
    quality,
    status: "OK",
    damagedKernelPct: decoded.damagedKernelPct,
    detections: decoded.detections,
    heatmapGrid: decoded.heatmapGrid,
    inferenceMs: performance.now() - startedAt,
    modelVersion: modelManifest.model_version,
  });
}

function loadSession(): Promise<ort.InferenceSession> {
  if (cachedSession) return Promise.resolve(cachedSession);
  if (!sessionPromise) {
    ort.env.wasm.numThreads = 1;
    sessionPromise = ort.InferenceSession.create(MODEL_PATH, {
      executionProviders: ["wasm"],
    }).finally(() => {
      sessionPromise = null;
    });
  }
  return sessionPromise;
}

function imageToTensor(imageData: ImageData): ort.Tensor {
  const pixelCount = INPUT_SIZE * INPUT_SIZE;
  const data = new Float32Array(pixelCount * 3);
  for (let pixel = 0; pixel < pixelCount; pixel += 1) {
    const sourceOffset = pixel * 4;
    data[pixel] = imageData.data[sourceOffset] / 255;
    data[pixelCount + pixel] = imageData.data[sourceOffset + 1] / 255;
    data[pixelCount * 2 + pixel] = imageData.data[sourceOffset + 2] / 255;
  }
  return new ort.Tensor("float32", data, [1, 3, INPUT_SIZE, INPUT_SIZE]);
}

interface DecodedYoloOutput {
  damagedKernelPct: number;
  detections: VisionResult["detections"];
  heatmapGrid: number[][];
}

function decodeYoloOutput(data: Float32Array, dims: readonly number[]): DecodedYoloOutput {
  if (dims.length !== 3 || dims[0] !== 1 || dims[1] !== 9 || dims[2] < 1) {
    throw new Error(`Unsupported ONNX output shape: ${dims.join("x")}`);
  }
  const anchorCount = dims[2];
  if (data.length !== 9 * anchorCount) {
    throw new Error("ONNX output tensor length does not match its shape");
  }

  const candidates: VisionResult["detections"] = [];
  for (let anchor = 0; anchor < anchorCount; anchor += 1) {
    let classIndex = 0;
    let confidence = 0;
    for (let classOffset = 0; classOffset < MODEL_LABELS.length; classOffset += 1) {
      const score = data[(4 + classOffset) * anchorCount + anchor];
      if (!Number.isFinite(score)) {
        throw new Error("ONNX output contains a non-finite confidence score");
      }
      if (score > confidence) {
        classIndex = classOffset;
        confidence = score;
      }
    }
    if (confidence < CONFIDENCE_THRESHOLD) continue;

    const centerX = normalizeCoordinate(data[anchor]);
    const centerY = normalizeCoordinate(data[anchorCount + anchor]);
    const boxWidth = normalizeSize(data[2 * anchorCount + anchor]);
    const boxHeight = normalizeSize(data[3 * anchorCount + anchor]);
    if (
      ![centerX, centerY, boxWidth, boxHeight].every(Number.isFinite) ||
      boxWidth <= 0 ||
      boxHeight <= 0
    ) {
      continue;
    }
    candidates.push({
      x: Math.max(0, Math.min(1, centerX - boxWidth / 2)),
      y: Math.max(0, Math.min(1, centerY - boxHeight / 2)),
      w: Math.min(boxWidth, 1),
      h: Math.min(boxHeight, 1),
      label: KernelLabelSchema.parse(MODEL_LABELS[classIndex]),
      confidence,
    });
  }

  const detections = nonMaximumSuppression(candidates, 0.45).slice(0, 60);
  const damagedCount = detections.filter((box) => box.label !== "intact").length;
  const damagedKernelPct =
    detections.length > 0
      ? Math.round((damagedCount / detections.length) * 1000) / 10
      : 0;

  return {
    damagedKernelPct,
    detections,
    heatmapGrid: makeActivationGrid(data, anchorCount),
  };
}

function normalizeCoordinate(value: number): number {
  return value > 1 ? value / INPUT_SIZE : value;
}

function normalizeSize(value: number): number {
  return value > 1 ? value / INPUT_SIZE : value;
}

function nonMaximumSuppression(
  boxes: VisionResult["detections"],
  iouThreshold: number
): VisionResult["detections"] {
  const sorted = [...boxes].sort((a, b) => b.confidence - a.confidence);
  const kept: VisionResult["detections"] = [];
  while (sorted.length > 0 && kept.length < 100) {
    const selected = sorted.shift();
    if (!selected) break;
    kept.push(selected);
    for (let index = sorted.length - 1; index >= 0; index -= 1) {
      const candidate = sorted[index];
      if (
        candidate.label === selected.label &&
        intersectionOverUnion(candidate, selected) > iouThreshold
      ) {
        sorted.splice(index, 1);
      }
    }
  }
  return kept;
}

function intersectionOverUnion(
  left: VisionResult["detections"][number],
  right: VisionResult["detections"][number]
): number {
  const intersectionWidth = Math.max(
    0,
    Math.min(left.x + left.w, right.x + right.w) - Math.max(left.x, right.x)
  );
  const intersectionHeight = Math.max(
    0,
    Math.min(left.y + left.h, right.y + right.h) - Math.max(left.y, right.y)
  );
  const intersection = intersectionWidth * intersectionHeight;
  const union = left.w * left.h + right.w * right.h - intersection;
  return union > 0 ? intersection / union : 0;
}

function makeActivationGrid(data: Float32Array, anchors: number): number[][] {
  const gridSize = 16;
  return Array.from({ length: gridSize }, (_, gridY) =>
    Array.from({ length: gridSize }, (_, gridX) => {
      const startX = Math.floor((gridX / gridSize) * 80);
      const endX = Math.max(startX + 1, Math.floor(((gridX + 1) / gridSize) * 80));
      const startY = Math.floor((gridY / gridSize) * 80);
      const endY = Math.max(startY + 1, Math.floor(((gridY + 1) / gridSize) * 80));
      let maximum = 0;
      for (let y = startY; y < endY; y += 1) {
        for (let x = startX; x < endX; x += 1) {
          const anchor = y * 80 + x;
          if (anchor >= anchors) continue;
          for (let channel = 4; channel < 9; channel += 1) {
            maximum = Math.max(maximum, data[channel * anchors + anchor]);
          }
        }
      }
      return Math.max(0, Math.min(1, maximum));
    })
  );
}

function makeVisionResult(params: {
  quality: ImageQualityMetrics;
  status: "OK" | "ABSTAIN";
  damagedKernelPct: number;
  detections: VisionResult["detections"];
  heatmapGrid: number[][];
  inferenceMs: number;
  modelVersion: string;
}): VisionResult {
  return VisionResultSchema.parse({
    status: params.status,
    quality: {
      laplacianVariance: params.quality.blurVariance,
      meanLuminance: params.quality.meanBrightness,
      passed: params.quality.passed,
      rejectionReason: params.quality.rejectionReason,
    },
    damagedKernelPct: params.damagedKernelPct,
    detections: params.detections,
    heatmapGrid: params.heatmapGrid,
    inferenceMs: Math.max(0, params.inferenceMs),
    modelVersion: params.modelVersion,
  });
}

function emptyHeatmap(): number[][] {
  return Array.from({ length: 16 }, () => Array<number>(16).fill(0));
}
