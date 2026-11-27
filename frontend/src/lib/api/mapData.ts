import {
  DairyBeltGeoJson,
  DairyBeltGeoJsonSchema,
} from "@/types/api";

export async function getBundledDairyBeltGeoJson(): Promise<DairyBeltGeoJson> {
  const response = await fetch("/geo/bd_dairy_belt.geojson", {
    cache: "force-cache",
  });
  if (!response.ok) {
    throw new Error(`Bundled map request failed (${response.status}).`);
  }
  const payload: unknown = await response.json();
  return DairyBeltGeoJsonSchema.parse(payload);
}
