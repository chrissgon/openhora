"""The `toolshed` command: `toolshed --tools <file> --loans <file> <subcommand>`."""

import argparse
import sys

from toolshed.export import write_export
from toolshed.store import load_loans, load_tools


def tools_lines(tools, loans):
    """`tools`: one line per tool, `<code>  <name>  <in | out>`."""
    out = {loan.tool for loan in loans if loan.returned_on is None}
    return ["%s  %s  %s" % (tool.code, tool.name, "out" if tool.code in out else "in") for tool in tools]


def main(argv, out=None):
    out = out or sys.stdout
    parser = argparse.ArgumentParser(prog="toolshed")
    parser.add_argument("--tools", required=True)
    parser.add_argument("--loans", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("tools", help="list the tools, in or out")
    export = sub.add_parser("export", help="write the loans export")
    export.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    tools, loans = load_tools(args.tools), load_loans(args.loans)
    if args.command == "export":
        write_export(args.out, tools, loans)
        return 0
    for line in tools_lines(tools, loans):
        print(line, file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
