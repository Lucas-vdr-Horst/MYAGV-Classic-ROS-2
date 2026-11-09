import os
import subprocess
from unittest.mock import Mock

import cv2
import numpy as np
import pytest
import rclpy
from builtin_interfaces.msg import Time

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
    compressed_received = []
    subscriber = node.create_subscription(
        camera_stream.Image, "/camera/image_raw", received.append,
        camera_stream.qos_profile_sensor_data,
    )
    compressed_subscriber = node.create_subscription(
        camera_stream.CompressedImage, "/camera/image_raw/compressed",
        compressed_received.append, camera_stream.qos_profile_sensor_data,
    )
    try:
        # Wait for discovery, then publish until a message arrives.
        import time

        deadline = time.monotonic() + 5
        while (not received or not compressed_received) and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
        assert received
        assert compressed_received
        image = received[0]
        assert (image.width, image.height, image.step) == (640, 480, 1920)
        assert image.encoding == "rgb8"
        assert image.header.frame_id == "camera_optical_frame"
        assert image.header.stamp.sec > 0
        assert len(image.data) == 640 * 480 * 3
        assert np.frombuffer(image.data, dtype=np.uint8).max() > 0
        compressed = compressed_received[0]
        assert compressed.format == "rgb8; jpeg compressed bgr8"
        assert compressed.header.frame_id == image.header.frame_id
        assert compressed.header.stamp.sec > 0
        decoded = cv2.imdecode(np.frombuffer(compressed.data, dtype=np.uint8), cv2.IMREAD_COLOR)
        assert decoded.shape == (480, 640, 3)
        blue, green, red = decoded[10, 10]
        assert red > green > blue
        assert len(compressed.data) < len(image.data)
    finally:
        node.destroy_subscription(subscriber)
        node.destroy_subscription(compressed_subscriber)
        node.close()
        assert node._stream.closed
        node.destroy_node()
        rclpy.shutdown()


@pytest.mark.parametrize("quality", ["0", "101"])
def test_invalid_jpeg_quality_fails_before_camera_setup(monkeypatch, quality):
    def unexpected_setup(*args):
        pytest.fail("camera should not be configured for invalid JPEG quality")

    monkeypatch.setattr(camera_stream, "configure_camera", unexpected_setup)
    rclpy.init(args=["--ros-args", "-p", f"jpeg_quality:={quality}"])
    try:
        with pytest.raises(ValueError, match="jpeg_quality must be between 1 and 100"):
            camera_stream.CameraStream()
    finally:
        rclpy.shutdown()


def test_compression_skipped_without_subscribers(monkeypatch):
    class FakeNode:
        _stream = Mock()
        _publisher = Mock()
        _compressed_publisher = Mock()
        _frame_id = "camera_optical_frame"

        def get_clock(self):
            clock = Mock()
            clock.now.return_value.to_msg.return_value = Time()
            return clock

    node = FakeNode()
    node._stream.read_frame.return_value = bayer_frame()
    node._compressed_publisher.get_subscription_count.return_value = 0
    encoder = Mock()
    monkeypatch.setattr(camera_stream.cv2, "imencode", encoder)
    camera_stream.CameraStream._publish_frame(node)
    node._publisher.publish.assert_called_once()
    encoder.assert_not_called()
    node._compressed_publisher.publish.assert_not_called()
