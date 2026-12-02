import struct

import pytest

from aibot_motor_board.protocol import (
    decode_raw_imu,
    decode_raw_vel,
    CMD_VEL_TOPIC,
    encode_frame,
    encode_twist,
    FrameDecoder,
    RAW_IMU_TOPIC,
    RAW_VEL_TOPIC,
)


def test_encode_twist_uses_rosserial_layout():
    frame = encode_twist(0.1, -0.2, 0.3)

    assert frame[:2] == b"\xff\xfe"
    assert frame[2:5] == bytes((48, 0, 207))
    assert int.from_bytes(frame[5:7], "little") == CMD_VEL_TOPIC
    assert struct.unpack("<6d", frame[7:-1]) == (
        0.1,
        -0.2,
        0.0,
        0.0,
        0.0,
        0.3,
    )
    assert (sum(frame[5:7]) + sum(frame[7:])) & 0xFF == 0xFF


def test_decoder_handles_fragmented_and_concatenated_frames():
    first = encode_frame(RAW_VEL_TOPIC, struct.pack("<3f", 0.1, -0.2, 0.3))
    second = encode_frame(42, b"board")
    decoder = FrameDecoder()

    assert decoder.feed(b"noise" + first[:4]) == []
    assert decoder.feed(first[4:] + second) == [
        (RAW_VEL_TOPIC, struct.pack("<3f", 0.1, -0.2, 0.3)),
        (42, b"board"),
    ]


def test_decoder_resynchronizes_after_corrupt_frame():
    corrupt = bytearray(encode_frame(1, b"bad"))
    corrupt[-1] ^= 0x01
    valid = encode_frame(2, b"ok")
    decoder = FrameDecoder()

    assert decoder.feed(bytes(corrupt) + valid) == [(2, b"ok")]


def test_decode_raw_vel_matches_expected_layout():
    payload = struct.pack("<3f", 0.4, -0.1, 0.2)
    assert decode_raw_vel(payload) == pytest.approx((0.4, -0.1, 0.2))


def test_decode_raw_imu_matches_expected_layout():
    payload = struct.pack(
        "<9d",
        0.0,
        0.1,
        9.7,
        0.01,
        0.02,
        0.03,
        1.0,
        2.0,
        3.0,
    )
    frame = encode_frame(RAW_IMU_TOPIC, payload)
    decoded = FrameDecoder().feed(frame)
    assert len(decoded) == 1
    linear_acceleration, angular_velocity, magnetic_field = decode_raw_imu(
        decoded[0][1]
    )
    assert linear_acceleration == (0.0, 0.1, 9.7)
    assert angular_velocity == (0.01, 0.02, 0.03)
    assert magnetic_field == (1.0, 2.0, 3.0)
