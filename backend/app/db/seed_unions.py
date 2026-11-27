"""Seed definitions and idempotent upserts for the 6 Bangladesh dairy belt unions."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from geoalchemy2.elements import WKTElement
from sqlalchemy import select

from app.core.database import get_session_factory
from app.db.base import import_all_models
from app.modules.weather.models import DairyUnion

import_all_models()


@dataclass(frozen=True)
class DairyUnionSeed:
    union_id: str
    name_en: str
    district: str
    smallholder_count: int
    latitude: float
    longitude: float
    calibration_factor: float = 1.0


BANGLADESH_DAIRY_UNIONS: tuple[DairyUnionSeed, ...] = (
    DairyUnionSeed(
        union_id="shahjadpur",
        name_en="Shahjadpur",
        district="Sirajganj",
        smallholder_count=340,
        latitude=24.1721,
        longitude=89.5912,
    ),
    DairyUnionSeed(
        union_id="bera",
        name_en="Bera",
        district="Pabna",
        smallholder_count=295,
        latitude=24.0736,
        longitude=89.6225,
    ),
    DairyUnionSeed(
        union_id="savar",
        name_en="Savar",
        district="Dhaka",
        smallholder_count=215,
        latitude=23.8583,
        longitude=90.2667,
    ),
    DairyUnionSeed(
        union_id="sirajdikhan",
        name_en="Sirajdikhan",
        district="Munshiganj",
        smallholder_count=180,
        latitude=23.5681,
        longitude=90.4083,
    ),
    DairyUnionSeed(
        union_id="patiya",
        name_en="Patiya",
        district="Chattogram",
        smallholder_count=165,
        latitude=22.2950,
        longitude=91.9790,
    ),
    DairyUnionSeed(
        union_id="sherpur",
        name_en="Sherpur",
        district="Bogura",
        smallholder_count=225,
        latitude=24.6750,
        longitude=89.4167,
    ),
)


async def seed_dairy_unions() -> int:
    """Idempotently seed all 6 dairy belt unions with PostGIS centroids."""
    session_factory = get_session_factory()
    inserted = 0
    async with session_factory() as session:
        for item in BANGLADESH_DAIRY_UNIONS:
            existing = await session.scalar(
                select(DairyUnion).where(DairyUnion.union_id == item.union_id)
            )
            if existing is None:
                session.add(
                    DairyUnion(
                        union_id=item.union_id,
                        name_en=item.name_en,
                        district=item.district,
                        smallholder_count=item.smallholder_count,
                        centroid_geom=WKTElement(
                            f"POINT({item.longitude} {item.latitude})",
                            srid=4326,
                        ),
                        calibration_factor=item.calibration_factor,
                    )
                )
                inserted += 1
        await session.commit()
    return inserted


if __name__ == "__main__":
    count = asyncio.run(seed_dairy_unions())
    print(f"Seeded {count} new dairy unions (total target: {len(BANGLADESH_DAIRY_UNIONS)}).")
