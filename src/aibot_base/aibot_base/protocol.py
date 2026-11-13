"""Encoding and decoding helpers for the motor board's rosserial frames."""

import struct


SYNC = b"\xff\xfe"
TIME_TOPIC = 10
CMD_VEL_TOPIC = 101
RAW_VEL_TOPIC = 125
RAW_IMU_TOPIC = 126
MAX_PAYLOAD_LENGTH = 1024


def encode_frame(topic_id: int, payload: bytes) -> bytes:
    if not 0 <= topic_id <= 0xFFFF:
        raise ValueError("topic_id must fit in uint16")
    if len(payload) > MAX_PAYLOAD_LENGTH:
        raise ValueError("payload exceeds the supported rosserial frame size")

    length = len(payload)
    length_low, length_high = length & 0xFF, length >> 8
    topic_low, topic_high = topic_id & 0xFF, topic_id >> 8
    length_checksum = 0xFF - ((length_low + length_high) & 0xFF)
    data_checksum = 0xFF - (
        (topic_low + topic_high + sum(payload)) & 0xFF
    )
    return (
        SYNC
        + bytes((length_low, length_high, length_checksum, topic_low, topic_high))
        + payload
        + bytes((data_checksum,))
    )


def encode_twist(linear_x: float, linear_y: float, angular_z: float) -> bytes:
    """Encode the board's geometry_msgs/Twist topic (ID 101)."""
    payload = struct.pack(
        "<6d", linear_x, linear_y, 0.0, 0.0, 0.0, angular_z
    )
    return encode_frame(CMD_VEL_TOPIC, payload)


def decode_raw_vel(payload: bytes) -> tuple[float, float, float]:
    """Decode the board raw_vel payload (linear_x, linear_y, angular_z)."""
    if len(payload) != 12:
        raise ValueError(f"raw_vel payload length must be 12 bytes, got {len(payload)}")
    return struct.unpack("<3f", payload)


def decode_raw_imu(
    payload: bytes,
) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    """Decode the board raw_imu payload (accel, gyro, magnetometer)."""
    if len(payload) != 72:
        raise ValueError(f"raw_imu payload length must be 72 bytes, got {len(payload)}")
    values = struct.unpack("<9d", payload)
    linear_acceleration = values[0:3]
    angular_velocity = values[3:6]
    magnetic_field = values[6:9]
    return linear_acceleration, angular_velocity, magnetic_field


class FrameDecoder:
    """Incrementally decode and checksum rosserial frames."""

    def __init__(self) -> None:
        self._buffer = bytearray()

    def feed(self, data: bytes) -> list[tuple[int, bytes]]:
        self._buffer.extend(data)
        frames: list[tuple[int, bytes]] = []

        while True:
            sync_index = self._buffer.find(SYNC)
            if sync_index < 0:
                # Keep a trailing 0xff because it may start the next frame.
                keep_sync_prefix = self._buffer[-1:] == SYNC[:1]
                self._buffer[:] = (
                    self._buffer[-1:] if keep_sync_prefix else b""
                )
                break
            if sync_index:
                del self._buffer[:sync_index]
            if len(self._buffer) < 7:
                break

            length_low, length_high, length_checksum = self._buffer[2:5]
            if (length_low + length_high + length_checksum) & 0xFF != 0xFF:
                del self._buffer[0]
                continue
            payload_length = length_low | (length_high << 8)
            if payload_length > MAX_PAYLOAD_LENGTH:
                del self._buffer[0]
                continue

            frame_length = payload_length + 8
            if len(self._buffer) < frame_length:
                break

            topic_low, topic_high = self._buffer[5:7]
            payload = bytes(self._buffer[7 : 7 + payload_length])
            data_checksum = self._buffer[7 + payload_length]
            if (
                topic_low + topic_high + sum(payload) + data_checksum
            ) & 0xFF != 0xFF:
                del self._buffer[0]
                continue

            topic_id = topic_low | (topic_high << 8)
            frames.append((topic_id, payload))
            del self._buffer[:frame_length]

        return frames
