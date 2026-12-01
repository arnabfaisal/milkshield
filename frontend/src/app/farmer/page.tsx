"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Camera,
  CloudUpload,
  Eye,
  Flame,
  LoaderCircle,
  LockKeyhole,
  RefreshCw,
  ShieldAlert,
  Volume2,
  WifiOff,
} from "lucide-react";
import { MOCK_ADVISORY_REGISTRY } from "@/lib/api/mockAdapter";
import { fetchUnionWeather } from "@/lib/api/weather";
import { playBanglaAlert } from "@/lib/audio/banglaPlayer";
import { computeLocalKinetics } from "@/lib/kinetics/localKinetics";
import {
  cacheUnionWeather,
  enqueueScan,
  getCachedUnionWeather,
  getOrCreateDeviceIdentity,
  getPendingScanCount,
  requestBackgroundScanSync,
  setSelectedUnionId,
  syncPendingScans,
} from "@/lib/offline/db";
import {
  runMockVisionPreset,
  type VisionPresetId,
} from "@/lib/vision/mockVisionAdapter";
import {
  hasSingleKernelCaution,
  runOnnxFeedInference,
  warmupOnnxSession,
  type ModelManifest,
} from "@/lib/vision/onnxVision";
import { Afm1TrajectoryChart } from "@/components/farmer/Afm1TrajectoryChart";
import { FeedCanvas } from "@/components/farmer/FeedCanvas";
import type {
  AdvisoryTier,
  AdvisoryVerdict,
  InterventionType,
  VisionResult,
} from "@/types/api";

interface UnionOption {
  unionId: string;
  label: string;
  tempC: number;
  rhPct: number;
  storageDays: number;
  preset: Exclude<VisionPresetId, "blurry">;
}

const UNION_OPTIONS: UnionOption[] = [
  {
    unionId: "shahjadpur",
    label: "Shahjadpur, Sirajganj",
    tempC: 32,
    rhPct: 86,
    storageDays: 21,
    preset: "sirajganj",
  },
  {
    unionId: "savar",
    label: "Savar, Dhaka",
    tempC: 29,
    rhPct: 76,
    storageDays: 14,
    preset: "savar",
  },
  {
    unionId: "sherpur",
    label: "Sherpur, Bogura",
    tempC: 25,
    rhPct: 62,
    storageDays: 6,
    preset: "bogura",
  },
];

const PRESETS: {
  id: VisionPresetId;
  label: string;
  unionId: string;
  tempC: number;
  rhPct: number;
  storageDays: number;
}[] = [
  {
    id: "sirajganj",
    label: "Sirajganj RED · Demo",
    unionId: "shahjadpur",
    tempC: 32,
    rhPct: 86,
    storageDays: 21,
  },
  {
    id: "savar",
    label: "Savar AMBER · Demo",
    unionId: "savar",
    tempC: 29,
    rhPct: 76,
    storageDays: 14,
  },
  {
    id: "bogura",
    label: "Bogura GREEN · Demo",
    unionId: "sherpur",
    tempC: 25,
    rhPct: 62,
    storageDays: 6,
  },
  {
    id: "blurry",
    label: "Blurry ABSTAIN · Demo",
    unionId: "shahjadpur",
    tempC: 32,
    rhPct: 86,
    storageDays: 21,
  },
];

type WeatherState =
  | "loading"
  | "ready"
  | "stale"
  | "cached"
  | "offline-empty"
  | "error";
type ScanSource = "camera" | "preset" | null;

function getAdvisory(
  vision: VisionResult | null,
  tier: AdvisoryTier,
  weatherAvailable: boolean
): AdvisoryVerdict | null {
  if (!vision) return null;
  if (!vision.quality.passed) {
    return MOCK_ADVISORY_REGISTRY.scripts.MS_ABSTAIN_PHOTO_01;
  }
  if (vision.status === "ABSTAIN") return null;
  if (!weatherAvailable) {
    return MOCK_ADVISORY_REGISTRY.scripts.MS_ABSTAIN_WEATHER_01;
  }
  if (tier === "RED") return MOCK_ADVISORY_REGISTRY.scripts.MS_RED_01;
  if (tier === "AMBER") return MOCK_ADVISORY_REGISTRY.scripts.MS_AMBER_01;
  return MOCK_ADVISORY_REGISTRY.scripts.MS_GREEN_01;
}

/**
 * On the very first visit the page fetches its JS chunks and the hashed ONNX Runtime
 * WASM binary before the service worker controls it, so those files never reach the
 * cache and offline inference fails. Once the model is ready, hand the already-loaded
 * build assets to the worker so the next offline launch can still run the model.
 */
function precacheLoadedAppAssets(): void {
  if (typeof window === "undefined" || !("serviceWorker" in navigator)) return;
  const urls = performance
    .getEntriesByType("resource")
    .map((entry) => entry.name)
    .filter((url) => {
      const parsed = new URL(url);
      return parsed.origin === window.location.origin && parsed.pathname.startsWith("/_next/static/");
    });
  if (urls.length === 0) return;
  void navigator.serviceWorker.ready
    .then((registration) =>
      registration.active?.postMessage({ type: "MILKSHIELD_PRECACHE", urls })
    )
    .catch(() => undefined);
}

function makeUuid(): string {
  if (typeof crypto === "undefined" || !crypto.randomUUID) {
    throw new Error("Secure scan ID generation is unavailable in this browser");
  }
  return crypto.randomUUID();
}

export default function FarmerPwaPage() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const imageObjectUrl = useRef<string | null>(null);
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [deviceClientId, setDeviceClientId] = useState("");
  const [identityReady, setIdentityReady] = useState(false);
  const [unionId, setUnionId] = useState("shahjadpur");
  const [isOnline, setIsOnline] = useState(true);
  const [pendingCount, setPendingCount] = useState(0);
  const [modelManifest, setModelManifest] = useState<ModelManifest | null>(null);
  const [modelError, setModelError] = useState<string | null>(null);
  const [serviceWorkerError, setServiceWorkerError] = useState<string | null>(null);
  const [isInferring, setIsInferring] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);

  const [imageSrc, setImageSrc] = useState<string | null>(null);
  const [scanLabel, setScanLabel] = useState("No feed scanned yet");
  const [scanSource, setScanSource] = useState<ScanSource>(null);
  const [vision, setVision] = useState<VisionResult | null>(null);
  const [visionError, setVisionError] = useState<string | null>(null);
  const [showBoxes, setShowBoxes] = useState(true);
  const [showGradCam, setShowGradCam] = useState(true);

  const [weatherState, setWeatherState] = useState<WeatherState>("loading");
  const [weatherMessage, setWeatherMessage] = useState<string | null>(null);
  const [tempC, setTempC] = useState(32);
  const [rhPct, setRhPct] = useState(86);
  const [storageDays, setStorageDays] = useState(21);
  const [intervention, setIntervention] = useState<InterventionType>("none");

  const [isPlayingAudio, setIsPlayingAudio] = useState(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);

  const showToast = useCallback((message: string) => {
    setToastMessage(message);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToastMessage(null), 4000);
  }, []);

  const refreshPendingCount = useCallback(async () => {
    const count = await getPendingScanCount();
    setPendingCount(count);
    return count;
  }, []);

  const syncQueue = useCallback(async () => {
    setIsSyncing(true);
    setSyncError(null);
    try {
      const result = await syncPendingScans();
      await refreshPendingCount();
      if (result.syncedCount > 0) {
        showToast(`Synced ${result.syncedCount} scan(s) to the processor`);
      }
      if (result.failedCount > 0) {
        setSyncError(
          result.errors[0] ?? `${result.failedCount} scan(s) remain queued for retry`
        );
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Could not read the offline scan queue";
      setSyncError(message);
    } finally {
      setIsSyncing(false);
    }
  }, [refreshPendingCount, showToast]);

  useEffect(() => {
    let active = true;
    setIsOnline(navigator.onLine);

    getOrCreateDeviceIdentity("shahjadpur")
      .then(({ deviceClientId: id, unionId: selectedUnion }) => {
        if (!active) return;
        setDeviceClientId(id);
        setUnionId(selectedUnion);
        setIdentityReady(true);
      })
      .catch((error: unknown) => {
        if (active) {
          setSyncError(
            error instanceof Error ? error.message : "Anonymous device setup failed"
          );
        }
      });

    refreshPendingCount().catch((error: unknown) => {
      if (active) {
        setSyncError(
          error instanceof Error ? error.message : "Could not read offline queue"
        );
      }
    });

    warmupOnnxSession()
      .then((result) => {
        if (!active) return;
        if (result.ready && result.manifest) {
          setModelManifest(result.manifest);
          setModelError(null);
          precacheLoadedAppAssets();
        } else {
          setModelError(result.error ?? "ONNX model could not be loaded");
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setModelError(
            error instanceof Error ? error.message : "ONNX model could not be loaded"
          );
        }
      });

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch((error: unknown) => {
        if (active) {
          setServiceWorkerError(
            error instanceof Error
              ? `Background sync is unavailable: ${error.message}`
              : "Background sync could not be registered"
          );
        }
      });
    }

    const handleOnline = () => {
      setIsOnline(true);
      void syncQueue();
    };
    const handleOffline = () => setIsOnline(false);
    const handleServiceWorkerMessage = (event: MessageEvent<unknown>) => {
      if (
        typeof event.data === "object" &&
        event.data !== null &&
        "type" in event.data &&
        event.data.type === "milkshield-sync-queued"
      ) {
        void syncQueue();
      }
    };

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    navigator.serviceWorker?.addEventListener("message", handleServiceWorkerMessage);
    if (navigator.onLine) {
      void syncQueue();
    }
    return () => {
      active = false;
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
      navigator.serviceWorker?.removeEventListener("message", handleServiceWorkerMessage);
      if (toastTimer.current) clearTimeout(toastTimer.current);
      if (imageObjectUrl.current) URL.revokeObjectURL(imageObjectUrl.current);
    };
  }, [refreshPendingCount, syncQueue]);

  useEffect(() => {
    let active = true;
    setWeatherState("loading");
    setWeatherMessage(null);

    const loadWeather = async () => {
      if (isOnline) {
        try {
          const weather = await fetchUnionWeather(unionId);
          await cacheUnionWeather(unionId, weather);
          if (!active) return;
          setTempC(Math.round(weather.mean_temp_c ?? 32));
          setRhPct(Math.round(weather.mean_rh_pct ?? 86));
          setWeatherState(weather.status === "stale_cache" ? "stale" : "ready");
          return;
        } catch (error) {
          if (!active) return;
          setWeatherMessage(
            error instanceof Error ? error.message : "Live weather could not be refreshed"
          );
        }
      }

      try {
        const cached = await getCachedUnionWeather(unionId);
        if (!active) return;
        if (cached) {
          setTempC(Math.round(cached.weather.mean_temp_c ?? 32));
          setRhPct(Math.round(cached.weather.mean_rh_pct ?? 86));
          setWeatherState("cached");
          return;
        }
      } catch (error) {
        if (active) {
          setWeatherMessage(
            error instanceof Error ? error.message : "Cached weather could not be read"
          );
        }
      }
      if (active) {
        setWeatherState(isOnline ? "error" : "offline-empty");
      }
    };

    void loadWeather();
    return () => {
      active = false;
    };
  }, [unionId, isOnline]);

  const weatherAvailable =
    scanSource === "preset" || weatherState === "ready" || weatherState === "cached";
  const kinetics = useMemo(
    () =>
      computeLocalKinetics({
        damagedKernelPct:
          vision?.status === "OK" && vision.quality.passed
            ? vision.damagedKernelPct
            : 0,
        storageDays,
        tempC,
        rhPct,
        intervention,
        weatherAvailable:
          Boolean(vision?.status === "OK" && vision.quality.passed) &&
          weatherAvailable,
      }),
    [vision, storageDays, tempC, rhPct, intervention, weatherAvailable]
  );
  const singleKernelCaution =
    scanSource === "camera" &&
    vision?.status === "OK" &&
    vision.quality.passed &&
    weatherAvailable &&
    kinetics.tier === "GREEN" &&
    hasSingleKernelCaution(vision.detections);
  const activeTier: AdvisoryTier =
    vision?.status !== "OK" || !vision.quality.passed || !weatherAvailable
      ? "ABSTAIN"
      : singleKernelCaution
        ? "AMBER"
        : kinetics.tier;
  const advisory = useMemo(
    () => getAdvisory(vision, activeTier, weatherAvailable),
    [vision, activeTier, weatherAvailable]
  );
  const modelReady = modelManifest !== null && modelError === null;
  const canSyncScan =
    identityReady &&
    scanSource === "camera" &&
    modelManifest?.calibrated === true &&
    vision?.status === "OK" &&
    vision.quality.passed;

  const handleSelectPreset = (preset: (typeof PRESETS)[number]) => {
    if (imageObjectUrl.current) {
      URL.revokeObjectURL(imageObjectUrl.current);
      imageObjectUrl.current = null;
    }
    setImageSrc(null);
    setScanLabel(preset.label);
    setScanSource("preset");
    setVision(runMockVisionPreset(preset.id));
    setVisionError(null);
    setUnionId(preset.unionId);
    setSelectedUnionId(preset.unionId).catch((error: unknown) => {
      setSyncError(error instanceof Error ? error.message : "Could not save selected union");
    });
    setTempC(preset.tempC);
    setRhPct(preset.rhPct);
    setStorageDays(preset.storageDays);
    setIntervention("none");
  };

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setVisionError("Choose an image from the camera or gallery.");
      return;
    }
    if (file.size > 15 * 1024 * 1024) {
      setVisionError("Image is too large. Retake or choose a photo under 15 MB.");
      return;
    }
    if (!modelReady) {
      setVisionError("Local ONNX model is still loading or unavailable.");
      return;
    }

    if (imageObjectUrl.current) URL.revokeObjectURL(imageObjectUrl.current);
    const objectUrl = URL.createObjectURL(file);
    imageObjectUrl.current = objectUrl;
    setImageSrc(objectUrl);
    setScanLabel(file.name);
    setScanSource("camera");
    setVision(null);
    setVisionError(null);
    setIntervention("none");
    setIsInferring(true);

    const image = new Image();
    image.onload = () => {
      void runOnnxFeedInference(image)
        .then((result) => {
          setVision(result);
          if (!result.quality.passed) {
            showToast("Photo did not pass the quality gate. Retake in bright daylight.");
          } else if (
            result.status === "ABSTAIN" &&
            modelManifest?.calibrated === true
          ) {
            showToast("Model confidence is insufficient. Use a collection-centre strip test.");
          }
        })
        .catch((error: unknown) => {
          setVisionError(
            error instanceof Error ? error.message : "Local vision inference failed"
          );
        })
        .finally(() => setIsInferring(false));
    };
    image.onerror = () => {
      setVisionError("Could not decode this photo. Retake in bright daylight.");
      setIsInferring(false);
    };
    image.src = objectUrl;
  };

  const handlePlayBangla = async () => {
    if (!advisory || isPlayingAudio) return;
    setIsPlayingAudio(true);
    try {
      await playBanglaAlert(advisory.audio_asset_path, activeTier, () => {
        setIsPlayingAudio(false);
      });
    } catch (error) {
      setIsPlayingAudio(false);
      setVisionError(
        error instanceof Error ? error.message : "Audio playback could not start"
      );
    }
  };

  const handleQueueScan = async () => {
    if (!canSyncScan || !vision || !deviceClientId) return;
    setIsSyncing(true);
    setSyncError(null);
    try {
      await enqueueScan({
        client_scan_uuid: makeUuid(),
        device_client_id: deviceClientId,
        union_id: unionId,
        feed_type: "maize",
        vision_summary: {
          status: vision.status,
          quality_passed: vision.quality.passed,
          rejection_reason: vision.quality.rejectionReason,
          damaged_kernel_pct: vision.damagedKernelPct,
          model_version: vision.modelVersion,
        },
        days_stored: storageDays,
        intervention,
        share_photo_opt_in: false,
      });

      const count = await refreshPendingCount();
      let backgroundSyncRegistered = false;
      let backgroundSyncError: string | null = null;
      try {
        backgroundSyncRegistered = await requestBackgroundScanSync();
      } catch (error) {
        backgroundSyncError =
          error instanceof Error ? error.message : "Background sync registration failed";
      }
      if (isOnline) {
        await syncQueue();
      } else {
        if (!backgroundSyncRegistered || backgroundSyncError) {
          setSyncError(
            `Saved offline; background sync unavailable${backgroundSyncError ? `: ${backgroundSyncError}` : ""}. Keep this page open to sync on reconnect.`
          );
        }
        showToast(`Saved securely offline · ${count} queued for automatic sync`);
      }
    } catch (error) {
      setSyncError(error instanceof Error ? error.message : "Could not save this scan");
    } finally {
      setIsSyncing(false);
    }
  };

  const tierCardStyle =
    activeTier === "RED"
      ? "border-red-300 bg-red-50 text-red-900"
      : activeTier === "AMBER"
        ? "border-amber-300 bg-amber-50 text-amber-900"
        : activeTier === "ABSTAIN"
          ? "border-violet-300 bg-violet-50 text-violet-900"
          : "border-emerald-300 bg-emerald-50 text-emerald-900";
  const tierBadgeStyle =
    activeTier === "RED"
      ? "bg-red-600 text-white"
      : activeTier === "AMBER"
        ? "bg-amber-600 text-white"
        : activeTier === "ABSTAIN"
          ? "bg-violet-700 text-white"
          : "bg-emerald-700 text-white";

  return (
    <div className="space-y-4 overflow-x-hidden pb-8">
      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-4 left-4 right-4 z-50 mx-auto max-w-md rounded-xl bg-emerald-900 px-4 py-3 text-center text-sm font-bold text-white"
        >
          {toastMessage}
        </div>
      )}
      {serviceWorkerError && (
        <div
          role="alert"
          className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs font-semibold text-amber-950"
        >
          {serviceWorkerError}. Keep this page open for reconnect-based scan sync.
        </div>
      )}

      <section
        aria-label="Demo presets"
        className="flex items-center gap-2 overflow-x-auto rounded-2xl border border-slate-200 bg-white p-3"
      >
        <span className="shrink-0 text-[11px] font-bold uppercase tracking-wider text-slate-500">
          Demo presets
        </span>
        {PRESETS.map((preset) => (
          <button
            key={preset.id}
            type="button"
            onClick={() => handleSelectPreset(preset)}
            className="min-h-[52px] shrink-0 rounded-xl border border-slate-200 bg-slate-50 px-3 text-xs font-bold text-slate-800 hover:bg-slate-100"
          >
            {preset.label}
          </button>
        ))}
      </section>

      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-12">
        <section className="space-y-4 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5 lg:col-span-5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  isOnline ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              <span className="text-sm font-extrabold text-slate-900">
                MilkShield Farmer
              </span>
              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold text-slate-600">
                PWA
              </span>
            </div>
            <span
              role="status"
              className={`flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-bold ${
                !modelReady
                  ? "animate-pulse border-slate-200 bg-slate-100 text-slate-600"
                  : isOnline
                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                    : "border-amber-300 bg-amber-50 text-amber-900"
              }`}
            >
              {!isOnline && <WifiOff className="h-3 w-3" />}
              {!modelReady ? "Loading YOLOv11n INT8..." : isOnline ? "READY" : "OFFLINE · EDGE ONLY"}
            </span>
          </div>

          {!isOnline && (
            <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-900">
              <WifiOff className="h-4 w-4 shrink-0" />
              Offline mode · local capture and cached data only
            </div>
          )}

          {pendingCount > 0 && (
            <div className="flex items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-950">
              <span className="font-bold">{pendingCount} scan(s) waiting to sync</span>
              {isOnline && (
                <button
                  type="button"
                  onClick={() => void syncQueue()}
                  disabled={isSyncing}
                  className="flex min-h-[52px] items-center gap-2 rounded-lg px-2 font-bold underline disabled:opacity-50"
                >
                  <RefreshCw className="h-4 w-4" /> Sync now
                </button>
              )}
            </div>
          )}

          <div className="flex items-center gap-3 text-xs">
            <label htmlFor="union-select" className="shrink-0 font-bold text-slate-600">
              Union
            </label>
            <select
              id="union-select"
              value={unionId}
              onChange={(event) => {
                const nextUnion = event.target.value;
                setUnionId(nextUnion);
                setSelectedUnionId(nextUnion).catch((error: unknown) => {
                  setSyncError(
                    error instanceof Error ? error.message : "Could not save selected union"
                  );
                });
              }}
              className="min-h-[52px] min-w-0 flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm font-semibold text-slate-800"
            >
              {UNION_OPTIONS.map((union) => (
                <option key={union.unionId} value={union.unionId}>
                  {union.label}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-800">
                  Step 1 · Snap
                </p>
                <p className="max-w-[200px] truncate text-xs font-semibold text-slate-700">
                  {scanLabel}
                </p>
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                capture="environment"
                onChange={handleFileChange}
                className="hidden"
                aria-label="Capture or choose feed photo"
              />
              <button
                type="button"
                disabled={!modelReady || isInferring}
                onClick={() => fileInputRef.current?.click()}
                className="flex min-h-[52px] shrink-0 items-center gap-2 rounded-xl bg-emerald-800 px-4 text-sm font-bold text-white hover:bg-emerald-900 disabled:opacity-50"
              >
                {isInferring ? (
                  <LoaderCircle className="h-4 w-4 animate-spin" />
                ) : (
                  <Camera className="h-4 w-4" />
                )}
                {isInferring ? "Inspecting…" : "Snap feed"}
              </button>
            </div>

            {modelError && (
              <div
                role="alert"
                className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-semibold text-red-900"
              >
                Local model unavailable: {modelError}. Retake later or use a collection-centre
                strip test.
              </div>
            )}
            {visionError && (
              <div
                role="alert"
                className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-semibold text-red-900"
              >
                {visionError}
              </div>
            )}

            {!vision && !isInferring ? (
              <div className="flex aspect-[4/3] flex-col items-center justify-center space-y-2 rounded-2xl border-2 border-dashed border-slate-200 bg-slate-50 p-6 text-center">
                <Camera className="h-8 w-8 text-slate-400" />
                <p className="text-sm font-bold text-slate-800">
                  Tap Snap feed or choose a demo preset to inspect maize.
                </p>
                <p className="text-xs leading-relaxed text-slate-600">
                  Photos stay on this device. A photo is never a toxin measurement.
                </p>
              </div>
            ) : (
              <FeedCanvas
                imageSrc={imageSrc}
                presetLabel={scanLabel}
                vision={vision}
                showBoxes={showBoxes}
                showGradCam={showGradCam}
                isLoading={isInferring}
              />
            )}

            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setShowBoxes((visible) => !visible)}
                aria-pressed={showBoxes}
                className={`flex min-h-[52px] items-center justify-center gap-2 rounded-xl border px-2 text-xs font-bold ${
                  showBoxes
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-700"
                }`}
              >
                <Eye className="h-4 w-4" /> YOLOv11n boxes
              </button>
              <button
                type="button"
                onClick={() => setShowGradCam((visible) => !visible)}
                aria-pressed={showGradCam}
                className={`flex min-h-[52px] items-center justify-center gap-2 rounded-xl border px-2 text-xs font-bold ${
                  showGradCam
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-700"
                }`}
              >
                <Flame className="h-4 w-4" /> Grad-CAM map
              </button>
            </div>
            <p className="text-[11px] leading-relaxed text-slate-500">
              Activation preview only; this ONNX model does not export gradient-based Grad-CAM.
            </p>
          </div>

          {scanSource === "camera" &&
            vision?.quality.passed &&
            modelManifest?.calibrated === false && (
              <div
                role="alert"
                className="rounded-2xl border-2 border-violet-300 bg-violet-50 p-4 text-sm text-violet-950"
              >
                <p className="font-extrabold">Safety abstention · model calibration pending</p>
                <p className="mt-1 leading-relaxed">
                  The bundled ONNX artifact is an untrained pipeline fixture. No risk tier is
                  shown and this scan cannot be synced. Use a strip test until calibrated
                  weights are installed.
                </p>
              </div>
            )}

          {vision?.status === "ABSTAIN" &&
            vision.quality.passed &&
            modelManifest?.calibrated !== false && (
              <div
                role="alert"
                className="rounded-2xl border-2 border-violet-300 bg-violet-50 p-4 text-sm text-violet-950"
              >
                <p className="font-extrabold">Safety abstention · model confidence too low</p>
                <p className="mt-1 leading-relaxed">
                  Retake in bright daylight or get a strip test at the nearest collection centre.
                </p>
              </div>
            )}

          {advisory && (
            <div className={`space-y-3 rounded-2xl border-2 p-4 ${tierCardStyle}`}>
              <div className="flex items-center justify-between gap-2">
                <span className={`rounded-lg px-2.5 py-1 text-xs font-extrabold ${tierBadgeStyle}`}>
                  {advisory.badge_label}
                </span>
                <span className="flex items-center gap-1 font-mono text-xs font-bold tabular-nums">
                  <ShieldAlert className="h-4 w-4" />
                  {activeTier === "ABSTAIN"
                    ? "Retake / Strip Test"
                    : kinetics.daysUntilHighRisk >= 30
                      ? "High risk not projected ≤30d"
                      : `High risk in ${kinetics.daysUntilHighRisk}d`}
                </span>
              </div>
              <p className="font-bengali text-base font-bold leading-relaxed">
                {advisory.bangla_text}
              </p>
              <p className="text-sm leading-relaxed">{advisory.english_text}</p>
              {singleKernelCaution && (
                <p className="text-xs font-semibold leading-relaxed">
                  Single-kernel sample detected — verify at collection centre before feeding.
                </p>
              )}
              <button
                type="button"
                onClick={() => void handlePlayBangla()}
                disabled={isPlayingAudio}
                className="flex min-h-[52px] w-full items-center justify-center gap-2.5 rounded-xl bg-slate-900 px-4 text-sm font-bold text-white hover:bg-slate-800 disabled:opacity-70"
              >
                <Volume2 className="h-4 w-4" />
                {isPlayingAudio ? "Playing Bangla voice…" : "Play Bangla voice · বাংলায় শুনুন"}
                <span className="flex h-4 items-end gap-0.5" aria-hidden="true">
                  {[0.5, 1, 0.7, 0.9, 0.4].map((height, index) => (
                    <span
                      key={index}
                      style={{ height: `${Math.round(height * 14)}px` }}
                      className={`w-1 rounded-full bg-emerald-400 ${
                        isPlayingAudio ? "animate-pulse" : "opacity-60"
                      }`}
                    />
                  ))}
                </span>
              </button>
              <div className="flex items-center justify-between gap-2 border-t border-black/10 pt-2 text-[11px]">
                <span className="flex items-center gap-1 font-semibold">
                  <LockKeyhole className="h-3.5 w-3.5" /> Fixed script · zero LLM
                </span>
                <span className="font-mono">{advisory.script_id}</span>
              </div>
              <p className="text-xs leading-relaxed">
                MilkShield ranks risk and directs strip/lab testing. It never claims to measure
                toxin concentration from a photo.
              </p>
            </div>
          )}

          {scanSource === "preset" && (
            <p className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-600">
              Demo fixture only · synthetic result · not eligible for processor sync.
            </p>
          )}

          {syncError && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-900"
            >
              {syncError}
            </div>
          )}
          {canSyncScan && (
            <button
              type="button"
              onClick={() => void handleQueueScan()}
              disabled={isSyncing}
              className={`flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl px-4 text-sm font-extrabold text-white disabled:opacity-50 ${
                isOnline
                  ? "bg-emerald-800 hover:bg-emerald-900"
                  : "bg-amber-700 hover:bg-amber-800"
              }`}
            >
              <CloudUpload className="h-4 w-4" />
              {isSyncing
                ? "Saving scan…"
                : isOnline
                  ? "Queue scan for processor"
                  : "Save offline · sync automatically"}
            </button>
          )}
        </section>

        <section className="space-y-4 lg:col-span-7">
          <div className="space-y-4 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-800">
                Step 2 · Sense
              </p>
              <h2 className="mt-0.5 text-base font-extrabold text-slate-900">
                Union weather & storage What-If
              </h2>
              <p aria-live="polite" className="mt-1 text-xs text-slate-600">
                {weatherState === "loading"
                  ? "Loading union weather history…"
                  : weatherState === "ready"
                    ? "Live 14-day history + 7-day forecast"
                    : weatherState === "stale"
                      ? "Using server-cached 14-day history + 7-day forecast"
                    : weatherState === "cached"
                      ? `Offline · cached union weather${weatherMessage ? ` · ${weatherMessage}` : ""}`
                      : weatherState === "offline-empty"
                        ? "Offline · no cached weather; risk is withheld"
                        : `Weather unavailable · ${weatherMessage ?? "risk is withheld"}`}
              </p>
            </div>

            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3">
                <p className="text-[11px] font-semibold text-slate-500">Temp scenario</p>
                <p className="font-mono text-lg font-extrabold tabular-nums">{tempC}°C</p>
                <p className="text-[10px] text-slate-500">Union mean</p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3">
                <p className="text-[11px] font-semibold text-slate-500">RH scenario</p>
                <p className="font-mono text-lg font-extrabold tabular-nums">{rhPct}%</p>
                <p className="text-[10px] text-slate-500">Union mean</p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3">
                <p className="text-[11px] font-semibold text-slate-500">Projected AFM1</p>
                <p className="font-mono text-lg font-extrabold tabular-nums">
                  {vision?.status === "OK" && weatherAvailable
                    ? kinetics.projectedMilkAfm1NgL
                    : "—"}
                </p>
                <p className="text-[10px] text-slate-500">Risk estimate · ng/L</p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3">
                <p className="text-[11px] font-semibold text-slate-500">Threshold countdown</p>
                <p className="font-mono text-lg font-extrabold tabular-nums">
                  {vision?.status === "OK" && weatherAvailable
                    ? kinetics.daysUntilHighRisk >= 30
                      ? ">30 days"
                      : `${kinetics.daysUntilHighRisk} days`
                    : "—"}
                </p>
                <p className="text-[10px] text-slate-500">High-risk estimate</p>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3 pt-1 sm:grid-cols-3">
              <label className="block min-h-[64px] space-y-2">
                <span className="flex justify-between text-xs font-bold text-slate-700">
                  <span>Storage days</span>
                  <span className="font-mono">{storageDays}d</span>
                </span>
                <input
                  type="range"
                  min={1}
                  max={45}
                  value={storageDays}
                  onChange={(event) => setStorageDays(Number(event.target.value))}
                  className="h-8 w-full accent-emerald-700"
                  aria-label="Storage duration in days"
                />
              </label>
              <label className="block min-h-[64px] space-y-2">
                <span className="flex justify-between text-xs font-bold text-slate-700">
                  <span>Relative humidity</span>
                  <span className="font-mono">{rhPct}%</span>
                </span>
                <input
                  type="range"
                  min={40}
                  max={98}
                  value={rhPct}
                  onChange={(event) => setRhPct(Number(event.target.value))}
                  className="h-8 w-full accent-emerald-700"
                  aria-label="Relative humidity scenario"
                />
              </label>
              <label className="block min-h-[64px] space-y-2">
                <span className="flex justify-between text-xs font-bold text-slate-700">
                  <span>Temperature</span>
                  <span className="font-mono">{tempC}°C</span>
                </span>
                <input
                  type="range"
                  min={18}
                  max={40}
                  value={tempC}
                  onChange={(event) => setTempC(Number(event.target.value))}
                  className="h-8 w-full accent-emerald-700"
                  aria-label="Temperature scenario"
                />
              </label>
            </div>
          </div>

          <Afm1TrajectoryChart
            trajectory={weatherAvailable ? kinetics.trajectory : []}
            intervention={intervention}
            reductionPct={kinetics.reductionPct}
            onSelectIntervention={setIntervention}
            disabled={
              !vision ||
              vision.status !== "OK" ||
              !vision.quality.passed ||
              !weatherAvailable
            }
          />
          {weatherState === "error" && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-900"
            >
              Weather could not be loaded and no valid cache is available. The app will not
              calculate a risk tier.
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
