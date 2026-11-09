import subprocess

import numpy as np
import pytest

from aibot_camera import capture_photo


def bayer_frame() -> bytes:
    raw = np.empty((480, 640), dtype="<u2")
    raw[0::2, 0::2] = 300
    raw[0::2, 1::2] = 100
    raw[1::2, 0::2] = 800
    raw[1::2, 1::2] = 300
    return raw.tobytes()


def test_process_frame_produces_rgb_image():
    image = capture_photo.process_frame(bayer_frame())
    assert image.size == (640, 480)
    assert image.mode == "RGB"
    red, green, blue = image.getpixel((10, 10))
    assert red > green > blue


@pytest.mark.parametrize(
    "data",
    [b"", bytes(640 * 480 * 2), b"\xff" * (640 * 480 * 2)],
)
def test_process_frame_rejects_bad_data(data):
    with pytest.raises(ValueError):
        capture_photo.process_frame(data)


def test_capture_resolves_devices_and_saves_png(tmp_path, monkeypatch):
    calls = []

    def run(*args):
        calls.append(args)
        if "-e" in args:
            return "/dev/v4l-subdev0" if args[-1] != "unicam-image" else "/dev/video0"
        if "--get-fmt-video" in args:
            return "Width/Height : 640/480\nPixel Format : 'GB10'\nBytes per Line : 1280"
        for arg in args:
            if arg.startswith("--stream-to="):
                from pathlib import Path

                Path(arg.split("=", 1)[1]).write_bytes(bayer_frame())
        return ""

    monkeypatch.setattr(capture_photo, "run_command", run)
    output = tmp_path / "photo.png"
    capture_photo.capture(output, "/dev/media4", "ov5647 10-0036", 800, 64)
    assert output.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert any("/dev/v4l-subdev0" in call for call in calls)
    assert any("/dev/video0" in call for call in calls)
    with pytest.raises(FileExistsError):
        capture_photo.capture(output, "/dev/media4", "ov5647 10-0036", 800, 64)


def test_capture_rejects_adjusted_format(tmp_path, monkeypatch):
    def run(*args):
        if "-e" in args:
            return "/dev/video0"
        if "--get-fmt-video" in args:
            return "Width/Height : 800/600\nPixel Format : 'GB10'\nBytes per Line : 1600"
        return ""

    monkeypatch.setattr(capture_photo, "run_command", run)
    output = tmp_path / "photo.png"
    with pytest.raises(ValueError, match="Unexpected video format"):
        capture_photo.capture(output, "/dev/media4", "ov5647", 800, 64)
    assert not output.exists()


def test_command_failure_is_reported(tmp_path, monkeypatch, capsys):
    def fail(*args):
        raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(capture_photo, "run_command", fail)
    monkeypatch.setattr("sys.argv", ["capture_photo", str(tmp_path / "photo.png")])
    assert capture_photo.main() == 1
    assert "Camera capture failed" in capsys.readouterr().err
