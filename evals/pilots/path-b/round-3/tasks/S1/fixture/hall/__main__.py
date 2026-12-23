"""Lets ``python3 -m hall`` start the command line."""

import sys

from hall.cli import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
