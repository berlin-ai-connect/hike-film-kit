"""Master a generated instrumental to a film's exact timeline length."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile


def probe_audio(path):
    data = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=duration,sample_rate:format=duration",
        "-of", "json", str(path),
    ], text=True)
    streams = json.loads(data)
    if not streams["streams"]:
        raise ValueError(f"Missing audio stream in {path}")
    stream = streams["streams"][0]
    return float(stream.get("duration") or streams["format"]["duration"]), int(stream["sample_rate"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("take", type=Path, help="Instrumental WAV or other audio file")
    parser.add_argument("output", type=Path, help="Destination .m4a file")
    parser.add_argument("--duration", type=float, required=True, help="Picture duration in seconds")
    args = parser.parse_args()
    seconds = args.duration
    if not math.isfinite(seconds) or seconds <= 0:
        parser.error("--duration must be a positive, finite number")
    if args.output.suffix.lower() != ".m4a" or args.output.resolve() == args.take.resolve():
        parser.error("Choose a separate .m4a output")
    source_duration, _ = probe_audio(args.take)
    tempo = source_duration / seconds
    if not 0.90 <= tempo <= 1.10:
        parser.error("Generate or edit a take close to the film length (within 10%) before mastering.")
    intro = min(1.6, seconds / 5)
    outro = min(4.5, seconds / 3)
    envelope = (f"atempo={tempo:.10f},apad,atrim=duration={seconds},"
                f"afade=t=in:d={intro},afade=t=out:st={seconds-outro}:d={outro}")
    loudnorm = "loudnorm=I=-17:TP=-1.5:LRA=11"
    ffmpeg = ["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-i", str(args.take), "-map", "0:a:0"]
    analysis = subprocess.run(ffmpeg + ["-af", f"{envelope},{loudnorm}:print_format=json",
                                        "-f", "null", "-"], capture_output=True, text=True, check=True)
    stats = json.loads(re.findall(r'\{[^{}]*\}', analysis.stderr)[-1])
    mapping = {"measured_I": "input_i", "measured_TP": "input_tp", "measured_LRA": "input_lra",
               "measured_thresh": "input_thresh", "offset": "target_offset"}
    if not all(math.isfinite(float(stats[k])) for k in mapping.values()):
        parser.error("This take has insufficient measurable audio for loudness mastering.")
    measured = ":".join(f"{key}={stats[field]}" for key, field in mapping.items())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        staged = Path(tmp) / "score.m4a"
        subprocess.run(ffmpeg + ["-loglevel", "error", "-af", f"{envelope},{loudnorm}:{measured}:linear=true",
                                 "-map_metadata", "-1", "-ar", "48000", "-ac", "2", "-c:a", "aac",
                                 "-b:a", "256k", "-movflags", "+faststart", str(staged)], check=True)
        length, rate = probe_audio(staged)
        if abs(length - seconds) > 0.1 or rate != 48000:
            raise ValueError(f"Unexpected mastered file: {length}s at {rate} Hz")
        staged.replace(args.output)
    print(f"{args.output} ({length:.3f}s, stereo AAC)")

if __name__ == "__main__":
    main()
