from types import SimpleNamespace

import pytest

from aibot_base.keyboard_teleop import command_for_key, KeyboardTeleop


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


@pytest.mark.parametrize(
    ("keys", "expected", "done"),
    [
        (b"wwwwwwww", (0.08, 0.0, 0.0), False),
        (b"wwwd", (0.0, -0.08, 0.0), False),
        (b"ww www", (0.0, 0.0, 0.0), False),
        (b"wwqww", (0.0, 0.0, 0.0), True),
    ],
)
def test_queued_keys_are_consumed_together_and_stop_takes_priority(
    monkeypatch, keys, expected, done
):
    sent = []
    node = SimpleNamespace(
        done=False,
        _tty_fd=123,
        _linear_speed=0.08,
        _angular_speed=0.3,
        _pulse_duration=0.3,
        _command=(0.0, 0.0, 0.0),
        _command_expires_at=0.0,
    )
    node._publish_command = lambda: sent.append(node._command)
    monkeypatch.setattr("aibot_base.keyboard_teleop.select.select", lambda *_: ([123], [], []))
    monkeypatch.setattr("aibot_base.keyboard_teleop.os.read", lambda _fd, _size: keys)
    monkeypatch.setattr("aibot_base.keyboard_teleop.time.monotonic", lambda: 10.0)

    KeyboardTeleop._on_timer(node)
    assert sent[-1] == expected
    assert node.done is done

    if not done:
        monkeypatch.setattr(
            "aibot_base.keyboard_teleop.select.select", lambda *_: ([], [], [])
        )
        monkeypatch.setattr("aibot_base.keyboard_teleop.time.monotonic", lambda: 10.31)
        KeyboardTeleop._on_timer(node)
        assert sent[-1] == (0.0, 0.0, 0.0)


def test_oversized_input_backlog_is_discarded_and_stopped(monkeypatch):
    sent = []
    flushed = []
    node = SimpleNamespace(
        done=False,
        _tty_fd=123,
        _linear_speed=0.08,
        _angular_speed=0.3,
        _pulse_duration=0.3,
        _command=(0.08, 0.0, 0.0),
        _command_expires_at=100.0,
        get_logger=lambda: SimpleNamespace(warning=lambda _message: None),
    )
    node._publish_command = lambda: sent.append(node._command)
    monkeypatch.setattr("aibot_base.keyboard_teleop.select.select", lambda *_: ([123], [], []))
    monkeypatch.setattr("aibot_base.keyboard_teleop.os.read", lambda _fd, _size: b"w" * 4096)
    monkeypatch.setattr(
        "aibot_base.keyboard_teleop.termios.tcflush",
        lambda fd, queue: flushed.append((fd, queue)),
    )
    monkeypatch.setattr("aibot_base.keyboard_teleop.time.monotonic", lambda: 10.0)

    KeyboardTeleop._on_timer(node)

    assert sent == [(0.0, 0.0, 0.0)]
    assert len(flushed) == 1


def test_closed_keyboard_input_stops_and_exits(monkeypatch):
    sent = []
    node = SimpleNamespace(
        done=False,
        _tty_fd=123,
        _command=(0.08, 0.0, 0.0),
        get_logger=lambda: SimpleNamespace(error=lambda _message: None),
    )
    node._publish_command = lambda: sent.append(node._command)
    monkeypatch.setattr("aibot_base.keyboard_teleop.select.select", lambda *_: ([123], [], []))
    monkeypatch.setattr("aibot_base.keyboard_teleop.os.read", lambda _fd, _size: b"")

    KeyboardTeleop._on_timer(node)

    assert sent == [(0.0, 0.0, 0.0)]
    assert node.done
