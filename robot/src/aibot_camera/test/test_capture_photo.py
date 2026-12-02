import subprocess
from pathlib import Path
from types import SimpleNamespace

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


def test_auto_media_resolution_selects_sensor_graph(monkeypatch):
    candidates = [Path("/dev/media0"), Path("/dev/media1"), Path("/dev/media4")]
    monkeypatch.setattr(capture_photo, "_media_devices", lambda: candidates)
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        media, entity = args[2], args[4]
        if media == "/dev/media1":
            device = (
                "/dev/v4l-subdev0"
                if entity == "ov5647 10-0036"
                else "/dev/video0"
            )
            return SimpleNamespace(returncode=0, stdout=device, stderr="")
        return SimpleNamespace(
            returncode=1,
            stdout="",
            stderr=f"Entity {entity!r} not found",
        )

    monkeypatch.setattr(capture_photo.subprocess, "run", run)
    assert capture_photo.resolve_media_device("auto", "ov5647 10-0036") == "/dev/media1"
    assert [call[2] for call in calls] == [
        "/dev/media0",
        "/dev/media1",
        "/dev/media1",
    ]


def test_auto_media_resolution_reports_missing_sensor(monkeypatch):
    monkeypatch.setattr(
        capture_photo, "_media_devices", lambda: [Path("/dev/media0")]
    )
    monkeypatch.setattr(
        capture_photo.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=1, stdout="", stderr="Entity not found"
        ),
    )
    with pytest.raises(ValueError, match="Could not find a media device"):
        capture_photo.resolve_media_device("auto", "ov5647 10-0036")


def test_explicit_media_device_is_preserved(monkeypatch):
    monkeypatch.setattr(
        capture_photo, "_media_devices", lambda: pytest.fail("unexpected discovery")
    )
    assert capture_photo.resolve_media_device("/dev/media1", "ov5647") == "/dev/media1"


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
    monkeypatch.setattr(
        "sys.argv",
        ["capture_photo", str(tmp_path / "photo.png"), "--media", "/dev/media1"],
    )
    assert capture_photo.main() == 1
    assert "Camera capture failed" in capsys.readouterr().err
