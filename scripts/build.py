# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26,<3", "rasterio>=1.4,<2", "pillow>=10,<14", "pillow-heif>=1,<2"]
# ///
"""Build an offline, seekable HyperFrames film from a GPX and aligned rasters."""

import argparse
import datetime as dt
import html
import json
import math
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from PIL import Image
from rasterio.warp import transform
from media import add_media
from rasters import retrieve

ROOT = Path(__file__).resolve().parents[1]


def read_route(path):
    root = ET.parse(path).getroot()
    segments = root.findall(".//{*}trkseg")
    groups = [s.findall("{*}trkpt") for s in segments] or [root.findall(".//{*}rtept")]
    records = []
    for s, seg in enumerate(groups):
        for point in seg:
            ele = point.findtext("{*}ele")
            ts = point.findtext("{*}time")
            when = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None
            if when and when.tzinfo is None:
                raise ValueError("GPX times require UTC offsets")
            records.append(
                (
                    float(point.attrib["lon"]),
                    float(point.attrib["lat"]),
                    float(ele) if ele else np.nan,
                    when.timestamp() if when else np.nan,
                    s,
                )
            )
    if len(records) < 2:
        raise ValueError("GPX requires at least two route or track points")
    geo = np.array(records)
    lon, lat = geo[:, :2].mean(axis=0)
    if max(abs(geo[:, 0] - lon)) > 5 or abs(lat) > 84:
        raise ValueError("Use a regional hike footprint within UTM coverage.")
    crs = f"EPSG:{(32600 if lat >= 0 else 32700) + min(60, math.floor((lon + 180) / 6) + 1)}"
    x, y = transform("EPSG:4326", crs, geo[:, 0], geo[:, 1])
    distances = np.hypot(np.diff(x), np.diff(y))
    distances[np.diff(geo[:, 4]) != 0] = 0
    points = np.column_stack(
        [x, y, geo[:, 2:4], np.r_[0, np.cumsum(distances)], geo[:, 4]]
    )
    if points[-1, 4] < 1:
        raise ValueError("Track has no traversable segments.")
    return points, crs


def main(args):
    dest = args.out.resolve()
    if dest.exists():
        raise ValueError(
            f"Output already exists: {dest}. Choose a new --out directory."
        )
    if (
        not math.isfinite(args.duration)
        or args.duration <= 0
        or not 16 <= args.grid <= 250
        or not 64 <= args.texture <= 8192
    ):
        raise ValueError(
            "Use a positive duration, 16–250 terrain vertices per edge, and 64–8192 texture pixels per edge."
        )
    if bool(args.dem) != bool(args.dem_credit) or bool(args.rgb) != bool(
        args.rgb_credit
    ):
        raise ValueError("Supply a source credit for each custom raster type.")
    points, crs = read_route(args.gpx)
    to_xy = lambda lon, lat: [a[0] for a in transform("EPSG:4326", crs, [lon], [lat])]
    midpoint = (points[:, :2].max(axis=0) + points[:, :2].min(axis=0)) / 2
    side = max(float(np.ptp(points[:, :2], axis=0).max()) * 1.65, 1000)
    west, south = midpoint - side / 2
    east, north = midpoint + side / 2
    if args.demo:
        y, x = np.mgrid[-1 : 1 : complex(args.grid), -1 : 1 : complex(args.grid)]
        dem = 280 + side * (
            0.2 * np.exp(-((x + 0.12) ** 2 * 3 + (y - 0.05) ** 2 * 2))
            + 0.05 * np.sin(4 * x + 2 * y)
        )
        light = np.clip(0.6 + 4 * np.gradient(dem / side)[0] * args.grid / 16, 0, 1)
        tex = (np.dstack([90 + 75 * light, 110 + 62 * light, 88 + 45 * light])).astype(
            "uint8"
        )
        sources = dict(
            dem_credit="Synthetic terrain",
            imagery_credit="Illustrative surface",
            imagery=[],
            dem=[],
        )
    else:
        dem, tex, sources = retrieve((west, south, east, north), crs, args)

    def elevation(x, y):
        col = np.clip((x - west) / side * (args.grid - 1), 0, args.grid - 1)
        row = np.clip((north - y) / side * (args.grid - 1), 0, args.grid - 1)
        i = int(col)
        j = int(row)
        fx = col - i
        fy = row - j
        i2 = min(i + 1, args.grid - 1)
        j2 = min(j + 1, args.grid - 1)
        return float(
            (1 - fy) * ((1 - fx) * dem[j, i] + fx * dem[j, i2])
            + fy * ((1 - fx) * dem[j2, i] + fx * dem[j2, i2])
        )

    pois = []
    if args.pois:
        for poi in json.loads(args.pois.read_text()):
            x, y = to_xy(float(poi["lon"]), float(poi["lat"]))
            if not west <= x <= east or not south <= y <= north:
                raise ValueError(f"POI outside the terrain bounds: {poi['name']}")
            mesh = json.loads((args.pois.parent / poi["model"]).read_text())
            scale = float(poi.get("scale", 1))
            yaw = math.radians(float(poi.get("heading", 0)))
            xyz = np.array(mesh["vertices"], dtype=float)
            if (
                xyz.ndim != 2
                or xyz.shape[1] != 3
                or len(xyz) % 3
                or scale <= 0
                or len(mesh["colors"]) != len(xyz)
            ):
                raise ValueError("Invalid Blender POI mesh or scale")
            xyz *= scale
            # Heading is clockwise from north, around the local positive Z axis.
            xyz[:, :2] = xyz[:, :2] @ np.array(
                [[math.cos(yaw), -math.sin(yaw)], [math.sin(yaw), math.cos(yaw)]]
            )
            xyz += np.array([x - midpoint[0], y - midpoint[1], elevation(x, y)])
            pois.append(
                dict(
                    name=poi["name"],
                    pos=np.round(xyz, 2).tolist(),
                    color=mesh["colors"],
                )
            )
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="hike-build-") as temp:
        project = Path(temp) / "film"
        assets = project / "assets"
        assets.mkdir(parents=True)
        Image.fromarray(tex).save(assets / "surface.jpg", quality=92)
        track = []
        for x, y, alt, ts, dist, seg in points:
            z = elevation(x, y)
            track.append(
                [
                    round(x - midpoint[0], 2),
                    round(y - midpoint[1], 2),
                    round(z, 2),
                    round(alt if np.isfinite(alt) else z, 1),
                    round(dist, 2),
                    int(seg),
                ]
            )
        clips, pauses = add_media(args.highlights, points, to_xy, assets, args.duration)
        if args.music:
            meta = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-select_streams",
                        "a:0",
                        "-show_entries",
                        "stream=codec_name,duration",
                        "-of",
                        "json",
                        str(args.music),
                    ]
                )
            )
            stream = meta["streams"][0]
            if float(stream.get("duration", 0)) + 0.05 < args.duration:
                raise ValueError(
                    "Master the score to match the requested film duration first."
                )
            if stream["codec_name"] == "aac" and args.music.suffix.lower() == ".m4a":
                shutil.copyfile(args.music, assets / "score.m4a")
            else:
                subprocess.run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-i",
                        str(args.music),
                        "-t",
                        str(args.duration),
                        "-map",
                        "0:a:0",
                        "-map_metadata",
                        "-1",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "256k",
                        str(assets / "score.m4a"),
                    ],
                    check=True,
                )
            clips += f'<audio id="score" class="clip" data-start="0" data-duration="{args.duration}" data-track-index="4" src="assets/score.m4a"></audio>'
        gsap = args.gsap or ROOT / "node_modules/gsap/dist/gsap.min.js"
        if not gsap.is_file():
            raise ValueError(
                "Run npm install in the kit, or supply --gsap PATH/gsap.min.js."
            )
        shutil.copyfile(gsap, assets / "gsap.min.js")
        shutil.copyfile(ROOT / "template/map.js", assets / "map.js")
        data = dict(
            n=args.grid,
            side=side,
            h=np.round(dem, 1).ravel().tolist(),
            track=track,
            pois=pois,
            duration=args.duration,
            title=args.title,
            pauses=pauses,
            credit=sources["imagery_credit"] + "  ·  " + sources["dem_credit"],
        )
        (assets / "scene.js").write_text(
            "window.HIKE="
            + json.dumps(data, allow_nan=False, separators=(",", ":"))
            + ";"
        )
        (project / "sources.json").write_text(json.dumps(sources, indent=2))
        page = (
            (ROOT / "template/index.html")
            .read_text()
            .replace("__DURATION__", str(args.duration))
            .replace("__TITLE__", html.escape(args.title))
            .replace("<!-- HIGHLIGHTS -->", clips)
        )
        (project / "index.html").write_text(page)
        project.rename(dest)
    print(
        f"Built {dest} ({len(track)} points, {len(pois)} landmarks, {len(pauses)} highlights)."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("gpx", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--title", default="Mountain hike")
    p.add_argument("--duration", type=float, default=60)
    p.add_argument(
        "--demo",
        action="store_true",
        help="Use an explicitly synthetic surface, offline.",
    )
    p.add_argument("--dates", default="2024-06-01T00:00:00Z/2025-09-30T23:59:59Z")
    p.add_argument("--grid", type=int, default=180)
    p.add_argument("--texture", type=int, default=2048)
    p.add_argument("--dem", type=Path, action="append")
    p.add_argument("--dem-credit")
    p.add_argument("--rgb", type=Path, action="append")
    p.add_argument("--rgb-credit")
    p.add_argument(
        "--music", type=Path, help="Mastered soundtrack at least as long as the film"
    )
    p.add_argument("--highlights", type=Path)
    p.add_argument("--pois", type=Path)
    p.add_argument("--gsap", type=Path)
    main(p.parse_args())
