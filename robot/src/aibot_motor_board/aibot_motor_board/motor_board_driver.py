"""ROS 2 base driver (motors, odometry, IMU) for the AIBOT V34 board."""

import math
import struct
import time

import rclpy
from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import Imu
from tf2_ros import TransformBroadcaster
import serial

from .protocol import (
    decode_raw_imu,
    decode_raw_vel,
    encode_frame,
    encode_twist,
    FrameDecoder,
    RAW_IMU_TOPIC,
    RAW_VEL_TOPIC,
    TIME_TOPIC,
)


HANDSHAKE = bytes((0xFF, 0xFE, 0, 0, 0xFF, 0, 0, 0xFF))


class MotorBoardDriver(Node):
    def __init__(self) -> None:
        super().__init__("aibot_motor_board")

        self.declare_parameter("device", "/dev/linobase")
        self.declare_parameter("baud_rate", 57600)
        self.declare_parameter("publish_rate", 20.0)
        self.declare_parameter("command_timeout", 0.25)
        self.declare_parameter("max_linear_speed", 0.25)
        self.declare_parameter("max_angular_speed", 1.0)
        self.declare_parameter("odom_frame", "odom")
        self.declare_parameter("base_frame", "base_link")
        self.declare_parameter("publish_tf", True)
        self.declare_parameter("publish_imu", True)
        self.declare_parameter("imu_frame", "imu_link")

        device = str(self.get_parameter("device").value)
        baud_rate = int(self.get_parameter("baud_rate").value)
        self._publish_rate = float(self.get_parameter("publish_rate").value)
        self._command_timeout = float(self.get_parameter("command_timeout").value)
        self._max_linear_speed = float(
            self.get_parameter("max_linear_speed").value
        )
        self._max_angular_speed = float(
            self.get_parameter("max_angular_speed").value
        )
        self._odom_frame = str(self.get_parameter("odom_frame").value)
        self._base_frame = str(self.get_parameter("base_frame").value)
        self._publish_tf = bool(self.get_parameter("publish_tf").value)
        self._publish_imu = bool(self.get_parameter("publish_imu").value)
        self._imu_frame = str(self.get_parameter("imu_frame").value)

        if not device:
            raise ValueError("device parameter must not be empty")
        if baud_rate <= 0:
            raise ValueError("baud_rate parameter must be positive")
        positive_parameters = {
            "publish_rate": self._publish_rate,
            "command_timeout": self._command_timeout,
            "max_linear_speed": self._max_linear_speed,
            "max_angular_speed": self._max_angular_speed,
        }
        for name, value in positive_parameters.items():
            if not math.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} parameter must be finite and positive")
        if not self._odom_frame or not self._base_frame:
            raise ValueError("odometry frame names must not be empty")
        if self._publish_imu and not self._imu_frame:
            raise ValueError("imu_frame parameter must not be empty when publish_imu is true")

        try:
            motor_serial = serial.Serial(
                port=device,
                baudrate=baud_rate,
                timeout=0,
                write_timeout=0.2,
            )
            try:
                motor_serial.write(HANDSHAKE)
            except (serial.SerialException, OSError):
                motor_serial.close()
                raise
        except (serial.SerialException, OSError) as exc:
            self.get_logger().fatal(f"Could not open motor board {device}: {exc}")
            raise
        self._serial = motor_serial

        self._decoder = FrameDecoder()
        self._last_command = (0.0, 0.0, 0.0)
        self._last_command_time: float | None = None
        self._last_odom_time: float | None = None
        self._odom_x = 0.0
        self._odom_y = 0.0
        self._odom_yaw = 0.0
        self._stopping = False

        self._command_sub = self.create_subscription(
            Twist, "/cmd_vel", self._on_command, 10
        )
        self._odom_pub = self.create_publisher(Odometry, "/odom", 10)
        self._imu_pub = (
            self.create_publisher(Imu, "/imu/data_raw", 10)
            if self._publish_imu
            else None
        )
        self._tf_broadcaster = (
            TransformBroadcaster(self) if self._publish_tf else None
        )
        self._timer = self.create_timer(1.0 / self._publish_rate, self._on_timer)
        info_message = (
            f"Connected to motor board at {device} ({baud_rate} baud); "
            "subscribing to /cmd_vel and publishing /odom"
        )
        if self._publish_imu:
            info_message += " and /imu/data_raw"
        self.get_logger().info(info_message)
        if self._publish_imu:
            self.get_logger().warning(
                "Publishing board IMU data on /imu/data_raw. Gyro units and axis "
                "conventions are not fully verified yet."
            )

    def _on_command(self, message: Twist) -> None:
        values = (
            message.linear.x,
            message.linear.y,
            message.angular.z,
        )
        if not all(math.isfinite(value) for value in values):
            self.get_logger().warning("Ignoring /cmd_vel containing non-finite values")
            return

        linear_x, linear_y, angular_z = values
        linear_speed = math.hypot(linear_x, linear_y)
        if linear_speed > self._max_linear_speed:
            scale = self._max_linear_speed / linear_speed
            linear_x *= scale
            linear_y *= scale
        angular_z = max(
            -self._max_angular_speed,
            min(self._max_angular_speed, angular_z),
        )
        self._last_command = (linear_x, linear_y, angular_z)
        self._last_command_time = time.monotonic()

    def _on_timer(self) -> None:
        if self._stopping or not self._serial.is_open:
            return

        command = (0.0, 0.0, 0.0)
        if (
            self._last_command_time is not None
            and time.monotonic() - self._last_command_time <= self._command_timeout
        ):
            command = self._last_command

        try:
            self._serial.write(encode_twist(*command))
            if self._serial.in_waiting:
                incoming = self._serial.read(self._serial.in_waiting)
                for topic_id, payload in self._decoder.feed(incoming):
                    if topic_id == TIME_TOPIC:
                        if len(payload) != 8:
                            self.get_logger().warning(
                                f"Ignoring time sync request with {len(payload)} bytes; expected 8"
                            )
                            continue
                        stamp = self.get_clock().now().to_msg()
                        self._serial.write(
                            encode_frame(
                                TIME_TOPIC, struct.pack("<II", stamp.sec, stamp.nanosec)
                            )
                        )
                    elif topic_id == RAW_VEL_TOPIC:
                        self._publish_odometry(payload)
                    elif topic_id == RAW_IMU_TOPIC:
                        self._publish_imu_data(payload)
        except (serial.SerialException, OSError) as exc:
            self.get_logger().fatal(f"Motor board serial communication failed: {exc}")
            self._stopping = True
            self._timer.cancel()
            self._close_serial()
            raise RuntimeError("Motor board serial communication failed") from exc

    def _publish_odometry(self, payload: bytes) -> None:
        try:
            linear_x, linear_y, angular_z = decode_raw_vel(payload)
        except ValueError as exc:
            self.get_logger().warning(str(exc))
            return
        if not all(math.isfinite(value) for value in (linear_x, linear_y, angular_z)):
            self.get_logger().warning("Ignoring raw_vel frame containing non-finite values")
            return

        now = self.get_clock().now()
        monotonic_now = time.monotonic()
        if self._last_odom_time is not None:
            dt = monotonic_now - self._last_odom_time
            if dt > 0.0:
                delta_yaw = angular_z * dt
                midpoint_yaw = self._odom_yaw + delta_yaw / 2.0
                self._odom_x += (
                    linear_x * math.cos(midpoint_yaw)
                    - linear_y * math.sin(midpoint_yaw)
                ) * dt
                self._odom_y += (
                    linear_x * math.sin(midpoint_yaw)
                    + linear_y * math.cos(midpoint_yaw)
                ) * dt
                self._odom_yaw = math.atan2(
                    math.sin(self._odom_yaw + delta_yaw),
                    math.cos(self._odom_yaw + delta_yaw),
                )
        self._last_odom_time = monotonic_now

        odom = Odometry()
        odom.header.stamp = now.to_msg()
        odom.header.frame_id = self._odom_frame
        odom.child_frame_id = self._base_frame
        odom.pose.pose.position.x = self._odom_x
        odom.pose.pose.position.y = self._odom_y
        odom.pose.pose.orientation.z = math.sin(self._odom_yaw / 2.0)
        odom.pose.pose.orientation.w = math.cos(self._odom_yaw / 2.0)
        odom.twist.twist.linear.x = linear_x
        odom.twist.twist.linear.y = linear_y
        odom.twist.twist.angular.z = angular_z

        unknown_variance = 1e6
        for index in (0, 7, 35):
            odom.pose.covariance[index] = 0.25
        for index in (14, 21, 28):
            odom.pose.covariance[index] = unknown_variance
        for index in (0, 7, 35):
            odom.twist.covariance[index] = 0.05
        for index in (14, 21, 28):
            odom.twist.covariance[index] = unknown_variance
        self._odom_pub.publish(odom)

        if self._tf_broadcaster is not None:
            transform = TransformStamped()
            transform.header = odom.header
            transform.child_frame_id = self._base_frame
            transform.transform.translation.x = self._odom_x
            transform.transform.translation.y = self._odom_y
            transform.transform.rotation = odom.pose.pose.orientation
            self._tf_broadcaster.sendTransform(transform)

    def _publish_imu_data(self, payload: bytes) -> None:
        if self._imu_pub is None:
            return
        try:
            linear_acceleration, angular_velocity, _magnetic_field = decode_raw_imu(
                payload
            )
        except ValueError as exc:
            self.get_logger().warning(str(exc))
            return

        values = (*linear_acceleration, *angular_velocity)
        if not all(math.isfinite(value) for value in values):
            self.get_logger().warning("Ignoring raw_imu frame containing non-finite values")
            return

        imu = Imu()
        imu.header.stamp = self.get_clock().now().to_msg()
        imu.header.frame_id = self._imu_frame
        imu.orientation_covariance[0] = -1.0
        imu.linear_acceleration.x = linear_acceleration[0]
        imu.linear_acceleration.y = linear_acceleration[1]
        imu.linear_acceleration.z = linear_acceleration[2]
        imu.angular_velocity.x = angular_velocity[0]
        imu.angular_velocity.y = angular_velocity[1]
        imu.angular_velocity.z = angular_velocity[2]
        for index in (0, 4, 8):
            imu.linear_acceleration_covariance[index] = 0.2
            imu.angular_velocity_covariance[index] = 0.05
        self._imu_pub.publish(imu)

    def _close_serial(self) -> None:
        if self._serial.is_open:
            self._serial.close()

    def destroy_node(self) -> bool:
        self._stopping = True
        if self._serial.is_open:
            try:
                stop_frame = encode_twist(0.0, 0.0, 0.0)
                for _ in range(10):
                    self._serial.write(stop_frame)
                    time.sleep(0.05)
            except (serial.SerialException, OSError) as exc:
                self.get_logger().error(f"Failed to send motor stop command: {exc}")
            finally:
                self._close_serial()
        return super().destroy_node()


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node: MotorBoardDriver | None = None
    try:
        node = MotorBoardDriver()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
