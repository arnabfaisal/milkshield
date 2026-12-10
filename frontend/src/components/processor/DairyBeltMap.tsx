"use client";

import { useEffect, useMemo, useState } from "react";
import {
  CircleMarker,
  GeoJSON,
  MapContainer,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet";
import type { DairyBeltGeoJson } from "@/types/api";
import type { VillageRiskSummary } from "@/types/api";
import { getBundledDairyBeltGeoJson } from "@/lib/api/mapData";
import { useNetworkStatus } from "@/lib/useNetworkStatus";

interface DairyBeltMapProps {
  villages: VillageRiskSummary[];
}

function riskColor(tier: VillageRiskSummary["risk_tier"]): string {
  if (tier === "RED") return "#B4452A";
  if (tier === "AMBER") return "#C98A1B";
  if (tier === "ABSTAIN") return "#6B5B8A";
  return "#3A6342";
}

/** Zoom the map so every village with data is visible (districts can be far from the belt). */
function FitToVillages({ villages }: DairyBeltMapProps) {
  const map = useMap();
  const key = villages.map((village) => village.union_id).join(",");
  useEffect(() => {
    if (villages.length === 0) return;
    const lats = villages.map((village) => village.latitude);
    const lons = villages.map((village) => village.longitude);
    map.fitBounds(
      [
        [Math.min(...lats), Math.min(...lons)],
        [Math.max(...lats), Math.max(...lons)],
      ],
      { padding: [36, 36], maxZoom: 8 }
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, key]);
  return null;
}

export default function DairyBeltMap({ villages }: DairyBeltMapProps) {
  const isOnline = useNetworkStatus();
  const [geometry, setGeometry] = useState<DairyBeltGeoJson | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadLocalGeometry() {
      try {
        const parsed = await getBundledDairyBeltGeoJson();
        if (active) setGeometry(parsed);
      } catch (loadError) {
        if (active) {
          setError(
            loadError instanceof Error
              ? loadError.message
              : "The bundled map could not be loaded."
          );
        }
      }
    }
    void loadLocalGeometry();
    return () => {
      active = false;
    };
  }, []);

  const boundary = useMemo(() => {
    if (geometry === null) return null;
    return {
      type: "FeatureCollection" as const,
      features: geometry.features.filter(
        (feature) =>
          feature.properties.feature_kind === "country_boundary" &&
          feature.geometry.type === "Polygon"
      ),
    };
  }, [geometry]);

  if (error !== null) {
    return (
      <div
        role="alert"
        className="flex min-h-[22rem] items-center justify-center rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-800"
      >
        Local map error: {error}
      </div>
    );
  }

  if (boundary === null) {
    return (
      <div
        aria-label="Loading bundled Bangladesh map"
        className="flex min-h-[22rem] animate-pulse items-center justify-center rounded-xl border border-slate-200 bg-slate-100 text-sm font-medium text-slate-500"
      >
        Loading bundled village map…
      </div>
    );
  }

  return (
    <div className="relative">
      {!isOnline && (
        <p className="absolute left-3 top-3 z-[500] rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-bold text-amber-900">
          Offline · Local GeoJSON
        </p>
      )}
      <MapContainer
        center={[23.8, 90.2]}
        className="h-[22rem] w-full rounded-xl"
        scrollWheelZoom
        zoom={7}
      >
        {isOnline && (
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
        )}
        <GeoJSON
          data={boundary}
          style={{
            color: "#7C7363",
            fillColor: "#EAE2D1",
            fillOpacity: 0.62,
            weight: 1.5,
          }}
        />
        <FitToVillages villages={villages} />
        {villages.map((village) => (
          <CircleMarker
            center={[village.latitude, village.longitude]}
            key={village.union_id}
            pathOptions={{
              color: "#ffffff",
              fillColor: riskColor(village.risk_tier),
              fillOpacity: 0.92,
              weight: 2,
            }}
            radius={8}
          >
            <Tooltip>
              <span className="font-semibold">
                {village.name_en}, {village.district}
              </span>
              <br />
              {village.risk_tier} · {village.projected_afm1_ng_l.toFixed(1)} ng/L
            </Tooltip>
          </CircleMarker>
        ))}
      </MapContainer>
      {villages.length === 0 && (
        <div className="pointer-events-none absolute inset-0 z-[400] flex items-center justify-center">
          <p className="rounded-xl border border-slate-200 bg-white/95 px-4 py-3 text-sm text-slate-600">
            No village risk markers are available yet.
          </p>
        </div>
      )}
    </div>
  );
}
