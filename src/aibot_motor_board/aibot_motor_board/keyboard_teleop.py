"""Cautious terminal teleop for testing the AIBOT motor driver."""

import math
import os
import select
import termios
import time
import tty

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node


def command_for_key(
    key: str, linear_speed: float, angular_speed: float
) -> tuple[float, float, float] | None:
    """Return one short planar velocity command for a supported key."""
    commands = {
        "w": (linear_speed, 0.0, 0.0),
        "s": (-linear_speed, 0.0, 0.0),
        "a": (0.0, linear_speed, 0.0),
        "d": (0.0, -linear_speed, 0.0),
        "j": (0.0, 0.0, angular_speed),
        "l": (0.0, 0.0, -angular_speed),
        " ": (0.0, 0.0, 0.0),
    }
    return commands.get(key)


class KeyboardTeleop(Node):
    """Publish bounded, time-limited keyboard commands on /cmd_vel."""

    def __init__(self) -> None:
        super().__init__("aibot_keyboard_teleop")
        self.declare_parameter("linear_speed", 0.08)
        self.declare_parameter("angular_speed", 0.3)
        self.declare_parameter("pulse_duration", 0.3)
        self.declare_parameter("publish_rate", 20.0)

        self._linear_speed = float(self.get_parameter("linear_speed").value)
        self._angular_speed = float(self.get_parameter("angular_speed").value)
        self._pulse_duration = float(self.get_parameter("pulse_duration").value)
        publish_rate = float(self.get_parameter("publish_rate").value)
        for name, value in (
            ("linear_speed", self._linear_speed),
            ("angular_speed", self._angular_speed),
            ("pulse_duration", self._pulse_duration),
            ("publish_rate", publish_rate),
        ):
            if not math.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be finite and positive")

        self._tty_fd = -1
        self._terminal_settings = None
        try:
            self._tty_fd = os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            self._terminal_settings = termios.tcgetattr(self._tty_fd)
            tty.setcbreak(self._tty_fd)
        except OSError as exc:
            if self._tty_fd >= 0:
                os.close(self._tty_fd)
                self._tty_fd = -1
            raise RuntimeError(
                "Keyboard demo needs an interactive terminal; run it from a "
                "local terminal or SSH session."
            ) from exc

        self._publisher = self.create_publisher(Twist, "/cmd_vel", 10)
        self._command = (0.0, 0.0, 0.0)
        self._command_expires_at = 0.0
        self.done = False
        self._timer = self.create_timer(1.0 / publish_rate, self._on_timer)
        self.get_logger().info(
            "Motor demo ready: tap W/S forward/back, A/D strafe, J/L turn; "
            "space stops immediately, Q exits. Each motion key gives a "
            f"{self._pulse_duration:.1f}s pulse."
        )

    def _on_timer(self) -> None:
        if self.done:
            return
        try:
            readable, _, _ = select.select([self._tty_fd], [], [], 0)
            if readable:
                data = os.read(self._tty_fd, 4096)
                if not data:
                    self.get_logger().error("Keyboard input closed; stopping")
                    self._command = (0.0, 0.0, 0.0)
                    self._publish_command()
                    self.done = True
                    return
                keys = data.decode("utf-8", errors="ignore").lower()
                if "q" in keys:
                    self._command = (0.0, 0.0, 0.0)
                    self._publish_command()
                    self.done = True
                    return

                if len(data) == 4096:
                    termios.tcflush(self._tty_fd, termios.TCIFLUSH)
                    self.get_logger().warning(
                        "Keyboard input backlog exceeded the limit; stopping"
                    )
                    keys = " "

                key = " " if " " in keys else next(
                    (
                        key for key in reversed(keys)
                        if command_for_key(key, self._linear_speed, self._angular_speed)
                        is not None
                    ),
                    "",
                )
                command = command_for_key(key, self._linear_speed, self._angular_speed)
                if command is not None:
                    self._command = command
                    self._command_expires_at = (
                        time.monotonic() + self._pulse_duration
                    )

            if time.monotonic() >= self._command_expires_at:
                self._command = (0.0, 0.0, 0.0)
            self._publish_command()
        except OSError as exc:
            self.get_logger().error(f"Keyboard input failed: {exc}")
            self.done = True

    def _publish_command(self) -> None:
        message = Twist()
        message.linear.x, message.linear.y, message.angular.z = self._command
        self._publisher.publish(message)

    def destroy_node(self) -> bool:
        self._command = (0.0, 0.0, 0.0)
        if hasattr(self, "_publisher"):
            self._publish_command()
        if self._tty_fd >= 0:
            if self._terminal_settings is not None:
                termios.tcsetattr(
                    self._tty_fd, termios.TCSADRAIN, self._terminal_settings
                )
            os.close(self._tty_fd)
            self._tty_fd = -1
        return super().destroy_node()


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node: KeyboardTeleop | None = None
    try:
        node = KeyboardTeleop()
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=0.1)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
