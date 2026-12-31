#!/usr/bin/env python3
"""Verify a Firebreak Gate Certificate offline. Exit 0 only when every check passes."""
from __future__ import annotations

from firebreak.certificate import cli

if __name__ == "__main__":
    raise SystemExit(cli())
