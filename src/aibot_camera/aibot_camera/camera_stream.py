"""Publish processed OV5647 images from the Unicam raw sensor."""

import os
import select
import subprocess
import time

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image

from .capture_photo import HEIGHT, WIDTH, configure_camera, process_frame


FRAME_SIZE = WIDTH * HEIGHT * 2
FRAME_TIMEOUT = 10.0


class RawStream:
    def __init__(self, device: str) -> None:
        self._process = subprocess.Popen(
            [
                "v4l2-ctl", "-d", device, "--stream-mmap=3",
                "--stream-skip=5", "--stream-to=-",
            ],
            stdout=subprocess.PIPE,
            bufsize=0,
        )

    def read_frame(self) -> bytes:
        assert self._process.stdout is not None
        fd = self._process.stdout.fileno()
        data = bytearray()
        deadline = time.monotonic() + FRAME_TIMEOUT
        while len(data) < FRAME_SIZE:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
                raise TimeoutError("Timed out waiting for a complete camera frame")
            chunk = os.read(fd, FRAME_SIZE - len(data))
            if not chunk:
                raise RuntimeError(
                    f"Camera stream ended after {len(data)} of {FRAME_SIZE} bytes "
                    f"(v4l2-ctl exit status: {self._process.poll()})"
                )
            data.extend(chunk)
        return bytes(data)

    def close(self) -> None:
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait()
        if self._process.stdout is not None:
            self._process.stdout.close()


class CameraStream(Node):
    def __init__(self) -> None:
        super().__init__("camera_stream")
        self.declare_parameter("media", "/dev/media4")
        self.declare_parameter("sensor", "ov5647 10-0036")
        self.declare_parameter("exposure", 800)
        self.declare_parameter("gain", 64)
        self.declare_parameter("frame_id", "camera_optical_frame")
        self.declare_parameter("jpeg_quality", 80)

        media = self.get_parameter("media").value
        sensor = self.get_parameter("sensor").value
        exposure = self.get_parameter("exposure").value
        gain = self.get_parameter("gain").value
        self._frame_id = self.get_parameter("frame_id").value
        self._jpeg_quality = self.get_parameter("jpeg_quality").value
        if not media or not sensor or not self._frame_id:
            raise ValueError("media, sensor and frame_id parameters must not be empty")
        if not 1 <= self._jpeg_quality <= 100:
            raise ValueError("jpeg_quality must be between 1 and 100")

        video_device = configure_camera(media, sensor, exposure, gain)
        self._publisher = self.create_publisher(
            Image, "/camera/image_raw", qos_profile_sensor_data
        )
        self._compressed_publisher = self.create_publisher(
            CompressedImage, "/camera/image_raw/compressed", qos_profile_sensor_data
        )
        self._stream = RawStream(video_device)
        try:
            self._timer = self.create_timer(0.001, self._publish_frame)
        except Exception:
            self._stream.close()
            raise
        self.get_logger().info(f"Publishing {video_device} to /camera/image_raw")

    def _publish_frame(self) -> None:
        try:
            raw = self._stream.read_frame()
            stamp = self.get_clock().now().to_msg()
            image = process_frame(raw)
        except (OSError, ValueError, RuntimeError) as error:
            self.get_logger().fatal(f"Camera stream failed: {error}")
            raise

        message = Image()
        message.header.stamp = stamp
        message.header.frame_id = self._frame_id
        message.height = HEIGHT
        message.width = WIDTH
        message.encoding = "rgb8"
        message.is_bigendian = 0
        message.step = WIDTH * 3
        message.data = image.tobytes()
        self._publisher.publish(message)
        if self._compressed_publisher.get_subscription_count() > 0:
            try:
                bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
                success, encoded = cv2.imencode(
                    ".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, self._jpeg_quality]
                )
                if not success:
                    raise RuntimeError("JPEG encoding failed")
                compressed = CompressedImage()
                compressed.header = message.header
                compressed.format = "rgb8; jpeg compressed bgr8"
                compressed.data = encoded.tobytes()
                self._compressed_publisher.publish(compressed)
            except (cv2.error, RuntimeError) as error:
                self.get_logger().fatal(f"Camera JPEG encoding failed: {error}")
                raise

    def close(self) -> None:
        self._stream.close()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = CameraStream()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.close()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
