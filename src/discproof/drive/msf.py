"""Conversions between LBA, MSF (minutes:seconds:frames) and BCD."""

from __future__ import annotations

from discproof.drive.constants import FRAMES_PER_SECOND, MSF_OFFSET


def msf_to_frames(m: int, s: int, f: int) -> int:
    """Minutes, seconds and frames to a count of frames (sectors)."""
    return (m * 60 + s) * FRAMES_PER_SECOND + f


def frames_to_msf(frames: int) -> tuple[int, int, int]:
    """A count of frames (sectors, >= 0) to minutes, seconds and frames."""
    if frames < 0:
        raise ValueError(f"{frames} frames is negative")
    m, rest = divmod(frames, 60 * FRAMES_PER_SECOND)
    s, f = divmod(rest, FRAMES_PER_SECOND)
    return m, s, f


def msf_to_lba(m: int, s: int, f: int) -> int:
    """Absolute MSF (as stored in the TOC) to LBA. 00:02:00 -> 0."""
    return msf_to_frames(m, s, f) - MSF_OFFSET


def lba_to_msf(lba: int) -> tuple[int, int, int]:
    """LBA to absolute MSF. 0 -> (0, 2, 0)."""
    if lba + MSF_OFFSET < 0:
        raise ValueError(f"LBA {lba} is before the start of the disc")
    return frames_to_msf(lba + MSF_OFFSET)


def frames_to_timestamp(frames: int) -> str:
    """Duration/relative position in sectors to ``m:ss.ff`` (EAC log style)."""
    m, s, f = frames_to_msf(abs(frames))
    return f"{'-' if frames < 0 else ''}{m}:{s:02d}.{f:02d}"


def frames_to_cue(frames: int) -> str:
    """Position in sectors to a CUE sheet's ``mm:ss:ff``."""
    m, s, f = frames_to_msf(frames)
    return f"{m:02d}:{s:02d}:{f:02d}"


def frames_to_length(frames: int) -> str:
    """Duration in sectors to ``m:ss`` (whole seconds, for the track list)."""
    m, s, _ = frames_to_msf(frames)
    return f"{m}:{s:02d}"


def bcd_to_int(value: int) -> int:
    hi, lo = value >> 4, value & 0x0F
    if hi > 9 or lo > 9:
        raise ValueError(f"0x{value:02x} is not valid BCD")
    return hi * 10 + lo


def int_to_bcd(value: int) -> int:
    if not 0 <= value <= 99:
        raise ValueError(f"{value} cannot be encoded as one BCD byte")
    return (value // 10) << 4 | value % 10
