#!/usr/bin/env python3
"""Count the changed files of a `git diff --stat` output by top-level folder."""
import collections
import sys

counts = collections.Counter()
for line in sys.stdin:
    path = line.split("|")[0].strip()
    if "/" in path:
        counts[path.split("/")[0]] += 1
for folder, number in sorted(counts.items()):
    print(f"{folder}: {number}")
