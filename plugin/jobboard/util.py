"""Shared time helpers (all times are local, with offset)."""
import datetime as dt
import os

NOW = dt.datetime.now().astimezone()
TZ = NOW.tzinfo


def iso(t):
    return t.isoformat(timespec='seconds') if t else None


def hours(a, b):
    return round((b - a).total_seconds() / 3600.0, 1) if a and b else None


def mtime(path):
    return dt.datetime.fromtimestamp(os.path.getmtime(path), TZ) if os.path.exists(path) else None


def tail(path, nbytes=8000):
    if not os.path.exists(path):
        return ''
    with open(path, 'rb') as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - nbytes))
        return f.read().decode('utf-8', 'replace')
