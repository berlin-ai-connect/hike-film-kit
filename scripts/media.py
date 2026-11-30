"""Match selected highlights to ordered track samples and prepare compact browser assets."""

import datetime as dt
import html
import json
import math
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps


def add_media(manifest, points, to_xy, output, duration):
    if not manifest:
        return "", []
    rows = json.loads(manifest.read_text())
    if not isinstance(rows, list):
        raise ValueError("Highlights must be a JSON array")
    matched = []
    for row in rows:
        path = (manifest.parent / row["file"]).resolve()
        if not path.is_file():
            raise ValueError(f"Missing highlight {path.name}")
        xy = None
        if "lat" in row and "lon" in row:
            x, y = to_xy(float(row["lon"]), float(row["lat"]))
            xy = np.hypot(points[:, 0] - x, points[:, 1] - y)
        if row.get("captured"):
            instant = dt.datetime.fromisoformat(row["captured"].replace("Z", "+00:00"))
            if instant.tzinfo is None:
                raise ValueError(f"Include UTC offset in captured for {path.name}")
            candidates = np.isfinite(points[:, 3])
            if not candidates.any():
                raise ValueError("A capture time needs timestamped GPX samples")
            err = np.abs(points[:, 3] - instant.timestamp())
            candidates &= err <= float(row.get("time_tolerance_s", 180))
            if xy is not None:
                candidates &= xy <= float(row.get("gps_tolerance_m", 250))
            if not candidates.any():
                raise ValueError(
                    f"No track sample matches time/location of {path.name}"
                )
            idx = int(np.where(candidates, err, np.inf).argmin())
        elif xy is not None:
            idx = int(xy.argmin())
            if xy[idx] > float(row.get("gps_tolerance_m", 250)):
                raise ValueError(f"{path.name} is outside the route tolerance")
        else:
            raise ValueError(f"Provide captured or lat/lon for {path.name}")
        matched.append((idx, row, path))
    matched.sort(key=lambda item: item[0])
    seconds = [float(row.get("seconds", 3.5)) for _, row, _ in matched]
    if (
        any(not math.isfinite(s) or s <= 0 for s in seconds)
        or sum(seconds) >= duration - 2
    ):
        raise ValueError(
            "Choose positive highlight durations and allow at least two seconds for route motion."
        )
    moving = duration - sum(seconds)
    held = 0
    clips = []
    pauses = []
    for i, ((idx, row, path), length) in enumerate(zip(matched, seconds)):
        fraction = points[idx, 4] / points[-1, 4]
        at = moving * fraction + held
        caption = html.escape(str(row.get("caption", path.stem)))
        attrs = f'class="clip shot" id="shot-{i}" data-start="{at:.6f}" data-duration="{length:.6f}" data-track-index="2"'
        if path.suffix.lower() in {".mov", ".mp4", ".m4v", ".webm"}:
            dest = f"highlight-{i}.mp4"
            meta = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "format=duration",
                        "-of",
                        "json",
                        str(path),
                    ]
                )
            )
            offset = float(row.get("offset", 0))
            if offset < 0 or offset + length > float(meta["format"]["duration"]) + 0.03:
                raise ValueError(f"Video excerpt exceeds {path.name}")
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-ss",
                    str(offset),
                    "-i",
                    str(path),
                    "-t",
                    str(length),
                    "-an",
                    "-vf",
                    "scale=1280:900:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
                    "-map_metadata",
                    "-1",
                    "-c:v",
                    "libx264",
                    "-crf",
                    "22",
                    "-pix_fmt",
                    "yuv420p",
                    "-movflags",
                    "+faststart",
                    str(output / dest),
                ],
                check=True,
            )
            clips.append(
                f'<video {attrs} src="assets/{dest}" muted playsinline></video>'
            )
        else:
            dest = f"highlight-{i}.jpg"
            from pillow_heif import register_heif_opener

            register_heif_opener()
            with Image.open(path) as original:
                im = ImageOps.exif_transpose(original).convert("RGB")
                im.thumbnail((1400, 1200))
                im.save(output / dest, quality=89)
            clips.append(f'<img {attrs} src="assets/{dest}" alt="{caption}">')
        clips.append(
            f'<div class="clip caption" id="caption-{i}" data-track-index="3" data-start="{at:.6f}" data-duration="{length:.6f}">{caption}</div>'
        )
        pauses.append([at, length, float(fraction)])
        held += length
    return "\n".join(clips), pauses
