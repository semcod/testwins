#!/usr/bin/env python3
"""Rewrite the committed JSON Schemas from the report models.

The models are the single source; `tests/test_reports.py` fails when a committed
file no longer matches them.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testwins.reports import write_schemas


if __name__ == '__main__':
    for written in write_schemas():
        print(written)
