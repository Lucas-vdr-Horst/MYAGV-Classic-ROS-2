import pytest

from aibot_base.keyboard_teleop import command_for_key


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("w", (0.08, 0.0, 0.0)),
        ("s", (-0.08, 0.0, 0.0)),
        ("a", (0.0, 0.08, 0.0)),
        ("d", (0.0, -0.08, 0.0)),
        ("j", (0.0, 0.0, 0.3)),
        ("l", (0.0, 0.0, -0.3)),
        (" ", (0.0, 0.0, 0.0)),
    ],
)
def test_supported_keys_return_bounded_velocity(key, expected):
    assert command_for_key(key, 0.08, 0.3) == expected


def test_unknown_key_does_not_create_a_motion_command():
    assert command_for_key("x", 0.08, 0.3) is None
