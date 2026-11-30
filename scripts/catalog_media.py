# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=10,<14","pillow-heif>=1,<2"]
# ///
"""Write a private capture inventory and numbered photo/video contact sheets."""
import argparse
from datetime import datetime
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageOps
from pillow_heif import register_heif_opener

VIDEOS = {".mov", ".mp4", ".m4v", ".webm"}
PHOTOS = {".jpeg", ".jpg", ".png", ".heic", ".heif", ".webp"}


def photo(path, row, zone):
    with Image.open(path) as im:
        exif = im.getexif()
        camera = exif.get_ifd(34665)
        stamp = camera.get(36867)
        if stamp:
            stamp = datetime.strptime(stamp, "%Y:%m:%d %H:%M:%S")
            offset = camera.get(36881)
            if offset:
                row["captured"] = datetime.fromisoformat(stamp.isoformat()+offset).isoformat()
            elif zone:
                row.update(captured=stamp.replace(tzinfo=zone).isoformat(), time_source="supplied timezone")
            else:
                row["camera_local_time"] = stamp.isoformat()
        gps = exif.get_ifd(34853)
        if all(key in gps for key in (1, 2, 3, 4)):
            def decimal(values, ref):
                sign = -1 if str(ref).strip("b'") in ("S", "W") else 1
                d, m, s = map(float, values)
                return round(sign * (d + m/60 + s/3600), 7)
            row.update(lat=decimal(gps[2], gps[1]), lon=decimal(gps[4], gps[3]))
        im = ImageOps.exif_transpose(im)
        im.thumbnail((225, 159), Image.Resampling.LANCZOS)
        return im.convert("RGB")


def video(path, row):
    ffprobe = ["ffprobe", "-v", "error", "-show_format", "-of", "json", str(path)]
    meta = json.loads(subprocess.check_output(ffprobe))["format"]
    tags = meta.get("tags", {})
    seconds = float(meta["duration"])
    row["clip_duration"] = seconds
    stamp = tags.get("com.apple.quicktime.creationdate") or tags.get("creation_time")
    if stamp:
        parsed = datetime.fromisoformat(stamp.replace("Z","+00:00"))
        row["captured" if parsed.tzinfo else "camera_local_time"] = parsed.isoformat()
    pos = tags.get("com.apple.quicktime.location.ISO6709") or tags.get("location", "")
    match = re.match(r"^([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)", pos)
    if match:
        row["lat"], row["lon"] = map(float, match.groups())
    frame = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(seconds*.32), "-i", str(path),
            "-map", "0:v:0", "-frames:v", "1", "-vf", "scale=225:159:force_original_aspect_ratio=decrease",
            "-f", "image2pipe", "-c:v", "mjpeg", "pipe:1"])
    with Image.open(BytesIO(frame)) as im:
        return im.convert("RGB")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folders", nargs="+", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--timezone", help="IANA capture timezone for camera clocks lacking offsets")
    args = p.parse_args()
    if not all(folder.is_dir() for folder in args.folders):
        p.error("Each input must be a media directory.")
    files = sorted({f.resolve() for folder in args.folders for f in folder.rglob("*")
                    if f.is_file() and f.suffix.lower() in VIDEOS | PHOTOS})
    if not files:
        p.error("No supported media files found.")
    if args.out.exists():
        p.error("Choose a new inventory output directory.")
    zone = ZoneInfo(args.timezone) if args.timezone else None
    register_heif_opener()
    args.out.mkdir(parents=True)
    rows = []
    for i, path in enumerate(files):
        kind = "video" if path.suffix.lower() in VIDEOS else "photo"
        row = {"id": f"M{i+1:04}", "file": os.path.relpath(path, args.out), "type": kind}
        slot = i % 24
        if slot == 0:
            sheet = Image.new("RGB", (930, 190*((min(24,len(files)-i)+3)//4)), "#16262c")
        x, y = (slot%4)*232, (slot//4)*190
        try:
            thumb = video(path,row) if kind=="video" else photo(path,row,zone)
            sheet.paste(thumb, (x+(232-thumb.width)//2,y+(159-thumb.height)//2))
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            row["review_error"] = str(error)
        ImageDraw.Draw(sheet).text((x+5, y+164),f'{row["id"]}   {kind.upper()}',fill="white")
        if slot == 23 or i+1 == len(files):
            sheet.save(args.out/f"sheet-{i//24+1:03}.jpg", quality=87)
        rows.append(row)
    (args.out/"inventory.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False))
    print(f"{len(rows)} media files, {sum('lat' in r for r in rows)} GPS, "
          f"{sum('captured' in r for r in rows)} offset-aware times, "
          f"{sum('review_error' in r for r in rows)} review errors.")

if __name__ == "__main__":
    main()
