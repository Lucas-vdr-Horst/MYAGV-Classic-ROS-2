"""Capture a PNG from the robot's OV5647 sensor without the ISP."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image


WIDTH = 640
HEIGHT = 480


def _media_devices() -> list[Path]:
    return sorted(Path("/dev").glob("media*"))


def run_command(*args: str) -> str:
    result = subprocess.run(
        args, check=True, stdout=subprocess.PIPE, text=True, timeout=15
    )
    return result.stdout.strip()


def resolve_media_device(media: str, sensor: str) -> str:
    if media != "auto":
        return media

    candidates = _media_devices()
    if not candidates:
        raise FileNotFoundError("No media devices found under /dev")

    failures = []
    for candidate in candidates:
        for entity in (sensor, "unicam-image"):
            result = subprocess.run(
                ["media-ctl", "-d", str(candidate), "-e", entity],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=15,
            )
            device = result.stdout.strip()
            if result.returncode != 0 or not device.startswith("/dev/"):
                detail = result.stderr.strip() or device or "no device path returned"
                failures.append(f"{candidate} ({entity}): {detail}")
                break
        else:
            return str(candidate)

    details = "; ".join(failures)
    raise ValueError(
        f"Could not find a media device containing sensor {sensor!r} and "
        f"entity 'unicam-image'. Checked {', '.join(map(str, candidates))}: "
        f"{details}"
    )


def process_frame(data: bytes) -> Image.Image:
    expected_size = WIDTH * HEIGHT * 2
    if len(data) != expected_size:
        raise ValueError(f"Expected {expected_size} raw bytes, received {len(data)}")

    raw = np.frombuffer(data, dtype="<u2").reshape(HEIGHT, WIDTH)
    if raw.max() > 1023:
        raise ValueError("Sensor frame is not unpacked 10-bit Bayer data")
    black, white = np.percentile(raw, (1, 99.5))
    if white <= black:
        raise ValueError("Sensor frame has no usable brightness variation")
    linear = np.clip((raw.astype(np.float32) - black) / (white - black), 0, 1)
    bayer = (np.power(linear, 1 / 2.2) * 255).astype(np.uint8)
    # OpenCV's Bayer conversion names use the opposite corner of the 2x2 tile.
    return Image.fromarray(cv2.cvtColor(bayer, cv2.COLOR_BayerGB2BGR))


def configure_camera(media: str, sensor: str, exposure: int, gain: int) -> str:
    media = resolve_media_device(media, sensor)
    sensor_device = run_command("media-ctl", "-d", media, "-e", sensor)
    video_device = run_command("media-ctl", "-d", media, "-e", "unicam-image")
    if not sensor_device.startswith("/dev/") or not video_device.startswith("/dev/"):
        raise ValueError("media-ctl did not return valid sensor and video device paths")

    run_command(
        "media-ctl",
        "-d",
        media,
        "--set-v4l2",
        f'"{sensor}":0 [fmt:SGBRG10_1X10/{WIDTH}x{HEIGHT}]',
    )
    run_command(
        "v4l2-ctl",
        "-d",
        sensor_device,
        f"--set-ctrl=auto_exposure=1,exposure={exposure},analogue_gain={gain}",
    )
    video_format = run_command(
        "v4l2-ctl",
        "-d",
        video_device,
        f"--set-fmt-video=width={WIDTH},height={HEIGHT},pixelformat=GB10",
        "--get-fmt-video",
    )
    if not (
        re.search(r"Width/Height\s*:\s*640/480\b", video_format)
        and re.search(r"Pixel Format\s*:\s*'GB10'", video_format)
        and re.search(r"Bytes per Line\s*:\s*1280\b", video_format)
    ):
        raise ValueError(f"Unexpected video format:\n{video_format}")
    return video_device


def capture(output: Path, media: str, sensor: str, exposure: int, gain: int) -> None:
    video_device = configure_camera(media, sensor, exposure, gain)
    with tempfile.TemporaryDirectory(prefix="aibot-camera-") as directory:
        raw_file = Path(directory) / "frame.raw"
        run_command(
            "v4l2-ctl",
            "-d",
            video_device,
            "--stream-mmap=3",
            "--stream-skip=5",
            "--stream-count=1",
            f"--stream-to={raw_file}",
        )
        image = process_frame(raw_file.read_bytes())
        with output.open("xb") as file:
            image.save(file, format="PNG")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="output PNG path (must not already exist)")
    parser.add_argument("--media", default="auto", help="Unicam media device or 'auto'")
    parser.add_argument("--sensor", default="ov5647 10-0036", help="OV5647 media entity")
    parser.add_argument("--exposure", type=int, default=800, help="manual sensor exposure")
    parser.add_argument("--gain", type=int, default=64, help="manual analogue gain")
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"output already exists: {args.output}")
    try:
        capture(args.output, args.media, args.sensor, args.exposure, args.gain)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Camera capture failed: {error}", file=sys.stderr)
        return 1
    print(f"Saved {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
