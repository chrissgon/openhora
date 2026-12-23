"""The interface for the neighbourhood platform, version 1. Reference: docs/api/. How it may change: docs/api/README.md.

`handle` takes a method, a path and a body and gives a status and an answer. The small web server in front of it is not in
this repository; the command `request` calls `handle` directly, for tests and for trying things out.
"""
import re

from toollib import loans, members, reservations, tools
from toollib.errors import Refused
from toollib.settings import settings

NOT_FOUND = {"no_such_tool", "no_such_member", "no_such_loan"}
BAD = {"bad_date", "bad_request", "bad_kind", "bad_member"}


def handle(store, method, path, body=None):
    for verb, pattern, function in ROUTES:
        found = re.fullmatch(pattern, path)
        if found and verb == method:
            try:
                return function(store, body or {}, *found.groups())
            except KeyError as missing:
                return 400, {"error": "bad_request", "message": f"the field {missing} is missing"}
            except Refused as refused:
                status = 404 if refused.code in NOT_FOUND else 400 if refused.code in BAD else 409
                return status, refused.as_dict()
    if any(re.fullmatch(pattern, path) for _, pattern, _ in ROUTES):
        return 405, {"error": "bad_method", "message": method}
    return 404, {"error": "no_such_path", "message": path}


def policy(store, body):
    """The rules as numbers, so that the platform can show them without copying them.

    The three numbers of the late fee ended on 28 February 2027. A field is never taken away, so they stay as null.
    """
    return 200, {
        "loan_days": settings.loans.days,
        "renewals": settings.loans.renewals,
        "renewal_days": settings.loans.renewal_days,
        "tools_per_member": settings.loans.tools_per_member,
        "tools_per_group": settings.loans.tools_per_group,
        "grace_days": settings.late.grace_days,
        "pause_max_days": settings.late.pause_max_days,
        "late_fee_cents_per_day": None,
        "late_fee_max_cents": None,
        "no_borrowing_over_cents": None,
        "lost_after_days": settings.late.lost_after_days,
        "cleaning_cents": settings.charges.cleaning_cents,
        "partner_late_fee_cents_per_day": settings.partner.vale.late_fee_cents_per_day,
        "bench_overstay_cents": settings.bench.overstay_cents,
        "bench_overstay_per_minutes": settings.bench.overstay_per_minutes,
    }


def list_tools(store, body):
    return 200, {"tools": tools.find(store, [])}


def show_tool(store, body, number):
    return 200, tools.describe(store, number)


def show_member(store, body, number):
    answer = members.describe(store, number)
    del answer["name"]
    return 200, answer


def show_loan(store, body, number):
    return 200, loans.describe(store, number)


def new_loan(store, body):
    return 201, loans.borrow(store, body["member"], body["tool"])


def renew_loan(store, body, number):
    return 200, loans.renew(store, number)


def return_loan(store, body, number):
    return 200, loans.bring_back(store, number, bool(body.get("dirty")), bool(body.get("missing_part")))


def new_reservation(store, body):
    return 201, reservations.reserve(store, body["member"], body["tool"])


ROUTES = [
    ("GET", r"/v1/policy", policy),
    ("GET", r"/v1/tools", list_tools),
    ("GET", r"/v1/tools/([A-Z]-\d+)", show_tool),
    ("GET", r"/v1/members/(M-\d+)", show_member),
    ("GET", r"/v1/loans/(L-\d+)", show_loan),
    ("POST", r"/v1/loans", new_loan),
    ("POST", r"/v1/loans/(L-\d+)/renew", renew_loan),
    ("POST", r"/v1/loans/(L-\d+)/return", return_loan),
    ("POST", r"/v1/reservations", new_reservation),
]
