"""Database setup and sample seed script for the Road Safety Reporting Portal."""

from __future__ import annotations

import argparse
import struct
import zlib
from pathlib import Path

from app.db import (
    add_moderator_update,
    create_hazard,
    get_connection,
    get_db_path,
    init_db,
)
from app.server import get_upload_dir
from app.validation import generate_anonymous_reporter_id


def make_sample_png(width: int, height: int, bg_rgb: tuple[int, int, int], accent_rgb: tuple[int, int, int]) -> bytes:
    """Create a valid PNG image using only Python stdlib (no Pillow required)."""
    rows = []
    cx, cy = width // 2, height // 2
    rx, ry = max(12, width // 4), max(10, height // 5)
    for y in range(height):
        row = bytearray([0])  # filter type 0
        for x in range(width):
            # Simple road-asphalt background with dashed lane line and central hazard marker
            in_ellipse = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0
            is_lane = abs(y - int(height * 0.18)) <= 2 and (x % 32) < 18
            if in_ellipse:
                row.extend(accent_rgb)
            elif is_lane:
                row.extend((245, 200, 66))
            else:
                row.extend(bg_rgb)
        rows.append(bytes(row))

    raw_data = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw_data)) + chunk(b"IEND", b"")


def seed_portal(reset: bool = False) -> None:
    """Initialize SQLite schema and populate realistic non-emergency hazard records."""
    db_path = get_db_path()
    upload_dir = get_upload_dir()

    if reset and db_path.exists():
        db_path.unlink()

    init_db(db_path)
    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT COUNT(*) AS cnt FROM hazards").fetchone()["cnt"]
    if existing > 0 and not reset:
        print(f"Database already contains {existing} hazard(s). Pass --reset to re-seed cleanly.")
        return

    # Generate sample evidence PNGs
    pothole_img = upload_dir / "seed_pothole_sample.png"
    pothole_img.write_bytes(make_sample_png(320, 180, (55, 65, 81), (180, 83, 9)))

    drain_img = upload_dir / "seed_drain_sample.png"
    drain_img.write_bytes(make_sample_png(320, 180, (51, 65, 85), (29, 78, 216)))

    light_img = upload_dir / "seed_streetlight_sample.png"
    light_img.write_bytes(make_sample_png(320, 180, (30, 41, 59), (234, 179, 8)))

    # 1. Pothole with landmark (Verified)
    h1 = create_hazard(
        reporter_id=generate_anonymous_reporter_id("seed-citizen-01"),
        hazard_type="Pothole",
        landmark="Opposite Metro Pillar 42, Oakwood Avenue",
        latitude=12.971598,
        longitude=77.594566,
        description="Deep pothole (~55 cm across) in the kerbside lane causing abrupt braking near Metro Pillar 42.",
        evidence_paths=[f"/uploads/{pothole_img.name}"],
        db_path=db_path,
    )
    add_moderator_update(
        hazard_id=h1,
        moderator_id="mod_alex",
        status="Verified",
        note="Photo evidence verified. Scheduled for asphalt cold-patch crew dispatch.",
        db_path=db_path,
    )

    # 2. Broken Streetlight (In Progress)
    h2 = create_hazard(
        reporter_id=generate_anonymous_reporter_id("seed-citizen-02"),
        hazard_type="Broken Streetlight",
        landmark="Near St. Xavier School Pedestrian Crossing",
        latitude=12.974210,
        longitude=77.601120,
        description="Two consecutive streetlamps stay completely dark after 6:30 PM at the school zebra crossing.",
        evidence_paths=[f"/uploads/{light_img.name}"],
        db_path=db_path,
    )
    add_moderator_update(
        hazard_id=h2,
        moderator_id="mod_priya",
        status="In Progress",
        note="Electrical maintenance team assigned; pole inspection underway.",
        db_path=db_path,
    )

    # 3. Waterlogging (Under Review)
    h3 = create_hazard(
        reporter_id=generate_anonymous_reporter_id("seed-citizen-03"),
        hazard_type="Waterlogging",
        landmark="Underpass Exit beside Central Bus Depot",
        latitude=12.968450,
        longitude=77.589310,
        description="Standing stormwater covers the left lane for 25 meters due to blocked roadside storm drain.",
        evidence_paths=[f"/uploads/{drain_img.name}"],
        db_path=db_path,
    )
    add_moderator_update(
        hazard_id=h3,
        moderator_id="mod_alex",
        status="Under Review",
        note="Forwarded to stormwater engineering unit for culvert clearance check.",
        db_path=db_path,
    )

    # 4. Damaged Traffic Sign (Resolved)
    h4 = create_hazard(
        reporter_id=generate_anonymous_reporter_id("seed-citizen-04"),
        hazard_type="Damaged Traffic Sign",
        landmark="Junction of 4th Cross & Civic Hospital Road",
        latitude=12.978100,
        longitude=77.596800,
        description="One-way directional sign twisted 90 degrees, making turn restrictions unclear to approaching drivers.",
        evidence_paths=[],
        db_path=db_path,
    )
    add_moderator_update(
        hazard_id=h4,
        moderator_id="mod_priya",
        status="Resolved",
        note="Signpost realigned and bracket bolted securely by field crew.",
        db_path=db_path,
    )

    # 5. Open Manhole / Drain (Submitted — awaiting first moderator review)
    create_hazard(
        reporter_id=generate_anonymous_reporter_id("seed-citizen-05"),
        hazard_type="Open Manhole / Drain",
        landmark="Beside Community Pharmacy, Maple Lane",
        latitude=12.966900,
        longitude=77.604200,
        description="Cracked concrete drain slab shifted slightly off its frame near pedestrian walkway.",
        evidence_paths=[],
        db_path=db_path,
    )

    print(f"Seeded 5 hazard records into {db_path} with sample evidence in {upload_dir}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Initialize and seed the Road Safety Reporting Portal database.")
    parser.add_argument("--reset", action="store_true", help="Drop existing SQLite file before seeding.")
    args = parser.parse_args()
    seed_portal(reset=args.reset)
