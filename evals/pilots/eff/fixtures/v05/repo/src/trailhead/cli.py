"""The command line: python -m trailhead.cli list <hikes file>."""

import argparse
import sys

from trailhead.catalog import load_hikes


def hike_line(hike):
    return "%s  %s  %.1f km  (%s)" % (hike.day, hike.name, hike.distance_km, hike.leader)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="trailhead")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="list the hikes in date order")
    listing.add_argument("path", help="the hikes file")
    args = parser.parse_args(argv)
    for hike in sorted(load_hikes(args.path), key=lambda h: h.day):
        print(hike_line(hike))
    return 0


if __name__ == "__main__":
    sys.exit(main())
