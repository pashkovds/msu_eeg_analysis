from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

import pandas as pd

CHANNEL_RE = re.compile(r"(\d+)")


def normalize_channel(value: object) -> str | None:
    """Turn 'ch 7', 'CH07', 7 into 'CH7'."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip().upper()
    if not text or text == "NAN":
        return None
    match = CHANNEL_RE.search(text)
    if not match:
        return None
    return f"CH{int(match.group(1))}"


def parse_channel_list(value: object) -> list[str]:
    """Parse a comma-separated bad-channel cell from the Excel catalogs."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return []
    channels: list[str] = []
    seen: set[str] = set()
    for part in text.replace(";", ",").split(","):
        name = normalize_channel(part)
        if name and name not in seen:
            channels.append(name)
            seen.add(name)
    return channels


def unique_keep_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            out.append(value)
    return out


def good_channels(
    available: Sequence[str],
    bad: Sequence[str],
    target: Sequence[str] | None = None,
) -> list[str]:
    available_norm = {normalize_channel(ch): ch for ch in available}
    bad_set = {normalize_channel(ch) for ch in bad}
    wanted = list(target) if target is not None else list(available_norm)
    selected: list[str] = []
    for name in wanted:
        key = normalize_channel(name)
        if key is None or key in bad_set:
            continue
        original = available_norm.get(key)
        if original is not None:
            selected.append(original)
    return unique_keep_order(selected)
