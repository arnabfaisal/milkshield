"""Unit and mocked-HTTP integration tests for backend/app/modules/weather."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Generator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.seed_unions import BANGLADESH_DAIRY_UNIONS
from app.main import create_app
from app.modules.advisory.service import AdvisoryService
from app.modules.kinetics.schemas import KineticsInput
from app.modules.kinetics.service import KineticsService
from app.modules.scans.repository import InMemoryScanRepository
from app.modules.scans.service import ScanService, get_scan_service
from app.modules.weather.client import (
    OpenMeteoClient,
    OpenMeteoClientError,
    parse_hourly_payload,
)
from app.modules.weather.models import WeatherCache
from app.modules.weather.repository import (
    PostgresWeatherRepository,
    UnionCentroid,
    WeatherCacheEntry,
)
from app.modules.weather.service import (
    WeatherService,
    create_weather_scheduler,
    get_weather_service,
    stitch_hourly_series,
)

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


class InMemoryWeatherRepository:
    """In-memory repository implementing WeatherRepositoryProtocol for isolated tests."""

    def __init__(self) -> None:
        self.centroids: dict[str, UnionCentroid] = {
            u.union_id: UnionCentroid(
                union_id=u.union_id,
                latitude=u.latitude,
                longitude=u.longitude,
            )
            for u in BANGLADESH_DAIRY_UNIONS
        }
        self.cache: dict[str, WeatherCacheEntry] = {}

    async def get_union_centroid(self, union_id: str) -> UnionCentroid | None:
        return self.centroids.get(union_id)

    async def list_union_centroids(self) -> list[UnionCentroid]:
        return [self.centroids[k] for k in sorted(self.centroids)]

    async def get_cached_weather(self, union_id: str) -> WeatherCacheEntry | None:
        return self.cache.get(union_id)

    async def upsert_cached_weather(self, entry: WeatherCacheEntry) -> None:
        self.cache[entry.union_id] = entry


def _build_open_meteo_payload(
    start_utc: datetime,
    hours: int,
    *,
    temp_c: float,
    rh_pct: float,
    null_tail_hours: int = 0,
    drop_hour_index: int | None = None,
) -> dict[str, Any]:
    times: list[str] = []
    temps: list[float | None] = []
    rhs: list[float | None] = []
    valid_cutoff = hours - null_tail_hours
    for idx in range(hours):
        if drop_hour_index is not None and idx == drop_hour_index:
            continue
        ts = start_utc + timedelta(hours=idx)
        times.append(ts.strftime("%Y-%m-%dT%H:%M"))
        if idx < valid_cutoff:
            temps.append(temp_c)
            rhs.append(rh_pct)
        else:
            temps.append(None)
            rhs.append(None)
    return {
        "hourly": {
            "time": times,
            "temperature_2m": temps,
            "relative_humidity_2m": rhs,
        }
    }


def _make_healthy_transport(
    anchor_now: datetime,
    *,
    era5_temp: float = 31.5,
    era5_rh: float = 85.0,
    forecast_temp: float = 32.5,
    forecast_rh: float = 87.0,
    era5_lag_days: int = 5,
    lookback_days: int = 14,
    forecast_days: int = 7,
    drop_forecast_hour: int | None = None,
) -> tuple[httpx.MockTransport, list[httpx.Request]]:
    recorded_requests: list[httpx.Request] = []
    now_hour = anchor_now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    start_utc = now_hour - timedelta(days=lookback_days)
    total_hours = (lookback_days + forecast_days) * 24

    def handler(request: httpx.Request) -> httpx.Response:
        recorded_requests.append(request)
        url_str = str(request.url)
        if url_str.startswith(ARCHIVE_URL):
            # ERA5 returns lookback_days + 1 calendar days, with the trailing ~5 days as null lag
            era5_hours = lookback_days * 24 + 1
            payload = _build_open_meteo_payload(
                start_utc,
                era5_hours,
                temp_c=era5_temp,
                rh_pct=era5_rh,
                null_tail_hours=era5_lag_days * 24,
            )
            return httpx.Response(200, json=payload)

        if url_str.startswith(FORECAST_URL):
            payload = _build_open_meteo_payload(
                start_utc,
                total_hours + 24,
                temp_c=forecast_temp,
                rh_pct=forecast_rh,
                drop_hour_index=drop_forecast_hour,
            )
            return httpx.Response(200, json=payload)

        return httpx.Response(404, json={"error": "unexpected url"})

    return httpx.MockTransport(handler), recorded_requests


# ---------------------------------------------------------------------------
# Unit tests: payload parsing & ERA5/Forecast gap-stitching
# ---------------------------------------------------------------------------


def test_parse_hourly_payload_skips_null_and_out_of_bounds() -> None:
    payload = {
        "hourly": {
            "time": [
                "2026-11-27T00:00",
                "2026-11-27T01:00Z",
                "2026-11-27T02:00",
                "2026-11-27T03:00",
            ],
            "temperature_2m": [31.2, None, 99.0, 29.8],
            "relative_humidity_2m": [84.0, None, 75.0, 120.0],
        }
    }
    parsed = parse_hourly_payload(payload)
    assert list(parsed.keys()) == [datetime(2026, 11, 27, 0, 0, tzinfo=UTC)]
    assert parsed[datetime(2026, 11, 27, 0, 0, tzinfo=UTC)] == (31.2, 84.0)


def test_parse_hourly_payload_rejects_malformed_arrays() -> None:
    with pytest.raises(OpenMeteoClientError):
        parse_hourly_payload({"hourly": {"time": ["2026-11-27T00:00"], "temperature_2m": []}})


def test_stitch_hourly_series_prefers_era5_and_bridges_lag_with_forecast() -> None:
    now_hour = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
    start_utc = now_hour - timedelta(days=14)
    total_hours = (14 + 7) * 24

    # ERA5 available up to 5 days before now_hour; Forecast covers all hours
    era5_cutoff = now_hour - timedelta(days=5)
    era5_points = {
        start_utc + timedelta(hours=h): (30.0, 80.0)
        for h in range(total_hours)
        if (start_utc + timedelta(hours=h)) <= era5_cutoff
    }
    forecast_points = {
        start_utc + timedelta(hours=h): (32.0, 86.0)
        for h in range(total_hours)
    }

    stitched = stitch_hourly_series(
        start_utc=start_utc,
        now_hour_utc=now_hour,
        total_hours=total_hours,
        era5_points=era5_points,
        forecast_points=forecast_points,
    )
    assert stitched is not None
    assert len(stitched) == total_hours
    # Zero timestamp gaps
    for idx in range(1, len(stitched)):
        assert stitched[idx].timestamp_utc - stitched[idx - 1].timestamp_utc == timedelta(hours=1)
    # Historical ERA5 window uses era5; 5-day lag + 7-day forecast uses forecast
    assert stitched[0].source == "era5"
    assert stitched[0].temp_c == 30.0
    lag_start_idx = (14 - 5) * 24 + 1
    assert stitched[lag_start_idx].source == "forecast"
    assert stitched[lag_start_idx].temp_c == 32.0
    assert stitched[-1].source == "forecast"


def test_stitch_hourly_series_returns_none_on_single_hour_gap() -> None:
    now_hour = datetime(2026, 11, 27, 0, 0, tzinfo=UTC)
    start_utc = now_hour - timedelta(days=2)
    total_hours = (2 + 1) * 24
    forecast_points = {
        start_utc + timedelta(hours=h): (28.0, 75.0)
        for h in range(total_hours)
        if h != 30
    }
    assert (
        stitch_hourly_series(
            start_utc=start_utc,
            now_hour_utc=now_hour,
            total_hours=total_hours,
            era5_points={},
            forecast_points=forecast_points,
        )
        is None
    )


# ---------------------------------------------------------------------------
# Mocked-HTTP integration tests: WeatherService + 6h Cache + Abstention
# ---------------------------------------------------------------------------


async def test_weather_service_era5_forecast_stitching_and_6h_cache_hit() -> None:
    anchor_now = datetime(2026, 11, 27, 14, 15, tzinfo=UTC)
    transport, requests = _make_healthy_transport(anchor_now)
    client = OpenMeteoClient(ARCHIVE_URL, FORECAST_URL, timeout_seconds=5.0, transport=transport)
    repo = InMemoryWeatherRepository()
    service = WeatherService(client=client, repository=repo, cache_ttl_seconds=21600)

    # 1. Cold fetch -> calls both Archive and Forecast endpoints
    res1 = await service.get_union_weather_series("shahjadpur", now_utc=anchor_now)
    assert res1.status == "ok"
    assert res1.union_id == "shahjadpur"
    assert len(res1.hourly_series) == (14 + 7) * 24
    assert res1.fetched_at_utc == anchor_now
    assert res1.mean_temp_c is not None
    assert res1.mean_rh_pct is not None
    assert len(requests) == 2

    # Check forecast request includes past_days=14 and forecast_days=8 (because hour=14 != 0)
    forecast_req = next(r for r in requests if str(r.url).startswith(FORECAST_URL))
    assert forecast_req.url.params["past_days"] == "14"
    assert forecast_req.url.params["forecast_days"] == "8"

    # 2. Warm cache hit 3 hours later -> ZERO HTTP requests
    res2 = await service.get_union_weather_series(
        "shahjadpur",
        now_utc=anchor_now + timedelta(hours=3),
    )
    assert res2.status == "ok"
    assert res2.fetched_at_utc == anchor_now
    assert len(res2.hourly_series) == 504
    assert len(requests) == 2

    # 3. Sub-window slice (7d lookback + 3d forecast) still hits 6h cache
    res_sub = await service.get_union_weather_series(
        "shahjadpur",
        lookback_days=7,
        forecast_days=3,
        now_utc=anchor_now + timedelta(hours=4),
    )
    assert res_sub.status == "ok"
    assert len(res_sub.hourly_series) == (7 + 3) * 24
    assert len(requests) == 2

    # 4. Expired cache (> 6 hours) triggers fresh Open-Meteo fetch
    expired_now = anchor_now + timedelta(seconds=21601)
    transport_exp, requests_exp = _make_healthy_transport(expired_now)
    service_exp = WeatherService(
        client=OpenMeteoClient(ARCHIVE_URL, FORECAST_URL, transport=transport_exp),
        repository=repo,
        cache_ttl_seconds=21600,
    )
    res3 = await service_exp.get_union_weather_series("shahjadpur", now_utc=expired_now)
    assert res3.status == "ok"
    assert res3.fetched_at_utc == expired_now
    assert len(requests_exp) == 2


@pytest.mark.parametrize("failure_mode", ["archive_503", "forecast_timeout", "gap_in_forecast"])
async def test_weather_service_upstream_failure_returns_incomplete_and_never_green(
    failure_mode: str,
) -> None:
    anchor_now = datetime(2026, 11, 27, 0, 0, tzinfo=UTC)
    now_hour = anchor_now.replace(minute=0, second=0, microsecond=0)
    start_utc = now_hour - timedelta(days=14)

    def handler(request: httpx.Request) -> httpx.Response:
        url_str = str(request.url)
        if url_str.startswith(ARCHIVE_URL):
            if failure_mode == "archive_503":
                return httpx.Response(503, json={"error": "archive unavailable"})
            return httpx.Response(
                200,
                json=_build_open_meteo_payload(
                    start_utc,
                    14 * 24 + 1,
                    temp_c=24.0,
                    rh_pct=54.0,
                    null_tail_hours=5 * 24,
                ),
            )
        if failure_mode == "forecast_timeout":
            raise httpx.ReadTimeout("upstream Open-Meteo timeout", request=request)
        # gap_in_forecast: drop hour inside the 5-day ERA5 lag window (index 10*24 = 240)
        return httpx.Response(
            200,
            json=_build_open_meteo_payload(
                start_utc,
                21 * 24,
                temp_c=24.0,
                rh_pct=54.0,
                drop_hour_index=10 * 24,
            ),
        )

    client = OpenMeteoClient(
        ARCHIVE_URL,
        FORECAST_URL,
        timeout_seconds=1.0,
        transport=httpx.MockTransport(handler),
    )
    repo = InMemoryWeatherRepository()
    service = WeatherService(client=client, repository=repo)

    weather = await service.get_union_weather_series("sherpur", now_utc=anchor_now)
    assert weather.status == "incomplete_weather"
    assert weather.hourly_series == []
    assert weather.mean_temp_c is None
    assert weather.mean_rh_pct is None

    # Constitutional safety invariant: incomplete weather NEVER produces GREEN downstream
    kinetics = KineticsService().simulate_risk(
        KineticsInput(
            union_id="sherpur",
            feed_type="maize",
            damaged_kernel_pct=1.0,
            days_stored=1,
            intervention="pics",
        ),
        weather,
    )
    assert kinetics.status == "ABSTAIN"
    assert kinetics.abstention_reason == "incomplete_weather"

    advisory = AdvisoryService().resolve_advisory(
        vision_status="OK",
        quality_reason=None,
        kinetics=kinetics,
    )
    assert advisory.tier == "ABSTAIN"
    assert advisory.script_id == "MS_ABSTAIN_WEATHER_01"


async def test_weather_service_unknown_union_abstains_without_http_calls() -> None:
    transport, requests = _make_healthy_transport(datetime(2026, 11, 27, 6, 0, tzinfo=UTC))
    service = WeatherService(
        client=OpenMeteoClient(ARCHIVE_URL, FORECAST_URL, transport=transport),
        repository=InMemoryWeatherRepository(),
    )
    res = await service.get_union_weather_series("weather_outage")
    assert res.status == "incomplete_weather"
    assert res.hourly_series == []
    assert requests == []


async def test_refresh_all_unions_and_scheduler_registration() -> None:
    anchor_now = datetime.now(UTC)  # refresh_all_unions() reads the real clock
    transport, requests = _make_healthy_transport(anchor_now)
    repo = InMemoryWeatherRepository()
    service = WeatherService(
        client=OpenMeteoClient(ARCHIVE_URL, FORECAST_URL, transport=transport),
        repository=repo,
    )

    summary = await service.refresh_all_unions()
    assert summary.refreshed_unions == 6
    assert summary.incomplete_unions == 0
    assert len(requests) == 12
    assert len(repo.cache) == 6

    scheduler = create_weather_scheduler(service)
    job = scheduler.get_job("daily_weather_refresh_0600_bst")
    assert job is not None
    assert str(scheduler.timezone) == "Asia/Dhaka"


# ---------------------------------------------------------------------------
# PostgreSQL repository tests (mocked AsyncSession + DB fallback)
# ---------------------------------------------------------------------------


async def test_postgres_repository_cache_roundtrip_and_db_fallback() -> None:
    # 1. Mocked AsyncSession verifies WeatherCache insert/read roundtrip
    stored_row: WeatherCache | None = None

    class _FakeSession:
        async def get(self, model: Any, key: str) -> Any:
            if model is WeatherCache and stored_row is not None and stored_row.union_id == key:
                return stored_row
            return None

        def add(self, obj: Any) -> None:
            nonlocal stored_row
            if isinstance(obj, WeatherCache):
                stored_row = obj

        async def commit(self) -> None:
            return None

        async def execute(self, _stmt: Any) -> Any:
            row = MagicMock(union_id="shahjadpur", latitude=24.1721, longitude=89.5912)
            result = MagicMock()
            result.first.return_value = row
            return result

    @asynccontextmanager
    async def _fake_factory() -> AsyncIterator[_FakeSession]:
        yield _FakeSession()

    repo = PostgresWeatherRepository(session_factory=_fake_factory)  # type: ignore[arg-type]
    centroid = await repo.get_union_centroid("shahjadpur")
    assert centroid == UnionCentroid("shahjadpur", 24.1721, 89.5912)

    now = datetime(2026, 11, 27, 6, 0, tzinfo=UTC)
    await repo.upsert_cached_weather(
        WeatherCacheEntry(
            union_id="shahjadpur",
            status="ok",
            hourly_series=[],
            mean_temp_c=31.0,
            mean_rh_pct=84.0,
            fetched_at_utc=now,
        )
    )
    cached = await repo.get_cached_weather("shahjadpur")
    assert cached is not None
    assert cached.status == "ok"
    assert cached.mean_temp_c == 31.0
    assert cached.fetched_at_utc == now

    # 2. DB outage gracefully falls back to seed centroid for known unions and None for unknown
    @asynccontextmanager
    async def _failing_factory() -> AsyncIterator[Any]:
        session = MagicMock()
        session.execute = AsyncMock(side_effect=OperationalError("SELECT 1", {}, Exception("down")))
        yield session

    outage_repo = PostgresWeatherRepository(session_factory=_failing_factory)  # type: ignore[arg-type]
    fallback_centroid = await outage_repo.get_union_centroid("savar")
    assert fallback_centroid is not None
    assert fallback_centroid.union_id == "savar"
    assert await outage_repo.get_union_centroid("weather_outage") is None


# ---------------------------------------------------------------------------
# FastAPI endpoint integration tests (/api/v1/weather/* & /api/v1/scans)
# ---------------------------------------------------------------------------


@pytest.fixture()
def weather_wired_client() -> Generator[tuple[TestClient, InMemoryWeatherRepository], None, None]:
    anchor_now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    transport, _ = _make_healthy_transport(anchor_now)
    repo = InMemoryWeatherRepository()
    weather_service = WeatherService(
        client=OpenMeteoClient(ARCHIVE_URL, FORECAST_URL, transport=transport),
        repository=repo,
    )
    app = create_app()
    app.dependency_overrides[get_weather_service] = lambda: weather_service
    app.dependency_overrides[get_scan_service] = lambda: ScanService(
        weather_service=weather_service,
        kinetics_service=KineticsService(),
        advisory_service=AdvisoryService(),
        repository=InMemoryScanRepository(),
    )
    with TestClient(app) as test_client:
        yield test_client, repo


def test_weather_router_endpoints_and_rbac(
    weather_wired_client: tuple[TestClient, InMemoryWeatherRepository],
    processor_headers: dict[str, str],
    farmer_headers: dict[str, str],
) -> None:
    test_client, _ = weather_wired_client

    ok_resp = test_client.get("/api/v1/weather/shahjadpur")
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["status"] == "ok"
    assert body["union_id"] == "shahjadpur"
    assert len(body["hourly_series"]) == 504

    # Invalid query param rejected with 422
    assert test_client.get("/api/v1/weather/shahjadpur?lookback_days=0").status_code == 422

    # Unknown union safely returns incomplete_weather
    unknown_resp = test_client.get("/api/v1/weather/unknown_union")
    assert unknown_resp.status_code == 200
    assert unknown_resp.json()["status"] == "incomplete_weather"

    # Refresh endpoint RBAC: 401 unauth, 403 farmer, 200 processor
    assert test_client.post("/api/v1/weather/refresh").status_code == 401
    assert test_client.post("/api/v1/weather/refresh", headers=farmer_headers).status_code == 403
    refresh_resp = test_client.post("/api/v1/weather/refresh", headers=processor_headers)
    assert refresh_resp.status_code == 200
    assert refresh_resp.json()["refreshed_unions"] == 6
    assert refresh_resp.json()["incomplete_unions"] == 0


def test_scans_endpoint_with_live_weather_outage_abstains(
    farmer_headers: dict[str, str],
) -> None:
    def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("network unreachable", request=request)

    outage_weather = WeatherService(
        client=OpenMeteoClient(
            ARCHIVE_URL,
            FORECAST_URL,
            transport=httpx.MockTransport(failing_handler),
        ),
        repository=InMemoryWeatherRepository(),
    )
    app = create_app()
    app.dependency_overrides[get_weather_service] = lambda: outage_weather
    app.dependency_overrides[get_scan_service] = lambda: ScanService(
        weather_service=outage_weather,
        kinetics_service=KineticsService(),
        advisory_service=AdvisoryService(),
        repository=InMemoryScanRepository(),
    )

    with TestClient(app) as test_client:
        resp = test_client.post(
            "/api/v1/scans",
            headers=farmer_headers,
            json={
                "client_scan_uuid": str(uuid4()),
                "device_client_id": str(uuid4()),
                "union_id": "sherpur",
                "feed_type": "maize",
                "vision_summary": {
                    "status": "OK",
                    "quality_passed": True,
                    "rejection_reason": None,
                    "damaged_kernel_pct": 2.0,
                    "model_version": "yolov11n-maize-int8-v1.0",
                },
                "days_stored": 2,
                "intervention": "pics",
                "share_photo_opt_in": False,
            },
        )
        assert resp.status_code == 201
        data = json.loads(resp.text)
        assert data["kinetics"]["status"] == "ABSTAIN"
        assert data["advisory"]["tier"] == "ABSTAIN"
        assert data["advisory"]["script_id"] == "MS_ABSTAIN_WEATHER_01"
