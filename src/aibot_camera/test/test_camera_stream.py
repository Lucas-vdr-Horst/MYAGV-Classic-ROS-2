import os
import subprocess

import numpy as np
import pytest
import rclpy

from aibot_camera import camera_stream
from test_capture_photo import bayer_frame


def test_read_frame_handles_partial_reads(monkeypatch):
    read_fd, write_fd = os.pipe()
    stream = camera_stream.RawStream.__new__(camera_stream.RawStream)
    stream._process = subprocess.Popen(
        ["python3", "-c", "import os; os.write(1, b'abcdef')"],
        stdout=write_fd,
    )
    os.close(write_fd)
    stream._process.stdout = os.fdopen(read_fd, "rb", buffering=0)
    monkeypatch.setattr(camera_stream, "FRAME_SIZE", 6)
    try:
        assert stream.read_frame() == b"abcdef"
    finally:
        stream.close()


def test_read_frame_reports_incomplete_frame(monkeypatch):
    stream = camera_stream.RawStream.__new__(camera_stream.RawStream)
    stream._process = subprocess.Popen(
        ["python3", "-c", "print('x', end='')"],
        stdout=subprocess.PIPE,
        bufsize=0,
    )
    monkeypatch.setattr(camera_stream, "FRAME_SIZE", 6)
    try:
        with pytest.raises(RuntimeError, match="ended after 1 of 6"):
            stream.read_frame()
    finally:
        stream.close()


def test_read_frame_times_out_and_closes_child(monkeypatch):
    stream = camera_stream.RawStream.__new__(camera_stream.RawStream)
    stream._process = subprocess.Popen(
        ["python3", "-c", "import time; time.sleep(30)"],
        stdout=subprocess.PIPE,
        bufsize=0,
    )
    monkeypatch.setattr(camera_stream, "FRAME_TIMEOUT", 0.1)
    try:
        with pytest.raises(TimeoutError):
            stream.read_frame()
    finally:
        stream.close()
    assert stream._process.poll() is not None


def test_publish_image_fields_and_cleanup(monkeypatch):
    class FakeStream:
        closed = False

        def __init__(self, device):
            assert device == "/dev/video0"

        def read_frame(self):
            return bayer_frame()

        def close(self):
            self.closed = True

    monkeypatch.setattr(camera_stream, "configure_camera", lambda *args: "/dev/video0")
    monkeypatch.setattr(camera_stream, "RawStream", FakeStream)
    rclpy.init()
    node = camera_stream.CameraStream()
    received = []
    subscriber = node.create_subscription(
        camera_stream.Image, "/camera/image_raw", received.append,
        camera_stream.qos_profile_sensor_data,
    )
    try:
        # Wait for discovery, then publish until a message arrives.
        import time

        deadline = time.monotonic() + 5
        while not received and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
        assert received
        image = received[0]
        assert (image.width, image.height, image.step) == (640, 480, 1920)
        assert image.encoding == "rgb8"
        assert image.header.frame_id == "camera_optical_frame"
        assert image.header.stamp.sec > 0
        assert len(image.data) == 640 * 480 * 3
        assert np.frombuffer(image.data, dtype=np.uint8).max() > 0
    finally:
        node.destroy_subscription(subscriber)
        node.close()
        assert node._stream.closed
        node.destroy_node()
        rclpy.shutdown()
