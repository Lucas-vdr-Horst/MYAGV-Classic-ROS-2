import math

import pytest

from aibot_motor_board.odometry_experiment import PoseSnapshot, measure_trial, wrap_angle


def test_forward_measurement_uses_start_heading_and_reports_side_drift():
    start = PoseSnapshot(1.0, 2.0, math.pi / 2.0)
    end = PoseSnapshot(0.9, 3.0, math.pi / 2.0)

    result = measure_trial(start, end, "forward", 1.0)

    assert result["odometry"] == pytest.approx(1.0)
    assert result["cross_axis_drift"] == pytest.approx(0.1)
    assert result["error"] == pytest.approx(0.0)


def test_reverse_and_right_strafe_report_positive_movement_magnitudes():
    start = PoseSnapshot(0.0, 0.0, 0.0)

    reverse = measure_trial(start, PoseSnapshot(-0.5, 0.0, 0.0), "backward", 0.5)
    right = measure_trial(start, PoseSnapshot(0.0, -0.25, 0.0), "right strafe", 0.25)

    assert reverse["odometry"] == pytest.approx(0.5)
    assert right["odometry"] == pytest.approx(0.25)


def test_rotation_measurement_accepts_unwrapped_full_turn():
    start = PoseSnapshot(0.0, 0.0, 0.0)
    end = PoseSnapshot(0.0, 0.0, 2.0 * math.pi)

    result = measure_trial(start, end, "counter-clockwise", 360.0)

    assert result["odometry"] == pytest.approx(360.0)
    assert result["absolute_error_percent"] == pytest.approx(0.0)


def test_wrap_angle_handles_crossing_pi_boundary():
    angle = -math.pi + 0.1 - (math.pi - 0.1)

    assert wrap_angle(angle) == pytest.approx(0.2)
