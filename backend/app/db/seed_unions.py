"""Seed definitions and idempotent upserts for dairy-belt unions and all Bangladesh districts."""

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

# All 64 districts of Bangladesh (district-headquarters centroids, from Open-Meteo /
# GeoNames geocoding with five seats corrected by hand), so a farmer anywhere in the
# country can pick an area and get local weather. smallholder_count is 0 because no
# verified farm counts exist yet — dashboards must not treat it as data.
BANGLADESH_DISTRICT_AREAS: tuple[DairyUnionSeed, ...] = (
    DairyUnionSeed(union_id="dist_dhaka", name_en="Dhaka District", district="Dhaka", smallholder_count=0, latitude=23.7104, longitude=90.4074),
    DairyUnionSeed(union_id="dist_gazipur", name_en="Gazipur District", district="Gazipur", smallholder_count=0, latitude=23.9984, longitude=90.4223),
    DairyUnionSeed(union_id="dist_narayanganj", name_en="Narayanganj District", district="Narayanganj", smallholder_count=0, latitude=23.6135, longitude=90.503),
    DairyUnionSeed(union_id="dist_narsingdi", name_en="Narsingdi District", district="Narsingdi", smallholder_count=0, latitude=23.923, longitude=90.7177),
    DairyUnionSeed(union_id="dist_munshiganj", name_en="Munshiganj District", district="Munshiganj", smallholder_count=0, latitude=23.5517, longitude=90.5346),
    DairyUnionSeed(union_id="dist_manikganj", name_en="Manikganj District", district="Manikganj", smallholder_count=0, latitude=23.8577, longitude=90.0096),
    DairyUnionSeed(union_id="dist_tangail", name_en="Tangail District", district="Tangail", smallholder_count=0, latitude=24.2498, longitude=89.9166),
    DairyUnionSeed(union_id="dist_kishoreganj", name_en="Kishoreganj District", district="Kishoreganj", smallholder_count=0, latitude=24.4394, longitude=90.7829),
    DairyUnionSeed(union_id="dist_faridpur", name_en="Faridpur District", district="Faridpur", smallholder_count=0, latitude=23.6061, longitude=89.8406),
    DairyUnionSeed(union_id="dist_gopalganj", name_en="Gopalganj District", district="Gopalganj", smallholder_count=0, latitude=23.2235, longitude=90.0604),
    DairyUnionSeed(union_id="dist_madaripur", name_en="Madaripur District", district="Madaripur", smallholder_count=0, latitude=23.171, longitude=90.2094),
    DairyUnionSeed(union_id="dist_rajbari", name_en="Rajbari District", district="Rajbari", smallholder_count=0, latitude=23.7574, longitude=89.6445),
    DairyUnionSeed(union_id="dist_shariatpur", name_en="Shariatpur District", district="Shariatpur", smallholder_count=0, latitude=23.21, longitude=90.35),
    DairyUnionSeed(union_id="dist_chattogram", name_en="Chattogram District", district="Chattogram", smallholder_count=0, latitude=22.3384, longitude=91.8317),
    DairyUnionSeed(union_id="dist_coxs_bazar", name_en="Cox's Bazar District", district="Cox's Bazar", smallholder_count=0, latitude=21.4397, longitude=92.0096),
    DairyUnionSeed(union_id="dist_cumilla", name_en="Cumilla District", district="Cumilla", smallholder_count=0, latitude=23.4619, longitude=91.185),
    DairyUnionSeed(union_id="dist_feni", name_en="Feni District", district="Feni", smallholder_count=0, latitude=23.0144, longitude=91.3966),
    DairyUnionSeed(union_id="dist_brahmanbaria", name_en="Brahmanbaria District", district="Brahmanbaria", smallholder_count=0, latitude=23.9746, longitude=91.1123),
    DairyUnionSeed(union_id="dist_chandpur", name_en="Chandpur District", district="Chandpur", smallholder_count=0, latitude=23.2271, longitude=90.6543),
    DairyUnionSeed(union_id="dist_lakshmipur", name_en="Lakshmipur District", district="Lakshmipur", smallholder_count=0, latitude=22.9443, longitude=90.83),
    DairyUnionSeed(union_id="dist_noakhali", name_en="Noakhali District", district="Noakhali", smallholder_count=0, latitude=22.8667, longitude=91.1),
    DairyUnionSeed(union_id="dist_khagrachhari", name_en="Khagrachhari District", district="Khagrachhari", smallholder_count=0, latitude=22.6688, longitude=92.3841),
    DairyUnionSeed(union_id="dist_rangamati", name_en="Rangamati District", district="Rangamati", smallholder_count=0, latitude=22.6432, longitude=92.1919),
    DairyUnionSeed(union_id="dist_bandarban", name_en="Bandarban District", district="Bandarban", smallholder_count=0, latitude=22.1953, longitude=92.2195),
    DairyUnionSeed(union_id="dist_rajshahi", name_en="Rajshahi District", district="Rajshahi", smallholder_count=0, latitude=24.374, longitude=88.6011),
    DairyUnionSeed(union_id="dist_bogura", name_en="Bogura District", district="Bogura", smallholder_count=0, latitude=24.851, longitude=89.3711),
    DairyUnionSeed(union_id="dist_pabna", name_en="Pabna District", district="Pabna", smallholder_count=0, latitude=24.0064, longitude=89.2372),
    DairyUnionSeed(union_id="dist_sirajganj", name_en="Sirajganj District", district="Sirajganj", smallholder_count=0, latitude=24.4577, longitude=89.708),
    DairyUnionSeed(union_id="dist_natore", name_en="Natore District", district="Natore", smallholder_count=0, latitude=24.4111, longitude=88.9867),
    DairyUnionSeed(union_id="dist_naogaon", name_en="Naogaon District", district="Naogaon", smallholder_count=0, latitude=24.8042, longitude=88.9488),
    DairyUnionSeed(union_id="dist_joypurhat", name_en="Joypurhat District", district="Joypurhat", smallholder_count=0, latitude=25.0945, longitude=89.0229),
    DairyUnionSeed(union_id="dist_chapainawabganj", name_en="Chapainawabganj District", district="Chapainawabganj", smallholder_count=0, latitude=24.5903, longitude=88.2744),
    DairyUnionSeed(union_id="dist_khulna", name_en="Khulna District", district="Khulna", smallholder_count=0, latitude=22.8098, longitude=89.5644),
    DairyUnionSeed(union_id="dist_jashore", name_en="Jashore District", district="Jashore", smallholder_count=0, latitude=23.1697, longitude=89.2137),
    DairyUnionSeed(union_id="dist_satkhira", name_en="Satkhira District", district="Satkhira", smallholder_count=0, latitude=22.7082, longitude=89.0718),
    DairyUnionSeed(union_id="dist_bagerhat", name_en="Bagerhat District", district="Bagerhat", smallholder_count=0, latitude=22.6566, longitude=89.7912),
    DairyUnionSeed(union_id="dist_kushtia", name_en="Kushtia District", district="Kushtia", smallholder_count=0, latitude=23.9028, longitude=89.1194),
    DairyUnionSeed(union_id="dist_meherpur", name_en="Meherpur District", district="Meherpur", smallholder_count=0, latitude=23.7622, longitude=88.6318),
    DairyUnionSeed(union_id="dist_chuadanga", name_en="Chuadanga District", district="Chuadanga", smallholder_count=0, latitude=23.5387, longitude=89.201),
    DairyUnionSeed(union_id="dist_jhenaidah", name_en="Jhenaidah District", district="Jhenaidah", smallholder_count=0, latitude=23.542, longitude=89.183),
    DairyUnionSeed(union_id="dist_magura", name_en="Magura District", district="Magura", smallholder_count=0, latitude=23.487, longitude=89.4159),
    DairyUnionSeed(union_id="dist_narail", name_en="Narail District", district="Narail", smallholder_count=0, latitude=23.1551, longitude=89.4951),
    DairyUnionSeed(union_id="dist_barishal", name_en="Barishal District", district="Barishal", smallholder_count=0, latitude=22.705, longitude=90.3701),
    DairyUnionSeed(union_id="dist_bhola", name_en="Bhola District", district="Bhola", smallholder_count=0, latitude=22.6859, longitude=90.6482),
    DairyUnionSeed(union_id="dist_patuakhali", name_en="Patuakhali District", district="Patuakhali", smallholder_count=0, latitude=22.3683, longitude=90.3458),
    DairyUnionSeed(union_id="dist_pirojpur", name_en="Pirojpur District", district="Pirojpur", smallholder_count=0, latitude=22.5797, longitude=89.9752),
    DairyUnionSeed(union_id="dist_jhalokati", name_en="Jhalokati District", district="Jhalokati", smallholder_count=0, latitude=22.6426, longitude=90.2011),
    DairyUnionSeed(union_id="dist_barguna", name_en="Barguna District", district="Barguna", smallholder_count=0, latitude=22.1567, longitude=90.1176),
    DairyUnionSeed(union_id="dist_sylhet", name_en="Sylhet District", district="Sylhet", smallholder_count=0, latitude=24.899, longitude=91.872),
    DairyUnionSeed(union_id="dist_moulvibazar", name_en="Moulvibazar District", district="Moulvibazar", smallholder_count=0, latitude=24.4829, longitude=91.7774),
    DairyUnionSeed(union_id="dist_habiganj", name_en="Habiganj District", district="Habiganj", smallholder_count=0, latitude=24.3804, longitude=91.413),
    DairyUnionSeed(union_id="dist_sunamganj", name_en="Sunamganj District", district="Sunamganj", smallholder_count=0, latitude=25.0689, longitude=91.4024),
    DairyUnionSeed(union_id="dist_rangpur", name_en="Rangpur District", district="Rangpur", smallholder_count=0, latitude=25.7466, longitude=89.2517),
    DairyUnionSeed(union_id="dist_dinajpur", name_en="Dinajpur District", district="Dinajpur", smallholder_count=0, latitude=25.6274, longitude=88.6378),
    DairyUnionSeed(union_id="dist_gaibandha", name_en="Gaibandha District", district="Gaibandha", smallholder_count=0, latitude=25.3297, longitude=89.5435),
    DairyUnionSeed(union_id="dist_kurigram", name_en="Kurigram District", district="Kurigram", smallholder_count=0, latitude=25.8054, longitude=89.6362),
    DairyUnionSeed(union_id="dist_lalmonirhat", name_en="Lalmonirhat District", district="Lalmonirhat", smallholder_count=0, latitude=25.9172, longitude=89.4459),
    DairyUnionSeed(union_id="dist_nilphamari", name_en="Nilphamari District", district="Nilphamari", smallholder_count=0, latitude=25.9417, longitude=88.8467),
    DairyUnionSeed(union_id="dist_panchagarh", name_en="Panchagarh District", district="Panchagarh", smallholder_count=0, latitude=26.3334, longitude=88.5578),
    DairyUnionSeed(union_id="dist_thakurgaon", name_en="Thakurgaon District", district="Thakurgaon", smallholder_count=0, latitude=26.031, longitude=88.4699),
    DairyUnionSeed(union_id="dist_mymensingh", name_en="Mymensingh District", district="Mymensingh", smallholder_count=0, latitude=24.7564, longitude=90.4065),
    DairyUnionSeed(union_id="dist_jamalpur", name_en="Jamalpur District", district="Jamalpur", smallholder_count=0, latitude=24.9197, longitude=89.9481),
    DairyUnionSeed(union_id="dist_netrokona", name_en="Netrokona District", district="Netrokona", smallholder_count=0, latitude=24.8835, longitude=90.729),
    DairyUnionSeed(union_id="dist_sherpur", name_en="Sherpur District", district="Sherpur", smallholder_count=0, latitude=25.0188, longitude=90.0175),
)

# Every area a farmer can choose: the six dairy-belt unions plus all districts.
ALL_FARMER_AREAS: tuple[DairyUnionSeed, ...] = BANGLADESH_DAIRY_UNIONS + BANGLADESH_DISTRICT_AREAS


async def seed_dairy_unions() -> int:
    """Idempotently seed the 6 dairy-belt unions and all 64 district areas with PostGIS centroids."""
    session_factory = get_session_factory()
    inserted = 0
    async with session_factory() as session:
        for item in ALL_FARMER_AREAS:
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
    print(f"Seeded {count} new areas (total target: {len(ALL_FARMER_AREAS)}).")
