"""Retrieve real terrain and optical imagery and warp both onto the route footprint."""

import datetime as dt
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling, transform_bounds

DEM_CREDIT = (
    "Terrain produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 "
    "and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS "
    "by the European Union and ESA; all rights reserved."
)
CATALOG = "https://earth-search.aws.element84.com/v1/search"


def dem_tiles(bounds):
    west, south, east, north = bounds
    for lat in range(math.floor(south), math.ceil(north)):
        for lon in range(math.floor(west), math.ceil(east)):
            code = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00"
            tile = f"Copernicus_DSM_COG_10_{code}_DEM"
            yield f"https://copernicus-dem-30m.s3.amazonaws.com/{tile}/{tile}.tif"


def satellite_candidates(bounds, date_range):
    query = dict(
        collections="sentinel-2-c1-l2a",
        bbox=",".join(map(str, bounds)),
        datetime=date_range,
        limit=100,
    )
    url = CATALOG + "?" + urllib.parse.urlencode(query)
    with urllib.request.urlopen(url, timeout=40) as response:
        features = json.load(response)["features"]
    for f in sorted(
        features, key=lambda item: item["properties"].get("eo:cloud_cover", 100)
    ):
        visual = f["assets"].get("visual")
        if visual:
            href = visual["href"].replace(
                "s3://sentinel-cogs/",
                "https://sentinel-cogs.s3.us-west-2.amazonaws.com/",
            )
            yield (
                href,
                f["id"],
                f["properties"]["datetime"],
                f["properties"].get("eo:cloud_cover"),
            )


def warp(source, bounds, crs, size, bands):
    # Grid corners extend half a pixel beyond terrain vertices at the requested bounds.
    west, south, east, north = bounds
    step = (east - west) / (size - 1)
    box = (west - step / 2, south - step / 2, east + step / 2, north + step / 2)
    result = np.full((len(bands), size, size), np.nan, dtype=np.float32)
    with rasterio.open(source) as ds:
        for i, band in enumerate(bands):
            reproject(
                rasterio.band(ds, band),
                result[i],
                dst_crs=crs,
                dst_transform=from_bounds(*box, size, size),
                dst_nodata=np.nan,
                src_nodata=ds.nodata,
                resampling=Resampling.bilinear,
                num_threads=2,
            )
    return result


def retrieve(bounds, crs, args):
    geobox = transform_bounds(crs, "EPSG:4326", *bounds, densify_pts=21)
    records = {
        "extent_wgs84": geobox,
        "retrieved_utc": dt.datetime.now(dt.timezone.utc).date().isoformat(),
    }
    # Use HTTP range requests against COGs. Disable directory listings on object stores.
    with rasterio.Env(
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        GDAL_HTTP_MAX_RETRY="2",
        GDAL_HTTP_TIMEOUT="30",
    ):
        dem = np.full((args.grid, args.grid), np.nan, dtype=np.float32)
        used = []
        for src in args.dem or dem_tiles(geobox):
            tile = warp(str(src), bounds, crs, args.grid, [1])[0]
            valid = np.isfinite(tile)
            dem[valid] = tile[valid]
            if valid.any():
                used.append(Path(src).name)
        if not np.isfinite(dem).all():
            raise ValueError(
                "Incomplete DEM coverage. Supply covering GeoTIFF(s) with --dem."
            )
        records["dem"] = used
        records["dem_credit"] = args.dem_credit if args.dem else DEM_CREDIT
        rgb = np.full((3, args.texture, args.texture), np.nan, dtype=np.float32)
        scenes = []
        if args.rgb:
            candidates = [(str(p), Path(p).name, None, None) for p in args.rgb]
        else:
            candidates = satellite_candidates(geobox, args.dates)
        for src, name, date, clouds in candidates:
            tile = warp(src, bounds, crs, args.texture, [1, 2, 3])
            valid = (
                np.isfinite(tile).all(axis=0)
                & (tile.max(axis=0) > 0)
                & ~np.isfinite(rgb[0])
            )
            if valid.any():
                rgb[:, valid] = tile[:, valid]
                scenes.append(dict(id=name, date=date, scene_cloud_percent=clouds))
            if np.isfinite(rgb).all():
                break
        if not np.isfinite(rgb).all():
            raise ValueError(
                "Incomplete RGB coverage. Change --dates or supply covering 8-bit --rgb GeoTIFF(s)."
            )
        if rgb.min() < 0 or rgb.max() > 255:
            raise ValueError(
                "Supply display-ready 8-bit RGB, or use Sentinel-2 visual imagery."
            )
        records["imagery"] = scenes
        records["imagery_credit"] = (
            args.rgb_credit
            if args.rgb
            else "Contains modified Copernicus Sentinel data ("
            + ", ".join(sorted({s["date"][:4] for s in scenes}))
            + ")"
        )
    return dem, np.moveaxis(rgb.astype("uint8"), 0, -1), records
