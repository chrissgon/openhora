#!/usr/bin/env python3
"""Aggregate the exported facts files of videos into one figure per token of the video identity.

Reads `<facts folder>/<id>.json` (the copies `reference-export` writes) and `../references/tokens.json` (the closed token list). Prints, per token, how many
videos carry it, its median and quartiles, where it comes from (`own` or `reference`), whether it is `measured` or `unknown`, whether the videos split in
two groups on it (`split`), and whether the own and the reference medians are apart by more than the references' own spread (`gap`). No model, no network; standard library only. A string anywhere in a file other than a closed word is never echoed: the file is skipped.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

TOKENS_FILE = Path(__file__).resolve().parent.parent / "references" / "tokens.json"
KINDS = ("own", "reference")
STAMP = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
_ASPECT = ["9:16", "4:5", "1:1", "16:9", "other"]
_SPEECH = ["subtitles", "unknown"]
# The strings a facts file may hold, by path (a list's items end in `[]`): the closed words of `reference-export`. Any other string is unexpected text.
ALLOWED = {
    "kind": {"enum": list(KINDS)},
    "reference": {"pattern": r"^[0-9a-f]{16}$"},
    "platform": {"pattern": r"^[a-z0-9]+(-[a-z0-9]+)*$"},
    "measured_at": {"pattern": STAMP},
    "exported_at": {"pattern": STAMP},
    "source.aspect": {"enum": _ASPECT},
    "source.upload_date": {"pattern": r"^[0-9]{8}$"},
    "source.subtitles": {"enum": ["manual", "auto", "none"]},
    "speech.method": {"enum": _SPEECH},
    "format.method": {"enum": _SPEECH},
    "cuts.method": {"enum": ["ffmpeg:scdet", "not_fetched"]},
    "transitions.method": {"enum": ["heuristic:scdet-profile", "not_fetched"]},
    "motion.method": {"enum": ["ffmpeg:tblend", "not_fetched"]},
    "zoom.method": {"enum": ["ffmpeg:vidstabdetect", "unknown", "not_fetched"]},
    "colour.method": {"enum": ["ffmpeg:signalstats", "not_fetched"]},
    "colour.palette[]": {"pattern": r"^#[0-9a-f]{6}$"},
    "audio.method": {"enum": ["deep-filter:residual+ebur128", "not_fetched", "unknown"]},
    "captions_on_screen.method": {"enum": ["heuristic:edge-band", "unknown", "not_fetched"]},
}
KEY = re.compile(r"^[a-z0-9_]+$")
FILE_ID = re.compile(r"^[0-9a-f]{16}$")


def load_tokens(path: Path = TOKENS_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _is_number(value) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _walk_strings(value, path: str):
    """The first string (or key) of a facts file that is not a closed word, as its path; None when every one is."""
    if isinstance(value, str):
        rule = ALLOWED.get(path)
        if rule is None:
            return path or "(top)"
        if "enum" in rule:
            return None if value in rule["enum"] else path
        return None if re.search(rule["pattern"], value) else path
    if isinstance(value, list):
        for item in value:
            bad = _walk_strings(item, path + "[]")
            if bad:
                return bad
    elif isinstance(value, dict):
        for key, item in value.items():
            if not KEY.match(key):
                return path or "(key)"
            bad = _walk_strings(item, f"{path}.{key}" if path else key)
            if bad:
                return bad
    return None


def _dig(data: dict, path: list):
    for key in path:
        if not isinstance(data, dict) or key not in data:
            return None
        data = data[key]
    return data


def read_video(path: Path):
    """(record, None) for a usable file, (None, reason) for a file to skip."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "not JSON"
    if not isinstance(data, dict):
        return None, "not a JSON object"
    if type(data.get("schema_version")) is not int or data.get("schema_version") != 1:
        return None, "schema_version is not 1"
    if data.get("kind") not in KINDS:
        return None, "kind is not own or reference"
    if _walk_strings(data, ""):
        return None, "unexpected text in a field that holds a closed word"
    return data, None


def _value_of(video: dict, token: dict):
    """(present, value) of a token in one video. Raises ValueError for a value of the wrong type."""
    method_path = token.get("method_path")
    if method_path and _dig(video, method_path) in ("not_fetched", "unknown"):
        return False, None
    raw = _dig(video, token["path"])
    if token["type"] == "boolean":
        if raw is None:
            return False, None
        if type(raw) is not bool:
            raise ValueError("not a boolean")
        return True, raw
    if raw is None:
        return False, None
    if not _is_number(raw) or type(raw) is bool:
        raise ValueError("not a number")
    if raw < 0 and not token.get("signed"):
        raise ValueError("negative")
    if token["type"] == "share":
        total = _dig(video, token["denominator"])
        if total is None:
            return False, None
        if not _is_number(total) or type(total) is bool:
            raise ValueError("not a number")
        if total < 0:
            raise ValueError("negative")
        if total == 0:
            return False, None
        if raw > total:
            raise ValueError("above")
        return True, raw / total
    return True, raw


def percentile(sorted_values: list, q: float) -> float:
    """The inclusive quantile (linear between neighbours) of an ordered, non-empty list."""
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * q
    low = int(math.floor(position))
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (position - low)


def _round(value: float) -> float:
    """Two decimals, halves rounded up (never the float's own rounding of a half)."""
    return float(Decimal(repr(float(value))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) + 0.0


def find_split(pairs: list, split_min=0.0):
    """pairs: [(id, value)]. The split of the videos in two groups, or None. A cut between two neighbours is a split when each side keeps at least 2 videos,
    max(the lower side's largest value, the smallest positive value of the token or 1e-9) times 2 is at most the upper side's smallest (a lower side of zeros is
    compared through that smallest positive value), and the upper's smallest is above the lower's largest; of several the one with the largest ratio of the
    upper smallest to that same maximum wins. The cut also needs upper smallest minus lower largest of at least `split_min` (the token's, from tokens.json)."""
    if len(pairs) < 4:
        return None
    ordered = sorted(pairs, key=lambda p: (p[1], p[0]))
    positives = [v for _, v in ordered if v > 0]
    floor = min(positives) if positives else 1e-9
    best = None
    for i in range(2, len(ordered) - 1):
        lower_max, upper_min = ordered[i - 1][1], ordered[i][1]
        base = max(lower_max, floor)
        if not (base * 2 <= upper_min and upper_min > lower_max and upper_min - lower_max >= split_min - 1e-9):
            continue
        ratio = upper_min / base
        if best is None or ratio > best[0]:
            best = (ratio, i)
    if best is None:
        return None
    i = best[1]
    lower, upper = ordered[:i], ordered[i:]
    median = lambda group: _round(percentile(sorted(v for _, v in group), 0.5))
    return {"lower": [x for x, _ in lower], "upper": [x for x, _ in upper], "lower_median": median(lower), "upper_median": median(upper)}


def _stats(values: list):
    ordered = sorted(values)
    return (_round(percentile(ordered, 0.5)), _round(percentile(ordered, 0.25)), _round(percentile(ordered, 0.75)))


def aggregate(folder: Path, only=None, tokens_file: Path = TOKENS_FILE) -> dict:
    spec = load_tokens(tokens_file)
    minimum = spec["minimum_videos"]
    skipped = []
    videos = {}
    for entry in sorted(folder.iterdir(), key=lambda p: p.name):
        if entry.name.startswith(".") or not entry.is_file():
            continue
        if entry.suffix != ".json":
            skipped.append({"file": entry.name, "reason": "not a .json file"})
            continue
        if not FILE_ID.match(entry.stem):
            skipped.append({"file": entry.name, "reason": "the file name is not a 16-character id"})
            continue
        record, reason = read_video(entry)
        if record is None:
            skipped.append({"file": entry.name, "reason": reason})
            continue
        videos[entry.stem] = record
    if only is not None:
        missing = [i for i in only if i not in videos]
        if missing:
            raise KeyError(", ".join(missing))
        videos = {i: v for i, v in videos.items() if i in only}
    per_token = {}
    bad_files = {}
    for token in spec["tokens"]:
        rows = []
        for vid, video in videos.items():
            if vid in bad_files:
                continue
            try:
                present, value = _value_of(video, token)
            except ValueError:
                why = str(sys.exc_info()[1])
                if why == "negative":
                    bad_files[vid] = f"{token['key']} is negative"
                elif why == "above":
                    bad_files[vid] = f"{token['key']} is above its total ({'.'.join(token['denominator'])})"
                else:
                    bad_files[vid] = f"{token['key']} is not a {'boolean' if token['type'] == 'boolean' else 'number'} where one belongs"
                continue
            if present:
                rows.append((vid, video["kind"], value))
        per_token[token["key"]] = rows
    if bad_files:
        for vid, why in sorted(bad_files.items()):
            skipped.append({"file": vid + ".json", "reason": why})
            del videos[vid]
        return _again(videos, skipped, spec, minimum, only)
    return _build(videos, skipped, spec, minimum, only, per_token)


def _again(videos, skipped, spec, minimum, only):
    per_token = {}
    for token in spec["tokens"]:
        rows = []
        for vid, video in videos.items():
            present, value = _value_of(video, token)
            if present:
                rows.append((vid, video["kind"], value))
        per_token[token["key"]] = rows
    return _build(videos, skipped, spec, minimum, only, per_token)


def _method(videos: dict, token: dict, ids: list):
    path = token.get("method_path")
    if not path:
        return "metadata"
    words = [_dig(videos[i], path) for i in ids]
    words = [w for w in words if isinstance(w, str) and w not in ("not_fetched", "unknown")]
    if not words:
        return None
    return max(sorted(set(words)), key=words.count)


def _build(videos, skipped, spec, minimum, only, per_token) -> dict:
    counts = {k: sum(1 for v in videos.values() if v["kind"] == k) for k in KINDS}
    out = {}
    for token in spec["tokens"]:
        key = token["key"]
        rows = per_token[key]
        by_kind = {k: [(vid, val) for vid, kind, val in rows if kind == k] for k in KINDS}
        if len(by_kind["own"]) >= minimum:
            source = "own"
        elif len(by_kind["reference"]) >= minimum:
            source = "reference"
        else:
            source = None
        used = by_kind[source] if source else [(vid, val) for vid, _, val in rows]
        boolean = token["type"] == "boolean"
        entry = {"n": len(used), "source": source, "status": "measured" if source else "unknown", "unit": token["unit"], "method": None,
                 "median": None, "p25": None, "p75": None, "true_count": None, "value": None, "own_n": len(by_kind["own"]),
                 "reference_n": len(by_kind["reference"]), "own_median": None, "reference_median": None, "reference_spread": None, "gap": False,
                 "split": None}
        for kind in KINDS:
            if by_kind[kind]:
                numbers = [(1 if v else 0) if boolean else v for _, v in by_kind[kind]]
                entry[kind + "_median"] = sum(numbers) if boolean else _stats(numbers)[0]
        if not boolean and len(by_kind["reference"]) >= minimum:
            _, low, high = _stats([v for _, v in by_kind["reference"]])
            entry["reference_spread"] = _round(high - low)
            entry["gap"] = bool(source == "own" and abs(entry["own_median"] - entry["reference_median"]) > entry["reference_spread"])
        if source:
            entry["method"] = _method(videos, token, [vid for vid, _ in used])
            if boolean:
                entry["true_count"] = sum(1 for _, v in used if v)
                entry["value"] = entry["true_count"]
            else:
                entry["median"], entry["p25"], entry["p75"] = _stats([v for _, v in used])
                entry["value"] = entry["median"]
                entry["split"] = find_split(used, token["split_min"]) if token.get("split_min") is not None else None
        out[key] = entry
    return {"schema_version": 1, "files": counts, "only": sorted(only) if only is not None else None, "skipped": skipped, "tokens": out}


def as_text(result: dict) -> str:
    lines = [f"videos: own {result['files']['own']}, reference {result['files']['reference']}"]
    for item in result["skipped"]:
        lines.append(f"skipped {item['file']}: {item['reason']}")
    for key, t in result["tokens"].items():
        if t["status"] == "unknown":
            lines.append(f"{key}: unknown (n={t['n']}, own {t['own_n']}, reference {t['reference_n']})")
            continue
        figure = f"{t['true_count']} true" if t["true_count"] is not None else f"median {t['median']} (p25 {t['p25']}, p75 {t['p75']})"
        extra = (" SPLIT" if t["split"] else "") + (" GAP" if t["gap"] else "")
        lines.append(f"{key}: {figure} source {t['source']} n={t['n']}{extra}")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Aggregate the exported facts files into the tokens of the video identity (no model, no network).")
    parser.add_argument("--facts", required=True, help="the folder of exported facts files, <id>.json each")
    parser.add_argument("--only", help="comma-separated ids: recompute on these videos only")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    args = parser.parse_args(argv)
    folder = Path(args.facts)
    if not folder.is_dir():
        print(f"aggregate_facts: {args.facts} is not a folder", file=sys.stderr)
        return 2
    only = None
    if args.only is not None:
        only = [i.strip() for i in args.only.split(",") if i.strip()]
        if not only:
            print("aggregate_facts: --only names no id", file=sys.stderr)
            return 2
    try:
        result = aggregate(folder, only)
    except KeyError as e:
        print(f"aggregate_facts: no usable facts file for these ids: {e.args[0]}", file=sys.stderr)
        return 2
    print(as_text(result) if args.format == "text" else json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
