import struct
import time

import pytest
from geometry_msgs.msg import Twist
import rclpy
from sensor_msgs.msg import Imu

from aibot_motor_board.motor_board_driver import MotorBoardDriver
from aibot_motor_board.protocol import encode_frame, FrameDecoder, TIME_TOPIC


class FakeSerial:
    def __init__(self, **_kwargs):
        self.is_open = True
        self.in_waiting = 0
        self.writes = []

    def write(self, data):
        self.writes.append(data)
        return len(data)

    def read(self, _size):
        return b""

    def close(self):
        self.is_open = False


class FakePublisher:
    def __init__(self):
        self.messages = []

    def publish(self, message):
        self.messages.append(message)


@pytest.fixture(scope="module", autouse=True)
def ros_context():
    rclpy.init()
    yield
    rclpy.shutdown()


@pytest.fixture
def driver(monkeypatch):
    monkeypatch.setattr("aibot_motor_board.motor_board_driver.serial.Serial", FakeSerial)
    node = MotorBoardDriver()
    yield node
    node._close_serial()
    node.destroy_node()


def test_command_is_limited_and_sent_as_rosserial_twist(driver):
    command = Twist()
    command.linear.x = 1.0
    command.linear.y = 1.0
    command.angular.z = 2.0

    driver._on_command(command)
    driver._on_timer()

    assert driver._last_command[0] == pytest.approx(0.25 / 2**0.5)
    assert driver._last_command[1] == pytest.approx(0.25 / 2**0.5)
    assert driver._last_command[2] == 1.0
    sent = FrameDecoder().feed(driver._serial.writes[-1])
    assert len(sent) == 1
    values = struct.unpack("<6d", sent[0][1])
    assert values == pytest.approx(
        (0.25 / 2**0.5, 0.25 / 2**0.5, 0.0, 0.0, 0.0, 1.0)
    )


def test_stale_command_is_replaced_with_zero(driver):
    driver._last_command = (0.1, 0.0, 0.2)
    driver._last_command_time = time.monotonic() - 1.0

    driver._on_timer()

    sent = FrameDecoder().feed(driver._serial.writes[-1])
    assert struct.unpack("<6d", sent[0][1]) == (0.0,) * 6


def test_board_time_request_receives_ros_time(driver, monkeypatch):
    request = encode_frame(TIME_TOPIC, struct.pack("<II", 0, 0))
    driver._serial.in_waiting = len(request)
    monkeypatch.setattr(driver._serial, "read", lambda _size: request)
    before = driver.get_clock().now().nanoseconds

    driver._on_timer()

    after = driver.get_clock().now().nanoseconds
    sent = FrameDecoder().feed(driver._serial.writes[-1])
    assert len(sent) == 1
    assert sent[0][0] == TIME_TOPIC
    seconds, nanoseconds = struct.unpack("<II", sent[0][1])
    assert 0 <= nanoseconds < 1_000_000_000
    assert before <= seconds * 1_000_000_000 + nanoseconds <= after


def test_invalid_time_request_does_not_send_time_response(driver, monkeypatch):
    request = encode_frame(TIME_TOPIC, b"\x00")
    driver._serial.in_waiting = len(request)
    monkeypatch.setattr(driver._serial, "read", lambda _size: request)

    driver._on_timer()

    assert FrameDecoder().feed(driver._serial.writes[-1])[0][0] != TIME_TOPIC


def test_board_velocity_is_integrated_into_planar_odometry(driver, monkeypatch):
    driver._last_odom_time = 5.0
    monkeypatch.setattr(
        "aibot_motor_board.motor_board_driver.time.monotonic", lambda: 6.0
    )

    driver._publish_odometry(struct.pack("<3f", 1.0, 0.0, 0.0))

    assert driver._odom_x == pytest.approx(1.0)
    assert driver._odom_y == pytest.approx(0.0)
    assert driver._odom_yaw == pytest.approx(0.0)


def test_raw_imu_frame_is_published_as_standard_imu(driver):
    fake_publisher = FakePublisher()
    driver._imu_pub = fake_publisher
    payload = struct.pack(
        "<9d", 0.1, 0.2, 9.6, 0.01, 0.02, 0.03, 0.0, 0.0, 0.0
    )

    driver._publish_imu_data(payload)

    assert len(fake_publisher.messages) == 1
    message = fake_publisher.messages[0]
    assert isinstance(message, Imu)
    assert message.header.frame_id == "imu_link"
    assert message.orientation_covariance[0] == -1.0
    assert message.linear_acceleration.x == pytest.approx(0.1)
    assert message.linear_acceleration.y == pytest.approx(0.2)
    assert message.linear_acceleration.z == pytest.approx(9.6)
    assert message.angular_velocity.x == pytest.approx(0.01)
    assert message.angular_velocity.y == pytest.approx(0.02)
    assert message.angular_velocity.z == pytest.approx(0.03)
