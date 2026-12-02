"""Interactive recorder for measuring planar odometry against manual distances."""

import csv
from dataclasses import dataclass
from datetime import datetime
import math
from pathlib import Path
import threading
import time

from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node


@dataclass(frozen=True)
class PoseSnapshot:
    x: float
    y: float
    yaw: float


def wrap_angle(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


def measure_trial(
    start: PoseSnapshot,
    end: PoseSnapshot,
    movement: str,
    ground_truth: float,
) -> dict[str, float | str]:
    dx = end.x - start.x
    dy = end.y - start.y
    forward = dx * math.cos(start.yaw) + dy * math.sin(start.yaw)
    lateral = -dx * math.sin(start.yaw) + dy * math.cos(start.yaw)
    delta_yaw = end.yaw - start.yaw

    if movement == "forward":
        estimate, cross_axis = forward, lateral
        unit = "m"
    elif movement == "backward":
        estimate, cross_axis = -forward, lateral
        unit = "m"
    elif movement == "left strafe":
        estimate, cross_axis = lateral, forward
        unit = "m"
    elif movement == "right strafe":
        estimate, cross_axis = -lateral, forward
        unit = "m"
    elif movement == "counter-clockwise":
        estimate, cross_axis = math.degrees(delta_yaw), math.hypot(dx, dy)
        unit = "deg"
    elif movement == "clockwise":
        estimate, cross_axis = -math.degrees(delta_yaw), math.hypot(dx, dy)
        unit = "deg"
    else:
        raise ValueError(f"Unknown movement: {movement}")

    error = estimate - ground_truth
    return {
        "movement": movement,
        "unit": unit,
        "ground_truth": ground_truth,
        "odometry": estimate,
        "error": error,
        "absolute_error_percent": abs(error) / ground_truth * 100.0,
        "cross_axis_drift": cross_axis,
        "dx": dx,
        "dy": dy,
        "yaw_change_deg": math.degrees(delta_yaw),
    }


class OdometryRecorder(Node):
    def __init__(self) -> None:
        super().__init__("odometry_experiment")
        self._lock = threading.Lock()
        self._latest: PoseSnapshot | None = None
        self._received_at = 0.0
        self._previous_yaw: float | None = None
        self._unwrapped_yaw = 0.0
        self._subscription = self.create_subscription(
            Odometry, "/odom", self._on_odometry, 10
        )

    def _on_odometry(self, message: Odometry) -> None:
        position = message.pose.pose.position
        orientation = message.pose.pose.orientation
        values = (position.x, position.y, orientation.x, orientation.y,
                  orientation.z, orientation.w)
        if not all(math.isfinite(value) for value in values):
            self.get_logger().warning("Ignoring /odom with non-finite pose values")
            return

        norm = math.sqrt(
            orientation.x**2
            + orientation.y**2
            + orientation.z**2
            + orientation.w**2
        )
        if norm < 1e-12:
            self.get_logger().warning("Ignoring /odom with a zero-length orientation")
            return

        yaw = math.atan2(
            2.0 * (orientation.w * orientation.z + orientation.x * orientation.y),
            1.0 - 2.0 * (orientation.y**2 + orientation.z**2),
        )
        with self._lock:
            if self._previous_yaw is None:
                self._unwrapped_yaw = yaw
            else:
                self._unwrapped_yaw += wrap_angle(yaw - self._previous_yaw)
            self._previous_yaw = yaw
            self._latest = PoseSnapshot(position.x, position.y, self._unwrapped_yaw)
            self._received_at = time.monotonic()

    def fresh_snapshot(self, timeout: float = 5.0) -> PoseSnapshot:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                snapshot = self._latest
                age = time.monotonic() - self._received_at
            if snapshot is not None and age <= 1.0:
                return snapshot
            time.sleep(0.05)
        raise RuntimeError("No recent /odom received; check the motor driver and topic.")


MOVEMENTS = {
    "f": ("forward", "distance in metres"),
    "b": ("backward", "distance in metres"),
    "l": ("left strafe", "distance in metres"),
    "r": ("right strafe", "distance in metres"),
    "ccw": ("counter-clockwise", "angle in degrees"),
    "cw": ("clockwise", "angle in degrees"),
}

CSV_FIELDS = (
    "movement",
    "unit",
    "ground_truth",
    "odometry",
    "error",
    "absolute_error_percent",
    "cross_axis_drift",
    "dx",
    "dy",
    "yaw_change_deg",
)


def run_experiment(recorder: OdometryRecorder) -> None:
    output = Path(
        f"odometry_experiment_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    )
    grouped_errors: dict[str, list[float]] = {}

    print("Record manual movement trials; this tool does not move the robot.")
    print("Use tape marks for translation distances and a heading mark for turns.")
    print(f"Results will be saved to {output.resolve()}")

    with output.open("x", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        csv_file.flush()

        while True:
            choice = input(
                "\nTrial [f]orward, [b]ackward, [l]eft, [r]ight, "
                "[ccw], [cw], or [q]uit: "
            ).strip().lower()
            if choice == "q":
                break
            if choice not in MOVEMENTS:
                print("Choose f, b, l, r, ccw, cw, or q.")
                continue

            movement, quantity = MOVEMENTS[choice]
            input(
                f"Align the robot for {movement}; stop and press Enter to record start."
            )
            try:
                start = recorder.fresh_snapshot()
            except RuntimeError as exc:
                print(exc)
                continue

            input(
                f"Drive {movement} manually, stop, then press Enter to record end."
            )
            try:
                end = recorder.fresh_snapshot()
            except RuntimeError as exc:
                print(exc)
                continue

            try:
                ground_truth = float(input(f"Measured {quantity}: ").strip())
            except ValueError:
                print("Enter a number; this trial was discarded.")
                continue
            if not math.isfinite(ground_truth) or ground_truth <= 0.0:
                print("Enter a finite value greater than zero; this trial was discarded.")
                continue

            result = measure_trial(start, end, movement, ground_truth)
            writer.writerow(result)
            csv_file.flush()
            grouped_errors.setdefault(movement, []).append(
                float(result["absolute_error_percent"])
            )
            print(
                f"Odometry: {result['odometry']:.3f} {result['unit']}; "
                f"error: {result['error']:+.3f} {result['unit']} "
                f"({result['absolute_error_percent']:.1f}%); "
                f"cross-axis drift: {result['cross_axis_drift']:.3f} "
                f"{'m' if result['unit'] == 'm' else 'm translation'}"
            )

    if grouped_errors:
        print("\nMean absolute error by movement:")
        for movement, errors in grouped_errors.items():
            print(f"  {movement}: {sum(errors) / len(errors):.1f}%")
    print(f"Saved results to {output.resolve()}")


def main() -> None:
    rclpy.init()
    recorder = OdometryRecorder()
    executor = SingleThreadedExecutor()
    executor.add_node(recorder)
    spin_thread = threading.Thread(target=executor.spin, daemon=True)
    spin_thread.start()
    try:
        run_experiment(recorder)
    except KeyboardInterrupt:
        print("\nExperiment stopped.")
    finally:
        executor.shutdown()
        spin_thread.join()
        recorder.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
