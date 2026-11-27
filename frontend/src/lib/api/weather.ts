import {
  UnionWeatherSeriesSchema,
  type UnionWeatherSeries,
} from "@/types/api";
import { API_BASE_URL } from "@/lib/api/client";

export async function fetchUnionWeather(
  unionId: string
): Promise<UnionWeatherSeries> {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/weather/${encodeURIComponent(unionId)}?lookback_days=14&forecast_days=7`,
    { headers: { Accept: "application/json" } }
  );
  if (!response.ok) {
    throw new Error(`Weather request failed with HTTP ${response.status}`);
  }

  const weather = UnionWeatherSeriesSchema.parse(await response.json());
  if (
    weather.status === "incomplete_weather" ||
    weather.mean_temp_c === null ||
    weather.mean_rh_pct === null ||
    weather.hourly_series.length === 0
  ) {
    throw new Error("Weather history is incomplete for this union");
  }
  return weather;
}
