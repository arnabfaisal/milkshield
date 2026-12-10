"use client";

import Reveal from "@/components/effects/Reveal";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import NextImage from "next/image";
import {
  AlertTriangle,
  CalendarDays,
  Camera,
  Check,
  CheckCircle2,
  ChevronDown,
  Clock,
  CloudUpload,
  Droplets,
  Eye,
  FileImage,
  Flame,
  Hand,
  HelpCircle,
  LoaderCircle,
  MapPin,
  Milk,
  RefreshCw,
  Sun,
  Thermometer,
  Volume2,
  WifiOff,
  XCircle,
} from "lucide-react";
import { MOCK_ADVISORY_REGISTRY } from "@/lib/api/mockAdapter";
import { fetchUnionWeather } from "@/lib/api/weather";
import { playBanglaAlert } from "@/lib/audio/banglaPlayer";
import {
  DAMAGE_ANSWERS,
  FEED_TYPE_OPTIONS,
  STORAGE_ANSWERS,
  damagePctForAnswer,
  getFeedTypeOption,
  resolveStorageOnlyTier,
  storageOnlyScriptId,
  type DamageAnswerId,
  type StorageAnswerId,
} from "@/lib/kinetics/feedTypes";
import { computeLocalKinetics } from "@/lib/kinetics/localKinetics";
import {
  DAIRY_BELT_UNIONS,
  DISTRICT_AREAS,
  DIVISIONS_BN,
  type DivisionId,
} from "@/lib/areas";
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
  FeedType,
  InterventionType,
  VisionResult,
} from "@/types/api";

/** Real photos for each feed type (credits in the footer / about page). */
const FEED_PHOTOS: Record<FeedType, string> = {
  maize: "/images/maize-pile.jpg",
  oilcake: "/images/feed-oilcake.jpg",
  mixed: "/images/feed-pellets.jpg",
};

/** Real kernel photos (CC0 dataset) showing roughly how much of a sample looks bad. */
const DAMAGE_PHOTOS: Record<DamageAnswerId, string> = {
  none: "/images/damage-none.jpg",
  little: "/images/damage-little.jpg",
  quarter: "/images/damage-quarter.jpg",
  half: "/images/damage-half.jpg",
};

const TIER_TITLE_BN: Record<AdvisoryTier, string> = {
  RED: "খাওয়াবেন না",
  AMBER: "সাবধান",
  GREEN: "ঝুঁকি কম",
  ABSTAIN: "নিশ্চিত নয় — পরীক্ষা করান",
};

const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
/** Western digits → Bangla digits for farmer-facing numbers. */
function toBn(value: number | string): string {
  return String(value).replace(/[0-9]/g, (digit) => BN_DIGITS[Number(digit)]);
}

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

/** Pie icon showing roughly how much of the feed looks bad (0 = none shaded). */
function DamagePie({ fraction }: { fraction: number }) {
  const radius = 11;
  const angle = fraction * 2 * Math.PI;
  const endX = 12 + radius * Math.sin(angle);
  const endY = 12 - radius * Math.cos(angle);
  const largeArc = fraction > 0.5 ? 1 : 0;
  return (
    <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden="true">
      <circle cx="12" cy="12" r={radius} fill="#FAE0D2" stroke="currentColor" strokeWidth="1.5" />
      {fraction > 0 && (
        <path
          d={`M12 12 L12 ${12 - radius} A${radius} ${radius} 0 ${largeArc} 1 ${endX.toFixed(2)} ${endY.toFixed(2)} Z`}
          fill="#8D371E"
        />
      )}
    </svg>
  );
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
  const [feedType, setFeedType] = useState<FeedType>("maize");
  const [storageAnswer, setStorageAnswer] = useState<StorageAnswerId | null>(null);
  const [damageAnswer, setDamageAnswer] = useState<DamageAnswerId | null>(null);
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
        showToast(`${toBn(result.syncedCount)}টি পরীক্ষা কোম্পানির কাছে পাঠানো হয়েছে`);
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

  const feedOption = getFeedTypeOption(feedType);
  const photoFeed = feedOption.photoCheck;
  const weatherAvailable =
    scanSource === "preset" || weatherState === "ready" || weatherState === "cached";
  const kinetics = useMemo(
    () =>
      photoFeed
        ? computeLocalKinetics({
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
          })
        : // No photo model for this feed: use the farmer's visual damage estimate
          // (never below the caution proxy) scaled by substrate susceptibility.
          computeLocalKinetics({
            damagedKernelPct: damagePctForAnswer(damageAnswer),
            storageDays,
            tempC,
            rhPct,
            intervention,
            weatherAvailable,
            feedSusceptibility: feedOption.susceptibility,
          }),
    [
      vision,
      storageDays,
      tempC,
      rhPct,
      intervention,
      weatherAvailable,
      photoFeed,
      feedOption,
      damageAnswer,
    ]
  );
  // Non-photo feeds show a result only after both questions are answered.
  const feedAnswersComplete = storageAnswer !== null && damageAnswer !== null;
  const singleKernelCaution =
    photoFeed &&
    scanSource === "camera" &&
    vision?.status === "OK" &&
    vision.quality.passed &&
    weatherAvailable &&
    kinetics.tier === "GREEN" &&
    hasSingleKernelCaution(vision.detections);
  const activeTier: AdvisoryTier = !photoFeed
    ? resolveStorageOnlyTier({ weatherAvailable, kineticsTier: kinetics.tier })
    : vision?.status !== "OK" || !vision.quality.passed || !weatherAvailable
      ? "ABSTAIN"
      : singleKernelCaution
        ? "AMBER"
        : kinetics.tier;
  const advisory = useMemo(
    () =>
      photoFeed
        ? getAdvisory(vision, activeTier, weatherAvailable)
        : weatherState === "loading" || !feedAnswersComplete
          ? null
          : MOCK_ADVISORY_REGISTRY.scripts[storageOnlyScriptId(activeTier)],
    [vision, activeTier, weatherAvailable, photoFeed, weatherState, feedAnswersComplete]
  );
  // Whether a risk projection can be shown: a passed maize photo scan, or (for feeds
  // without a photo model) just the union weather.
  const riskReady = photoFeed
    ? Boolean(vision?.status === "OK" && vision.quality.passed) && weatherAvailable
    : weatherAvailable && feedAnswersComplete;
  const modelReady = modelManifest !== null && modelError === null;
  const canSyncScan =
    identityReady &&
    photoFeed &&
    scanSource === "camera" &&
    modelManifest?.calibrated === true &&
    vision?.status === "OK" &&
    vision.quality.passed;

  const handleSelectFeedType = (next: FeedType) => {
    if (next === feedType) return;
    if (imageObjectUrl.current) {
      URL.revokeObjectURL(imageObjectUrl.current);
      imageObjectUrl.current = null;
    }
    setFeedType(next);
    setStorageAnswer(null);
    setDamageAnswer(null);
    setImageSrc(null);
    setVision(null);
    setVisionError(null);
    setScanSource(null);
    setIntervention("none");
    setScanLabel(
      getFeedTypeOption(next).photoCheck ? "No feed scanned yet" : "Storage & weather check"
    );
  };

  const handleSelectPreset = (preset: (typeof PRESETS)[number]) => {
    setFeedType("maize");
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
      setVisionError("ক্যামেরা বা গ্যালারি থেকে একটি ছবি বাছুন।");
      return;
    }
    if (file.size > 15 * 1024 * 1024) {
      setVisionError("ছবিটি অনেক বড়। আবার ছবি তুলুন।");
      return;
    }
    if (!modelReady) {
      setVisionError("অ্যাপ এখনো চালু হচ্ছে, একটু পরে চেষ্টা করুন।");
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
            showToast("ছবি পরিষ্কার নয়। দিনের আলোয় আবার তুলুন।");
          } else if (
            result.status === "ABSTAIN" &&
            modelManifest?.calibrated === true
          ) {
            showToast("নিশ্চিত হওয়া গেল না। সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।");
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
      setVisionError("ছবিটি খোলা যায়নি। দিনের আলোয় আবার তুলুন।");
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
        showToast(`ফোনে রাখা হয়েছে · নেট এলে ${toBn(count)}টি পাঠানো হবে`);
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
    <div className="ms-theme-kantha mx-auto max-w-3xl space-y-5 overflow-x-hidden pb-8 font-bengali">
      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-4 left-4 right-4 z-50 mx-auto max-w-md rounded-lg bg-emerald-900 px-4 py-3 text-center text-base font-semibold text-white shadow-xl"
        >
          {toastMessage}
        </div>
      )}

      {/* Banner */}
      <section className="relative -mx-4 -mt-6 overflow-hidden sm:mx-0 sm:mt-0 sm:rounded-xl">
        <div className="ms-kenburns relative h-64 w-full overflow-hidden sm:h-80">
          <NextImage
            src="/images/feed-woman.jpg"
            alt="গরুর জন্য খাবার তৈরি করছেন একজন খামারি"
            fill
            priority
            sizes="(min-width: 768px) 768px, 100vw"
            className="object-cover object-[center_35%]"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-[#14130f]/90 via-[#14130f]/40 to-transparent" />
        </div>
        <div className="absolute inset-x-0 bottom-0 p-5 pb-10 sm:p-7 sm:pb-12">
          <span
            role="status"
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-semibold ${
              !modelReady
                ? "animate-pulse bg-white/20 text-white"
                : isOnline
                  ? "bg-emerald-600 text-white"
                  : "bg-amber-500 text-ink"
            }`}
          >
            {!isOnline && <WifiOff className="h-4 w-4" />}
            {!modelReady ? "অ্যাপ চালু হচ্ছে…" : isOnline ? "প্রস্তুত" : "ইন্টারনেট নেই · তবুও চলবে"}
          </span>
          <h1 className="ms-rise mt-3 font-bengali text-3xl font-bold leading-tight text-white sm:text-4xl">
            আপনার গরুকে কী খাওয়াবেন?
          </h1>
          <p className="ms-rise-2 mt-1 text-lg text-white/90">খাবারটা নিরাপদ কিনা — ছবি দেখে বুঝে নিন।</p>
        </div>
        <p className="absolute right-2 top-2 rounded bg-black/40 px-2 py-0.5 font-sans text-[10px] text-white/80">
          Photo: Frameofashik / Wikimedia Commons, CC BY-SA 4.0
        </p>
        <div className="ms-blockprint absolute inset-x-0 bottom-0" aria-hidden="true" />
      </section>

      {serviceWorkerError && (
        <p role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950">
          অফলাইনে পাঠানো চালু হয়নি। পাতা খোলা রাখুন, ইন্টারনেট এলে পাঠানো হবে।
        </p>
      )}
      {pendingCount > 0 && (
        <div className="flex items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-base text-amber-950">
          <span className="font-semibold">{toBn(pendingCount)}টি পরীক্ষা পাঠানোর অপেক্ষায়</span>
          {isOnline && (
            <button
              type="button"
              onClick={() => void syncQueue()}
              disabled={isSyncing}
              className="flex min-h-[52px] items-center gap-2 rounded-md px-3 font-semibold underline disabled:opacity-50"
            >
              <RefreshCw className="h-4 w-4" /> এখন পাঠান
            </button>
          )}
        </div>
      )}

      <div className="space-y-5">
        <div className="space-y-5">
          {/* Step 1 — feed */}
          <section className="ms-kantha rounded-xl border border-slate-200 border-t-4 border-t-amber-400 bg-white p-4 sm:p-5">
            <StepHeading number="১" title="কী খাবার দেবেন?" hint="ছবিতে চাপ দিন" />
            <div className="mt-4 grid grid-cols-3 gap-3" role="radiogroup" aria-label="খাবারের ধরন">
              {FEED_TYPE_OPTIONS.map((option) => {
                const selected = option.id === feedType;
                return (
                  <button
                    key={option.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => handleSelectFeedType(option.id)}
                    className={`ms-lift group overflow-hidden rounded-lg border-2 text-left transition ${
                      selected
                        ? "border-emerald-700 ring-4 ring-emerald-100"
                        : "border-slate-200 hover:border-emerald-400"
                    }`}
                  >
                    <span className="relative block aspect-square w-full">
                      <NextImage
                        src={FEED_PHOTOS[option.id]}
                        alt={option.labelBn}
                        fill
                        sizes="(min-width: 1024px) 220px, 33vw"
                        className="object-cover transition group-hover:scale-105"
                      />
                      {selected && (
                        <span className="ms-pop absolute right-1.5 top-1.5 flex h-7 w-7 items-center justify-center rounded-full bg-emerald-700 text-white">
                          <Check className="h-4 w-4" />
                        </span>
                      )}
                    </span>
                    <span
                      className={`block px-2 py-2.5 text-center text-lg font-bold ${
                        selected ? "bg-emerald-700 text-white" : "bg-white text-ink"
                      }`}
                    >
                      {option.labelBn}
                    </span>
                  </button>
                );
              })}
            </div>

            <label className="mt-5 flex items-center gap-3">
              <MapPin className="h-6 w-6 shrink-0 text-emerald-800" aria-hidden="true" />
              <span className="shrink-0 text-base font-semibold text-slate-700">আপনার এলাকা</span>
              <select
                id="union-select"
                value={unionId}
                onChange={(event) => {
                  const nextUnion = event.target.value;
                  setUnionId(nextUnion);
                  setSelectedUnionId(nextUnion).catch((error: unknown) => {
                    setSyncError(error instanceof Error ? error.message : "এলাকা সেভ করা যায়নি");
                  });
                }}
                className="min-h-[52px] min-w-0 flex-1 rounded-lg border border-slate-300 bg-paper px-3 text-lg font-semibold text-ink"
              >
                <optgroup label="প্রধান দুগ্ধ এলাকা">
                  {DAIRY_BELT_UNIONS.map((area) => (
                    <option key={area.unionId} value={area.unionId}>
                      {area.labelBn}
                    </option>
                  ))}
                </optgroup>
                {(Object.keys(DIVISIONS_BN) as DivisionId[]).map((division) => (
                  <optgroup key={division} label={DIVISIONS_BN[division]}>
                    {DISTRICT_AREAS.filter((area) => area.division === division).map((area) => (
                      <option key={area.unionId} value={area.unionId}>
                        {area.labelBn} জেলা
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </label>
          </section>

          {/* Step 2 — maize photo */}
          <Reveal>
          <section className={`rounded-xl border border-slate-200 border-t-4 border-t-emerald-600 bg-white p-4 sm:p-5 ms-kantha ${photoFeed ? "" : "hidden"}`}>
            <StepHeading number="২" title="ভুট্টার ছবি তুলুন" hint="এক মুঠো, সাদা কাগজে, দিনের আলোয়" />
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              onChange={handleFileChange}
              className="hidden"
              aria-label="Capture or choose feed photo"
            />

            {!vision && !isInferring ? (
              <div className="mt-4 grid gap-4 sm:grid-cols-[1fr_1.2fr]">
                <figure className="overflow-hidden rounded-lg border border-slate-200 bg-paper">
                  <NextImage
                    src="/images/maize-example.jpg"
                    alt="ঠিকভাবে তোলা ভুট্টার দানার ছবির উদাহরণ"
                    width={480}
                    height={480}
                    className="h-auto w-full"
                  />
                  <figcaption className="px-3 py-2 text-center text-sm font-semibold text-slate-700">
                    এভাবে ছবি তুলুন
                  </figcaption>
                </figure>
                <div className="flex flex-col justify-between gap-4">
                  <ul className="space-y-3 text-lg">
                    {[
                      [Sun, "দিনের আলোয় তুলুন"],
                      [FileImage, "সাদা কাগজের উপর রাখুন"],
                      [Hand, "এক মুঠো দানা ছড়িয়ে দিন"],
                    ].map(([Icon, text]) => {
                      const TipIcon = Icon as typeof Sun;
                      return (
                        <li key={text as string} className="flex items-center gap-3">
                          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-amber-100 text-amber-800">
                            <TipIcon className="h-6 w-6" />
                          </span>
                          <span className="font-semibold text-ink">{text as string}</span>
                        </li>
                      );
                    })}
                  </ul>
                  <button
                    type="button"
                    disabled={!modelReady || isInferring}
                    onClick={() => fileInputRef.current?.click()}
                    className="flex min-h-[72px] w-full items-center justify-center gap-3 rounded-lg bg-emerald-800 px-5 text-2xl font-bold text-white shadow-lg shadow-emerald-900/20 transition hover:bg-emerald-900 disabled:opacity-50"
                  >
                    <Camera className="h-8 w-8" />
                    ছবি তুলুন
                  </button>
                  <p className="text-sm text-slate-500">ছবি আপনার ফোনেই থাকে, কোথাও পাঠানো হয় না।</p>
                </div>
              </div>
            ) : (
              <div className="mt-4 space-y-3">
                <FeedCanvas
                  imageSrc={imageSrc}
                  presetLabel={scanLabel}
                  vision={vision}
                  showBoxes={showBoxes}
                  showGradCam={showGradCam}
                  isLoading={isInferring}
                />
                {vision && vision.status === "OK" && vision.quality.passed && (
                  <div className="grid grid-cols-2 gap-3 text-center">
                    <div className="rounded-lg bg-emerald-50 p-3">
                      <p className="text-3xl font-bold text-emerald-800">
                        {toBn(vision.detections.filter((d) => d.label === "healthy" || d.label === "intact").length)}
                      </p>
                      <p className="text-base font-semibold text-emerald-900">ভালো দানা</p>
                    </div>
                    <div className="rounded-lg bg-red-50 p-3">
                      <p className="text-3xl font-bold text-red-700">
                        {toBn(vision.detections.filter((d) => d.label !== "healthy" && d.label !== "intact").length)}
                      </p>
                      <p className="text-base font-semibold text-red-900">খারাপ দানা</p>
                    </div>
                  </div>
                )}
                <button
                  type="button"
                  disabled={!modelReady || isInferring}
                  onClick={() => fileInputRef.current?.click()}
                  className="flex min-h-[56px] w-full items-center justify-center gap-2 rounded-lg border-2 border-emerald-800 px-4 text-lg font-bold text-emerald-900 hover:bg-emerald-50 disabled:opacity-50"
                >
                  {isInferring ? <LoaderCircle className="h-5 w-5 animate-spin" /> : <Camera className="h-5 w-5" />}
                  {isInferring ? "দেখা হচ্ছে…" : "আবার ছবি তুলুন"}
                </button>
              </div>
            )}

            {modelError && (
              <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-base text-red-900">
                ফোনে পরীক্ষা চালু করা যায়নি। পরে আবার চেষ্টা করুন অথবা সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।
              </p>
            )}
            {visionError && (
              <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-base text-red-900">
                {visionError}
              </p>
            )}
            {vision?.status === "ABSTAIN" && vision.quality.passed && modelManifest?.calibrated !== false && (
              <p role="alert" className="mt-3 rounded-lg border-2 border-violet-300 bg-violet-50 p-4 text-base text-violet-950">
                ছবি থেকে নিশ্চিত হওয়া গেল না। দিনের আলোয় আবার তুলুন অথবা সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।
              </p>
            )}
          </section>
          </Reveal>

          {/* Step 2 — oilcake / mixed questions */}
          {!photoFeed && (
            <section className="ms-kantha space-y-6 rounded-xl border border-slate-200 border-t-4 border-t-emerald-600 bg-white p-4 sm:p-5">
              <div>
                <StepHeading number="২" title="কতদিন ধরে রাখা?" />
                <div className="mt-4 grid grid-cols-3 gap-3" role="radiogroup" aria-label="কতদিন ধরে রাখা">
                  {STORAGE_ANSWERS.map((answer, index) => {
                    const selected = storageAnswer === answer.id;
                    return (
                      <button
                        key={answer.id}
                        type="button"
                        role="radio"
                        aria-checked={selected}
                        onClick={() => {
                          setStorageAnswer(answer.id);
                          setStorageDays(answer.days);
                        }}
                        className={`flex min-h-[96px] flex-col items-center justify-center gap-1 rounded-lg border-2 px-2 text-center transition ${
                          selected
                            ? "border-emerald-700 bg-emerald-700 text-white"
                            : "border-slate-200 bg-paper text-ink hover:border-emerald-400"
                        }`}
                      >
                        <span className="flex gap-1" aria-hidden="true">
                          {Array.from({ length: index + 1 }).map((_, dot) => (
                            <CalendarDays key={dot} className="h-6 w-6" />
                          ))}
                        </span>
                        <span className="text-base font-bold leading-tight">{answer.labelBn}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <StepHeading
                  number="৩"
                  title="কতটা খারাপ দেখাচ্ছে?"
                  hint="ছত্রাক, জমাট, কালো বা সবুজ দাগ, ভ্যাপসা গন্ধ"
                />
                <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4" role="radiogroup" aria-label="কতটা খারাপ">
                  {DAMAGE_ANSWERS.map((answer) => {
                    const selected = damageAnswer === answer.id;
                    return (
                      <button
                        key={answer.id}
                        type="button"
                        role="radio"
                        aria-checked={selected}
                        onClick={() => setDamageAnswer(answer.id)}
                        className={`overflow-hidden rounded-lg border-2 transition ${
                          selected
                            ? "border-emerald-700 ring-4 ring-emerald-100"
                            : "border-slate-200 hover:border-emerald-400"
                        }`}
                      >
                        <span className="relative block aspect-square w-full">
                          <NextImage
                            src={DAMAGE_PHOTOS[answer.id]}
                            alt={answer.labelBn}
                            fill
                            sizes="(min-width: 640px) 160px, 45vw"
                            className="object-cover"
                          />
                        </span>
                        <span
                          className={`flex items-center justify-center gap-2 px-2 py-2 text-base font-bold ${
                            selected ? "bg-emerald-700 text-white" : "bg-white text-ink"
                          }`}
                        >
                          <DamagePie fraction={answer.fraction} />
                          {answer.labelBn}
                        </span>
                      </button>
                    );
                  })}
                </div>
                <p className="mt-2 font-sans text-[11px] text-slate-500">
                  Kernel photos: White Maize Kernels dataset (Kiwoli et al., 2026, CC0)
                </p>
              </div>

              {!feedAnswersComplete && (
                <p className="rounded-lg bg-amber-50 px-4 py-3 text-base font-semibold text-amber-900">
                  ফল দেখতে দুটো প্রশ্নেরই উত্তর দিন।
                </p>
              )}
            </section>
          )}
        </div>

        <div className="space-y-5">
          {/* Result */}
          {advisory ? (
            <section className={`ms-theme-default overflow-hidden rounded-xl border-2 ${tierCardStyle}`} aria-live="polite">
              <div className="flex items-center gap-4 p-5">
                <span
                  className={`flex h-16 w-16 shrink-0 items-center justify-center rounded-full ${tierBadgeStyle}`}
                  aria-hidden="true"
                >
                  {activeTier === "RED" ? (
                    <XCircle className="h-10 w-10" />
                  ) : activeTier === "GREEN" ? (
                    <CheckCircle2 className="h-10 w-10" />
                  ) : activeTier === "AMBER" ? (
                    <AlertTriangle className="h-10 w-10" />
                  ) : (
                    <HelpCircle className="h-10 w-10" />
                  )}
                </span>
                <div>
                  <p className="text-2xl font-bold leading-tight">{TIER_TITLE_BN[activeTier]}</p>
                  {activeTier !== "ABSTAIN" && (
                    <p className="mt-1 text-base font-semibold opacity-80">
                      {kinetics.daysUntilHighRisk >= 30
                        ? "আগামী এক মাসে বড় বিপদের আশঙ্কা কম"
                        : kinetics.daysUntilHighRisk === 0
                          ? "এখনই বিপদ"
                          : `${toBn(kinetics.daysUntilHighRisk)} দিনের মধ্যে বিপদ বাড়বে`}
                    </p>
                  )}
                </div>
              </div>
              <div className="space-y-4 border-t border-black/10 bg-white/60 p-5">
                <p className="text-xl font-semibold leading-relaxed">{advisory.bangla_text}</p>
                {singleKernelCaution && (
                  <p className="text-base font-semibold">মাত্র একটি দানা দেখা গেছে — খাওয়ানোর আগে পরীক্ষা করিয়ে নিন।</p>
                )}
                {!photoFeed && (
                  <p className="text-sm">ছবি ছাড়া, আপনার উত্তর আর আবহাওয়া দেখে হিসাব করা।</p>
                )}
                <button
                  type="button"
                  onClick={() => void handlePlayBangla()}
                  disabled={isPlayingAudio}
                  className="flex min-h-[64px] w-full items-center justify-center gap-3 rounded-lg bg-ink px-4 text-xl font-bold text-white hover:bg-slate-800 disabled:opacity-70"
                >
                  <Volume2 className="h-7 w-7" />
                  {isPlayingAudio ? "শোনানো হচ্ছে…" : "শুনুন"}
                  <span className="flex h-5 items-end gap-0.5" aria-hidden="true">
                    {[0.5, 1, 0.7, 0.9, 0.4].map((height, index) => (
                      <span
                        key={index}
                        style={{ height: `${Math.round(height * 18)}px` }}
                        className={`w-1 rounded-full bg-amber-400 ${isPlayingAudio ? "animate-pulse" : "opacity-60"}`}
                      />
                    ))}
                  </span>
                </button>
                <p className="text-sm leading-relaxed opacity-80">
                  এটি ঝুঁকির আন্দাজ, বিষ মাপার যন্ত্র নয়। সন্দেহ হলে সংগ্রহ কেন্দ্রে স্ট্রিপ টেস্ট করান।
                </p>
              </div>
            </section>
          ) : null}

          {syncError && (
            <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-base text-red-900">
              {syncError}
            </p>
          )}
          {canSyncScan && (
            <button
              type="button"
              onClick={() => void handleQueueScan()}
              disabled={isSyncing}
              className={`flex min-h-[60px] w-full items-center justify-center gap-2 rounded-lg px-4 text-lg font-bold text-white disabled:opacity-50 ${
                isOnline ? "bg-emerald-800 hover:bg-emerald-900" : "bg-amber-700 hover:bg-amber-800"
              }`}
            >
              <CloudUpload className="h-6 w-6" />
              {isSyncing ? "পাঠানো হচ্ছে…" : isOnline ? "ডেইরি কোম্পানিকে জানান" : "ফোনে রাখুন · নেট এলে যাবে"}
            </button>
          )}
          {scanSource === "preset" && (
            <p className="rounded-lg bg-slate-100 px-4 py-2 text-sm text-slate-600">
              এটি নমুনা — আসল পরীক্ষা নয়, কোম্পানিকে পাঠানো যাবে না।
            </p>
          )}
        </div>
      </div>

      {/* The coming week */}
      <Reveal>
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <figure className="ms-zoom relative h-28 w-full overflow-hidden sm:h-36">
          <NextImage
            src="/images/char-cattle-river.jpg"
            alt="নীল আকাশের নিচে নদীর চরে চরছে গরুর পাল"
            fill
            sizes="(min-width: 1024px) 1024px, 100vw"
            className="object-cover object-[center_70%]"
          />
          <figcaption className="absolute bottom-1.5 right-2 rounded bg-black/40 px-2 py-0.5 font-sans text-[10px] text-white/85">
            Photo: Water Alternatives Photos / Wikimedia Commons, CC0
          </figcaption>
        </figure>
        <div className="p-4 sm:p-5">
        <StepHeading
          number={photoFeed ? "৩" : "৪"}
          title="সামনের ৭ দিন কী হবে?"
          hint={
            weatherState === "loading"
              ? "এলাকার আবহাওয়া আনা হচ্ছে…"
              : weatherState === "ready" || weatherState === "stale"
                ? "আপনার এলাকার গত ১৪ দিন আর আগামী ৭ দিনের আবহাওয়া"
                : weatherState === "cached"
                  ? "ইন্টারনেট নেই · আগে সেভ করা আবহাওয়া"
                  : "আবহাওয়া পাওয়া যায়নি · তাই ঝুঁকি দেখানো হচ্ছে না"
          }
        />
        <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[
            [Thermometer, "তাপমাত্রা", `${toBn(tempC)}°`, "text-red-700"],
            [Droplets, "বাতাসে আর্দ্রতা", `${toBn(rhPct)}%`, "text-sky-700"],
            [Milk, "দুধে বিষের আন্দাজ", riskReady ? toBn(kinetics.projectedMilkAfm1NgL) : "—", "text-ink"],
            [
              Clock,
              "বিপদের আগে সময়",
              riskReady
                ? kinetics.daysUntilHighRisk >= 30
                  ? "৩০+ দিন"
                  : `${toBn(kinetics.daysUntilHighRisk)} দিন`
                : "—",
              "text-ink",
            ],
          ].map(([Icon, label, value, color]) => {
            const StatIcon = Icon as typeof Thermometer;
            return (
              <div key={label as string} className="rounded-lg border border-slate-200 bg-paper p-4">
                <StatIcon className={`h-7 w-7 ${color as string}`} aria-hidden="true" />
                <p className="mt-2 text-3xl font-bold text-ink">{value as string}</p>
                <p className="text-base text-slate-600">{label as string}</p>
              </div>
            );
          })}
        </div>

        <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-3">
          {[
            ["কতদিন রাখা", storageDays, 1, 45, (v: number) => setStorageDays(v), "Storage duration in days", `${toBn(storageDays)} দিন`],
            ["আর্দ্রতা", rhPct, 40, 98, (v: number) => setRhPct(v), "Relative humidity scenario", `${toBn(rhPct)}%`],
            ["তাপমাত্রা", tempC, 18, 40, (v: number) => setTempC(v), "Temperature scenario", `${toBn(tempC)}°`],
          ].map(([label, value, min, max, onChange, aria, shown]) => (
            <label key={aria as string} className="block space-y-1">
              <span className="flex justify-between text-base font-semibold text-slate-700">
                <span>{label as string}</span>
                <span>{shown as string}</span>
              </span>
              <input
                type="range"
                min={min as number}
                max={max as number}
                value={value as number}
                onChange={(event) => (onChange as (v: number) => void)(Number(event.target.value))}
                className="h-8 w-full accent-emerald-700"
                aria-label={aria as string}
              />
            </label>
          ))}
        </div>

        <div className="mt-5">
          <Afm1TrajectoryChart
            trajectory={weatherAvailable ? kinetics.trajectory : []}
            intervention={intervention}
            reductionPct={kinetics.reductionPct}
            onSelectIntervention={setIntervention}
            disabled={!riskReady}
          />
        </div>
        </div>
      </section>
      </Reveal>

      {/* Demo + technical details for judges */}
      <Reveal>
      <details className="ms-kantha group rounded-xl border border-slate-200 border-t-4 border-t-emerald-600 bg-white p-4 sm:p-5">
        <summary className="flex min-h-[52px] cursor-pointer list-none items-center justify-between text-lg font-semibold text-ink [&::-webkit-details-marker]:hidden">
          নমুনা দেখুন ও প্রযুক্তিগত তথ্য
          <ChevronDown className="h-5 w-5 transition group-open:rotate-180" aria-hidden="true" />
        </summary>
        <div className="mt-4 space-y-4 font-sans">
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                onClick={() => handleSelectPreset(preset)}
                className="flex min-h-[52px] items-center gap-2 rounded-md border border-slate-200 bg-paper px-3 text-sm font-semibold text-ink transition hover:border-emerald-400"
              >
                <span
                  aria-hidden="true"
                  className={`h-2.5 w-2.5 rounded-full ${
                    preset.label.includes("RED")
                      ? "bg-red-500"
                      : preset.label.includes("AMBER")
                        ? "bg-amber-500"
                        : preset.label.includes("GREEN")
                          ? "bg-emerald-500"
                          : "bg-violet-500"
                  }`}
                />
                {preset.label}
              </button>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-2 sm:max-w-md">
            <button
              type="button"
              onClick={() => setShowBoxes((visible) => !visible)}
              aria-pressed={showBoxes}
              className={`flex min-h-[52px] items-center justify-center gap-2 rounded-md border px-2 text-sm font-semibold ${
                showBoxes ? "border-ink bg-ink text-white" : "border-slate-200 bg-paper text-ink"
              }`}
            >
              <Eye className="h-4 w-4" /> YOLOv11n boxes
            </button>
            <button
              type="button"
              onClick={() => setShowGradCam((visible) => !visible)}
              aria-pressed={showGradCam}
              className={`flex min-h-[52px] items-center justify-center gap-2 rounded-md border px-2 text-sm font-semibold ${
                showGradCam ? "border-ink bg-ink text-white" : "border-slate-200 bg-paper text-ink"
              }`}
            >
              <Flame className="h-4 w-4" /> Activation map
            </button>
          </div>
          <dl className="grid gap-x-6 gap-y-1 text-xs text-slate-600 sm:grid-cols-2">
            <div className="flex justify-between gap-2 border-b border-slate-100 py-1">
              <dt>Model</dt>
              <dd className="font-mono">{modelManifest?.model_version ?? "loading"}</dd>
            </div>
            <div className="flex justify-between gap-2 border-b border-slate-100 py-1">
              <dt>Advisory script</dt>
              <dd className="font-mono">{advisory?.script_id ?? "—"} · fixed, zero LLM</dd>
            </div>
            <div className="flex justify-between gap-2 border-b border-slate-100 py-1">
              <dt>English advice</dt>
              <dd className="text-right">{advisory?.english_text ?? "—"}</dd>
            </div>
            <div className="flex justify-between gap-2 border-b border-slate-100 py-1">
              <dt>Feed type</dt>
              <dd>{feedOption.labelEn}{photoFeed ? " (photo check)" : " (storage + weather only)"}</dd>
            </div>
          </dl>
          <p className="text-xs text-slate-500">
            Activation preview only; this ONNX model does not export gradient-based Grad-CAM.
            MilkShield ranks risk and directs strip/lab testing — it never measures toxin from a photo.
          </p>
        </div>
      </details>
      </Reveal>
    </div>
  );
}

function StepHeading({ number, title, hint }: { number: string; title: string; hint?: string }) {
  return (
    <div className="flex items-start gap-3">
      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-emerald-800 text-xl font-bold text-white">
        {number}
      </span>
      <div>
        <h2 className="font-bengali text-2xl font-bold leading-tight text-ink">{title}</h2>
        {hint && <p className="mt-0.5 text-base text-slate-600">{hint}</p>}
      </div>
    </div>
  );
}
