import * as ort from "onnxruntime-web";
import { z } from "zod";
import {
  KernelLabelSchema,
  VisionResultSchema,
  type KernelLabel,
  type VisionResult,
} from "@/types/api";

const MODEL_PATH = "/models/yolov11n_maize_fp32.onnx";
const MANIFEST_PATH = "/models/manifest.json";
const INPUT_SIZE = 640;
const DEFAULT_CONFIDENCE_THRESHOLD = 0.45;
/**
 * Minimum Laplacian variance (on the 640x640 view) for a photo to count as sharp.
 * Calibrated on White Maize Kernels test photos: sharp phone photos of kernels on a
 * plain background score 9.5–26, while the same photos with a light Gaussian blur
 * (sigma = 0.3% of width) score <= 1.9. The former value (40) rejected every real photo.
 */
const MIN_BLUR_VARIANCE = 4;
const LETTERBOX_FILL = 114;
/** Labels that count as sound kernels when computing the damaged-kernel share. */
const SOUND_LABELS: ReadonlySet<KernelLabel> = new Set<KernelLabel>(["intact", "healthy"]);
/** Phase 1 fixture label order; a trained model declares its own labels in manifest.json. */
const DEFAULT_MODEL_LABELS: KernelLabel[] = [
  "cracked",
  "insect_hole",
  "mold_spot",
  "discolored",
  "intact",
];

const ModelManifestSchema = z.object({
  model_version: z.string().min(1),
  calibrated: z.boolean(),
  labels: z.array(KernelLabelSchema).min(1).optional(),
  confidence_threshold: z.number().gt(0).lt(1).optional(),
  preprocess: z.enum(["stretch", "letterbox"]).optional(),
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
        : blurVariance < MIN_BLUR_VARIANCE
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
  const frame = modelManifest.preprocess === "letterbox" ? letterboxFrame(source) : null;
  const tensor = imageToTensor(frame ? frame.imageData : imageData);
  const outputs = await session.run({
    [session.inputNames[0]]: tensor,
  });
  const output = outputs[session.outputNames[0]];
  if (!output || !(output.data instanceof Float32Array)) {
    throw new Error("ONNX model returned an unsupported output tensor");
  }

  const decoded = decodeYoloOutput(output.data, output.dims, modelManifest, frame);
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

interface LetterboxFrame {
  imageData: ImageData;
  /** Placement of the photo inside the 640x640 frame, in normalized units. */
  offsetX: number;
  offsetY: number;
  scaleX: number;
  scaleY: number;
}

/** Ultralytics-style letterbox (keep aspect ratio, grey padding), matching training. */
function letterboxFrame(source: HTMLImageElement | HTMLCanvasElement): LetterboxFrame {
  const sourceWidth = source instanceof HTMLImageElement ? source.naturalWidth : source.width;
  const sourceHeight = source instanceof HTMLImageElement ? source.naturalHeight : source.height;
  const ratio = Math.min(INPUT_SIZE / sourceWidth, INPUT_SIZE / sourceHeight);
  const drawWidth = Math.max(1, Math.round(sourceWidth * ratio));
  const drawHeight = Math.max(1, Math.round(sourceHeight * ratio));
  const left = Math.floor((INPUT_SIZE - drawWidth) / 2);
  const top = Math.floor((INPUT_SIZE - drawHeight) / 2);
  const canvas = document.createElement("canvas");
  canvas.width = INPUT_SIZE;
  canvas.height = INPUT_SIZE;
  const context = canvas.getContext("2d", { willReadFrequently: true });
  if (!context) throw new Error("Letterbox canvas could not initialize");
  context.fillStyle = `rgb(${LETTERBOX_FILL}, ${LETTERBOX_FILL}, ${LETTERBOX_FILL})`;
  context.fillRect(0, 0, INPUT_SIZE, INPUT_SIZE);
  context.drawImage(source, left, top, drawWidth, drawHeight);
  return {
    imageData: context.getImageData(0, 0, INPUT_SIZE, INPUT_SIZE),
    offsetX: left / INPUT_SIZE,
    offsetY: top / INPUT_SIZE,
    scaleX: drawWidth / INPUT_SIZE,
    scaleY: drawHeight / INPUT_SIZE,
  };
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

export function decodeYoloOutput(
  data: Float32Array,
  dims: readonly number[],
  manifest: ModelManifest,
  frame: Omit<LetterboxFrame, "imageData"> | null
): DecodedYoloOutput {
  const labels = manifest.labels ?? DEFAULT_MODEL_LABELS;
  const threshold = manifest.confidence_threshold ?? DEFAULT_CONFIDENCE_THRESHOLD;
  const channels = 4 + labels.length;
  if (dims.length !== 3 || dims[0] !== 1 || dims[1] !== channels || dims[2] < 1) {
    throw new Error(
      `Unsupported ONNX output shape: ${dims.join("x")} (expected 1x${channels}xN for ${labels.length} labels)`
    );
  }
  const anchorCount = dims[2];
  if (data.length !== channels * anchorCount) {
    throw new Error("ONNX output tensor length does not match its shape");
  }

  const candidates: VisionResult["detections"] = [];
  for (let anchor = 0; anchor < anchorCount; anchor += 1) {
    let classIndex = 0;
    let confidence = 0;
    for (let classOffset = 0; classOffset < labels.length; classOffset += 1) {
      const score = data[(4 + classOffset) * anchorCount + anchor];
      if (!Number.isFinite(score)) {
        throw new Error("ONNX output contains a non-finite confidence score");
      }
      if (score > confidence) {
        classIndex = classOffset;
        confidence = score;
      }
    }
    if (confidence < threshold) continue;

    let centerX = normalizeCoordinate(data[anchor]);
    let centerY = normalizeCoordinate(data[anchorCount + anchor]);
    let boxWidth = normalizeSize(data[2 * anchorCount + anchor]);
    let boxHeight = normalizeSize(data[3 * anchorCount + anchor]);
    if (frame) {
      // map from the padded 640x640 frame back onto the original photo
      centerX = (centerX - frame.offsetX) / frame.scaleX;
      centerY = (centerY - frame.offsetY) / frame.scaleY;
      boxWidth /= frame.scaleX;
      boxHeight /= frame.scaleY;
    }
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
      label: KernelLabelSchema.parse(labels[classIndex]),
      confidence,
    });
  }

  const detections = nonMaximumSuppression(candidates, 0.45).slice(0, 60);
  const damagedCount = detections.filter((box) => !SOUND_LABELS.has(box.label)).length;
  const damagedKernelPct =
    detections.length > 0
      ? Math.round((damagedCount / detections.length) * 1000) / 10
      : 0;

  return {
    damagedKernelPct,
    detections,
    heatmapGrid: makeActivationGrid(data, anchorCount, labels, frame),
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

/**
 * Coarse 16x16 map of defect-class scores from the stride-8 (80x80) anchors.
 * Only non-sound labels contribute, and cells are laid out over the original
 * photo (undoing the letterbox) so the overlay lines up with the image.
 */
function makeActivationGrid(
  data: Float32Array,
  anchors: number,
  labels: readonly KernelLabel[],
  frame: Omit<LetterboxFrame, "imageData"> | null
): number[][] {
  const gridSize = 16;
  const defectChannels = labels
    .map((label, index) => (SOUND_LABELS.has(label) ? -1 : 4 + index))
    .filter((channel) => channel >= 0);
  const toFrame = (value: number, offset: number, scale: number) => offset + value * scale;
  return Array.from({ length: gridSize }, (_, gridY) =>
    Array.from({ length: gridSize }, (_, gridX) => {
      const u0 = frame ? toFrame(gridX / gridSize, frame.offsetX, frame.scaleX) : gridX / gridSize;
      const u1 = frame ? toFrame((gridX + 1) / gridSize, frame.offsetX, frame.scaleX) : (gridX + 1) / gridSize;
      const v0 = frame ? toFrame(gridY / gridSize, frame.offsetY, frame.scaleY) : gridY / gridSize;
      const v1 = frame ? toFrame((gridY + 1) / gridSize, frame.offsetY, frame.scaleY) : (gridY + 1) / gridSize;
      const startX = Math.floor(u0 * 80);
      const endX = Math.max(startX + 1, Math.floor(u1 * 80));
      const startY = Math.floor(v0 * 80);
      const endY = Math.max(startY + 1, Math.floor(v1 * 80));
      let maximum = 0;
      for (let y = startY; y < endY; y += 1) {
        for (let x = startX; x < endX; x += 1) {
          const anchor = y * 80 + x;
          if (anchor >= anchors) continue;
          for (const channel of defectChannels) {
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

export function hasSingleKernelCaution(
  detections: ReadonlyArray<VisionResult["detections"][number]>
): boolean {
  return detections.length === 1;
}

function emptyHeatmap(): number[][] {
  return Array.from({ length: 16 }, () => Array<number>(16).fill(0));
}
