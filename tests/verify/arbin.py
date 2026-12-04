"""Test helpers: AccurateRip .bin files, and verifying a whole rip at once."""

from __future__ import annotations

import struct

from discproof.drive.toc import Toc
from discproof.verify.accuraterip import ArResponse
from discproof.verify.verify import ArReport, IncrementalVerifier


def build_ar_bin(responses: list[ArResponse]) -> bytes:
    """Inverse of :func:`~discproof.verify.accuraterip.parse_ar_bin`."""
    out = bytearray()
    for r in responses:
        out += struct.pack("<BIII", r.track_count, r.id1, r.id2, r.cddb)
        for e in r.tracks:
            out += struct.pack("<BII", e.confidence, e.crc, e.crc450)
    return bytes(out)


def verify_rip(toc: Toc, tracks: dict[int, bytes], responses: list[ArResponse] | None) -> ArReport:
    """Verify ripped tracks (offset-corrected PCM by track number) in disc order."""
    v = IncrementalVerifier(toc, responses)
    for n in sorted(tracks):
        v.add(n, tracks[n])
    return v.finish()
