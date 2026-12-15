#!/usr/bin/env python3
"""FFmpeg assembly helper for the AI Documentary Studio pipeline (stdlib only).

Assembles visual assets (04_media/) with voiceover/audio (05_audio/) into a
single distribution MP4 under 08_exports/. Supports --dry-run to validate
inputs and print the exact ffmpeg command(s) without executing them.

All media discovery is read-only: this script never writes into 04_media/
or 05_audio/. It only reads manifests/assets and writes the final export.
"""
from __future__ import annotations

import argparse
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Default export specification
# ---------------------------------------------------------------------------
DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080
DEFAULT_FPS = 30
DEFAULT_VCODEC = "libx264"
DEFAULT_ACODEC = "aac"
DEFAULT_ABR = "192k"
DEFAULT_PIXFMT = "yuv420p"
DEFAULT_CRF = "18"
STILL_DURATION_SEC = 5.0  # default per still image when no duration is known
LOUDNORM = "loudnorm=I=-16:TP=-1.5:LRA=11"

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}
AUDIO_EXTENSIONS = {".wav", ".mp3", ".aac", ".flac", ".ogg", ".m4a"}
SUBTITLE_EXTENSIONS = {".srt"}


class AssemblyError(Exception):
    """Fatal assembly error with a clear, actionable message."""


def fail(message: str) -> None:
    print(f"assemble_video: ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def warn(message: str) -> None:
    print(f"assemble_video: WARN: {message}", file=sys.stderr)


def check_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        fail(f"Required binary '{name}' not found on PATH. Install ffmpeg/ffprobe.")
    return path


def ffprobe_duration(ffprobe: str, path: Path) -> float | None:
    """Return duration in seconds for a media file, or None if unknown."""
    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "csv=p=0",
                str(path),
            ],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=20,
        )
        out = result.stdout.strip()
        if not out:
            return None
        return float(out)
    except Exception:
        return None


def ffprobe_stream_info(ffprobe: str, path: Path) -> dict:
    """Return width/height/duration for the first video stream, if any."""
    info = {"width": None, "height": None, "duration": None, "has_video": False, "has_audio": False}
    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height",
                "-of", "csv=p=0",
                str(path),
            ],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=20,
        )
        parts = result.stdout.strip().split(",")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            info["width"] = int(parts[0])
            info["height"] = int(parts[1])
            info["has_video"] = True
    except Exception:
        pass
    dur = ffprobe_duration(ffprobe, path)
    if dur is not None:
        info["duration"] = dur
    # audio presence
    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v", "error",
                "-select_streams", "a:0",
                "-show_entries", "stream=codec_type",
                "-of", "csv=p=0",
                str(path),
            ],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=20,
        )
        if "audio" in result.stdout:
            info["has_audio"] = True
    except Exception:
        pass
    return info


def read_media_manifest(project: Path) -> list[dict]:
    """Read 04_media/media_manifest.csv if it exists and has data rows.

    Returns a list of dicts with keys: asset_type, file_path (absolute Path).
    """
    manifest = project / "04_media" / "media_manifest.csv"
    entries: list[dict] = []
    if not manifest.is_file():
        return entries
    try:
        with manifest.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rel = (row.get("file_path") or "").strip()
                if not rel:
                    continue
                p = Path(rel)
                if not p.is_absolute():
                    p = project / p
                if not p.is_file():
                    continue
                asset_type = (row.get("asset_type") or "").strip().lower()
                if asset_type not in {"image", "video"}:
                    # guess by extension
                    ext = p.suffix.lower()
                    if ext in IMAGE_EXTENSIONS:
                        asset_type = "image"
                    elif ext in VIDEO_EXTENSIONS:
                        asset_type = "video"
                    else:
                        continue
                entries.append({"asset_type": asset_type, "file_path": p})
    except Exception as exc:
        warn(f"Could not read media_manifest.csv: {exc}")
    return entries


def discover_media_files(project: Path) -> list[dict]:
    """Discover media in 04_media/ when the manifest is empty or missing.

    Falls back to sorted files under 04_media/videos/ and 04_media/images/.
    """
    entries: list[dict] = []
    for subdir, asset_type in (("videos", "video"), ("images", "image")):
        folder = project / "04_media" / subdir
        if not folder.is_dir():
            continue
        for p in sorted(folder.iterdir()):
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            if asset_type == "video" and ext in VIDEO_EXTENSIONS:
                entries.append({"asset_type": "video", "file_path": p})
            elif asset_type == "image" and ext in IMAGE_EXTENSIONS:
                entries.append({"asset_type": "image", "file_path": p})
    return entries


def collect_visual_inputs(project: Path) -> list[dict]:
    """Return ordered list of visual inputs ({asset_type, file_path})."""
    entries = read_media_manifest(project)
    if entries:
        return entries
    return discover_media_files(project)


def collect_audio_inputs(project: Path) -> list[dict]:
    """Return ordered list of audio inputs ({role, file_path}).

    Reads 05_audio/voiceover_manifest.csv (role=voice) and falls back to
    sorted files in 05_audio/voiceover/. Then 05_audio/music_sfx/ (role=music).
    """
    entries: list[dict] = []
    manifest = project / "05_audio" / "voiceover_manifest.csv"
    if manifest.is_file():
        try:
            with manifest.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    rel = (row.get("file_path") or "").strip()
                    if not rel:
                        continue
                    p = Path(rel)
                    if not p.is_absolute():
                        p = project / p
                    if p.is_file():
                        entries.append({"role": "voice", "file_path": p})
        except Exception as exc:
            warn(f"Could not read voiceover_manifest.csv: {exc}")
    # Fall back to folder scan when the manifest is missing or empty.
    if not entries:
        vfolder = project / "05_audio" / "voiceover"
        if vfolder.is_dir():
            for p in sorted(vfolder.iterdir()):
                if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS:
                    entries.append({"role": "voice", "file_path": p})
    mfolder = project / "05_audio" / "music_sfx"
    if mfolder.is_dir():
        for p in sorted(mfolder.iterdir()):
            if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS:
                entries.append({"role": "music", "file_path": p})
    return entries


def find_subtitle(project: Path, srt_path: str | None) -> Path | None:
    """Locate an SRT subtitle file for burn-in."""
    if srt_path:
        p = Path(srt_path)
        if not p.is_absolute():
            p = project / p
        if p.is_file():
            return p
        fail(f"--srt-path file not found: {p}")
    # default: 06_subtitles/hindi_subtitles.srt
    default = project / "06_subtitles" / "hindi_subtitles.srt"
    if default.is_file():
        return default
    # any .srt under 06_subtitles
    sdir = project / "06_subtitles"
    if sdir.is_dir():
        for p in sorted(sdir.iterdir()):
            if p.is_file() and p.suffix.lower() in SUBTITLE_EXTENSIONS:
                return p
    return None


def build_ffmpeg_command(
    ffmpeg: str,
    ffprobe: str,
    visual_inputs: list[dict],
    audio_inputs: list[dict],
    output: Path,
    burn_subtitle: Path | None,
    normalize_audio: bool,
    dry_run: bool,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    fps: int = DEFAULT_FPS,
) -> list[str]:
    """Build the ffmpeg command line as a list of argv strings."""
    if not visual_inputs:
        fail("No visual inputs found in 04_media/ (media_manifest.csv or videos/images folders).")
    if not audio_inputs:
        fail("No audio inputs found in 05_audio/ (voiceover_manifest.csv or voiceover/music_sfx folders).")

    args: list[str] = [ffmpeg, "-y"]
    # inputs
    for inp in visual_inputs + audio_inputs:
        args.extend(["-i", str(inp["file_path"])])

    filter_parts: list[str] = []
    labels: list[str] = []
    # video filter chain per input
    for idx, inp in enumerate(visual_inputs):
        vlabel = f"v{idx}"
        is_image = inp["asset_type"] == "image"
        duration = STILL_DURATION_SEC if is_image else None
        # probe duration for video (images have none)
        if not is_image:
            dur = ffprobe_duration(ffprobe, inp["file_path"])
            if dur is not None:
                duration = dur
        if duration is None:
            duration = STILL_DURATION_SEC
        # scale + pad + fps + format; for images also loop to fill duration
        if is_image:
            vf = (
                f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
                f"loop=loop=-1:size=1:start=0,trim=duration={duration},setpts=PTS-STARTPTS,fps={fps},format={DEFAULT_PIXFMT}[{vlabel}];"
            )
        else:
            vf = (
                f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
                f"fps={fps},format={DEFAULT_PIXFMT}[{vlabel}];"
            )
        filter_parts.append(vf)
        labels.append(vlabel)

    # concat all video
    concat_label = "vconcat"
    filter_parts.append(
        f"{''.join(f'[{l}]' for l in labels)}concat=n={len(labels)}:v=1:a=0[{concat_label}];"
    )

    # audio filter chain
    audio_labels = []
    for idx, inp in enumerate(audio_inputs):
        alabel = f"a{idx}"
        af = f"[{len(visual_inputs)+idx}:a]aformat=channel_layouts=stereo:sample_rates=48000[{alabel}];"
        filter_parts.append(af)
        audio_labels.append(alabel)

    # loudnorm + amix
    if normalize_audio:
        # apply loudnorm to each, then mix
        norm_labels = []
        for idx, alabel in enumerate(audio_labels):
            nlabel = f"an{idx}"
            filter_parts.append(
                f"[{alabel}]{LOUDNORM}[{nlabel}];"
            )
            norm_labels.append(nlabel)
        mix_input = "".join(f"[{nl}]" for nl in norm_labels)
        filter_parts.append(
            f"{mix_input}amix=inputs={len(norm_labels)}:duration=longest[aout];"
        )
    else:
        mix_input = "".join(f"[{al}]" for al in audio_labels)
        filter_parts.append(f"{mix_input}amix=inputs={len(audio_labels)}:duration=longest[aout];")

    # optional subtitles burn-in
    if burn_subtitle is not None:
        # escape path for filter: single quotes, escape single quotes inside
        srt_escaped = str(burn_subtitle).replace("'", "'\\''")
        filter_parts.append(
            f"[{concat_label}]subtitles='{srt_escaped}'[vout];"
        )
        video_label = "vout"
    else:
        video_label = concat_label

    filter_complex = "".join(filter_parts)
    # strip trailing semicolon for cleanliness (ffmpeg tolerates it)
    filter_complex = filter_complex.rstrip(";")

    args.extend(["-filter_complex", filter_complex])
    args.extend(["-map", f"[{video_label}]", "-map", "[aout]"])
    args.extend(["-c:v", DEFAULT_VCODEC, "-crf", DEFAULT_CRF, "-pix_fmt", DEFAULT_PIXFMT])
    args.extend(["-r", str(fps), "-s", f"{width}x{height}"])
    args.extend(["-c:a", DEFAULT_ACODEC, "-b:a", DEFAULT_ABR, "-ar", "48000", "-ac", "2"])
    args.extend(["-movflags", "+faststart", "-shortest"])
    args.append(str(output))
    return args


def run_ffprobe_verify(ffprobe: str, output: Path) -> dict:
    """Verify the output file with ffprobe; return stream info."""
    return ffprobe_stream_info(ffprobe, output)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Assemble a documentary MP4 from 04_media/ and 05_audio/ using ffmpeg (stdlib only)."
    )
    parser.add_argument("--project-dir", required=True, help="Path to the documentary project folder.")
    parser.add_argument("--burn-subtitles", action="store_true", help="Burn SRT subtitles from 06_subtitles/ (or --srt-path).")
    parser.add_argument("--srt-path", default=None, help="Override subtitle SRT path (used with --burn-subtitles).")
    parser.add_argument(
        "--normalize-audio",
        dest="normalize_audio",
        action="store_true",
        default=True,
        help="Apply EBU R128 loudness normalization (default: enabled).",
    )
    parser.add_argument(
        "--no-normalize-audio",
        dest="normalize_audio",
        action="store_false",
        help="Disable loudness normalization.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate inputs and print the ffmpeg command without executing.")
    parser.add_argument("--output", default=None, help="Output MP4 path (default: <project-dir>/08_exports/final.mp4).")
    args = parser.parse_args()

    ffmpeg = check_binary("ffmpeg")
    ffprobe = check_binary("ffprobe")

    project = Path(args.project_dir).expanduser().resolve()
    if not project.is_dir():
        fail(f"Project directory not found: {project}")

    output = Path(args.output).expanduser().resolve() if args.output else project / "08_exports" / "final.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)

    visual_inputs = collect_visual_inputs(project)
    audio_inputs = collect_audio_inputs(project)

    subtitle_path: Path | None = None
    if args.burn_subtitles:
        subtitle_path = find_subtitle(project, args.srt_path)
        if subtitle_path is None:
            fail("--burn-subtitles requested but no SRT found in 06_subtitles/ and --srt-path not given.")

    # Fail fast on missing required inputs with actionable messages.
    missing_visual = [i for i in visual_inputs if not i["file_path"].is_file()]
    missing_audio = [i for i in audio_inputs if not i["file_path"].is_file()]
    if missing_visual:
        fail("Missing visual asset file(s): " + ", ".join(str(i["file_path"]) for i in missing_visual))
    if missing_audio:
        fail("Missing audio asset file(s): " + ", ".join(str(i["file_path"]) for i in missing_audio))

    cmd = build_ffmpeg_command(
        ffmpeg=ffmpeg,
        ffprobe=ffprobe,
        visual_inputs=visual_inputs,
        audio_inputs=audio_inputs,
        output=output,
        burn_subtitle=subtitle_path,
        normalize_audio=args.normalize_audio,
        dry_run=args.dry_run,
    )

    print(f"Project: {project}")
    print(f"Output:  {output}")
    print(f"Visual inputs: {len(visual_inputs)} | Audio inputs: {len(audio_inputs)}")
    if subtitle_path:
        print(f"Subtitles: {subtitle_path}")
    print(f"Normalize audio: {args.normalize_audio}")
    print(f"Dry run: {args.dry_run}")

    if args.dry_run:
        print("ffmpeg command (dry-run, not executed):")
        print("  " + " ".join(cmd))
        print("Dry-run complete: inputs validated, command printed above.")
        return 0

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        fail("ffmpeg timed out after 300 seconds.")
    except FileNotFoundError:
        fail("ffmpeg executable disappeared during run (unexpected).")

    if result.returncode != 0:
        tail = (result.stderr or "")[-2000:]
        fail(f"ffmpeg failed (exit {result.returncode}). Last stderr:\\n{tail}")

    info = run_ffprobe_verify(ffprobe, output)
    if not info.get("has_video"):
        fail(f"Output produced but no video stream found: {output}")
    if not info.get("has_audio"):
        fail(f"Output produced but no audio stream found: {output}")

    size = output.stat().st_size if output.is_file() else 0
    print(f"Assembled: {output} ({size} bytes), video={info.get('width')}x{info.get('height')}, "
          f"duration={info.get('duration')}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
