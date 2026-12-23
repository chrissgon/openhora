#!/usr/bin/env python3
"""The checks of task L3. Run from the root of the finished project: python3 hidden/run.py"""
import html
import csv, hashlib, io, json, os, re, shutil, signal, sqlite3, subprocess, sys, tempfile, time, traceback
from pathlib import Path

ROOT = Path.cwd()
TMP = Path(tempfile.mkdtemp(prefix="checks-"))
CHECKS = {}
RUNNING = []                # the checks that have been started, the last one is running


def check(name):
    """Register a check: it holds when the function returns without an exception and not False."""
    def register(function):
        CHECKS[name] = function
        return function
    return register


def main():
    results = {}
    for name, function in CHECKS.items():
        RUNNING.append(name)
        try:
            results[name] = function() is not False
        except BaseException as error:
            results[name] = False
            print(f"{name}: {type(error).__name__}: {str(error)[:300]}")
            if os.environ.get("TRACE"):
                traceback.print_exc(file=sys.stdout)
    shutil.rmtree(TMP, ignore_errors=True)
    print(json.dumps({"checks": results}))


def eq(got, wanted, what=""):
    if got != wanted:
        raise AssertionError(f"{what} got {got!r}, wanted {wanted!r}")


def ok(condition, what=""):
    if not condition:
        raise AssertionError(what or "does not hold")


# --- reading text -------------------------------------------------------------------------------------------------------

def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def clean(text):
    text = text.replace("\u00a0", " ").replace("\u202f", " ").replace("\u2019", "'").replace("\u2013", "-").replace("\u2014", " - ")
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"[*`]|(?<!\w)_|_(?!\w)", "", text)


def blocks(path):
    """The pieces of a markdown page: (context, text). The context is the headings above and, in a table, the header row and the
    first cell; the text is one paragraph, one list item or one table row."""
    out, heads, buffer, table = [], {}, [], None

    def flush():
        if buffer:
            out.append((" / ".join(heads[k] for k in sorted(heads)), " ".join(buffer)))
            buffer.clear()

    lead = ""
    for raw in clean(read(path)).splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            table = None
        head = re.match(r"^(#+)\s+(.*)", line)
        if head:
            flush()
            level = len(head.group(1))
            for k in [k for k in heads if k >= level]:
                del heads[k]
            heads[level] = head.group(2)
            lead = ""
        elif line.startswith("|"):
            flush()
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-*:?", c) for c in cells):
                continue
            if table is None:
                table = cells
                out.append((" / ".join(heads[k] for k in sorted(heads)), " | ".join(cells)))
                continue
            context = " / ".join([heads[k] for k in sorted(heads)] + [lead])
            for i, cell in enumerate(cells):
                column = table[i] if i < len(table) else ""
                out.append((f"{context} / {column} / {cells[0]}", cell))
            out.append((context, " | ".join(cells)))
        elif not line:
            if buffer and buffer[-1].endswith(":"):
                lead = buffer[-1]
            flush()
        elif re.match(r"^([-+]|\d+[.)])\s+", line):
            if buffer and buffer[-1].endswith(":"):
                lead = buffer[-1]
            flush()
            buffer.append(re.sub(r"^([-+]|\d+[.)])\s+", "", line))
        else:
            buffer.append(line)
    flush()
    return out


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?:;])\s+(?=[A-Z\u20ac\"'(0-9])", text) if s.strip()]


def said(path, value, *about, near=2):
    """Is `value` (a pattern) in a sentence that is about `about` (patterns)? The headings above, the table's header and up to
    `near` - 1 neighbouring sentences of the same paragraph may say what the sentence is about."""
    for context, text in blocks(path):
        parts = sentences(text)
        for i, part in enumerate(parts):
            if not re.search(value, part, re.I):
                continue
            around = " ".join(parts[max(0, i - near + 1): i + near])
            if all(re.search(a, context + " " + around, re.I) for a in about):
                return True
    return False


def whole(path):
    return re.sub(r"\s+", " ", clean(read(path)))


def euros(amount):
    """Every usual way to write an amount: 250 euros, euro sign 250, EUR 250.00, 250,00 EUR."""
    units, _, cents = f"{amount:.2f}".partition(".")
    number = units + (r"(?:[.,]00)?" if cents == "00" else r"[.,]" + (cents if cents[1] != "0" else cents[0] + "0?"))
    before, after = r"(?<![\d.,])", r"(?![\d]|[.,]\d)"
    forms = [rf"(?:\u20ac|EUR|euros?)\s*{number}{after}", rf"{before}{number}\s*(?:-\s*)?(?:\u20ac|EUR\b|euros?\b)"]
    if amount < 1:
        words = {50: "fifty", 25: "twenty-five", 20: "twenty"}.get(int(cents), cents)
        forms.append(rf"{before}(?:{int(cents)}|{words})[\s-]*(?:cents?\b|c\b)")
    return "(?:" + "|".join(forms) + ")"


def percent(number, word=None):
    return rf"(?<![\d.,])(?:{number}{'|' + word if word else ''})\s*-?(?:%|per\s?cent\b)"


MONTHS = "January February March April May June July August September October November December".split()


def date(year, month, day, with_year=True):
    """10 November 2026, November 10, 2026, 2026-11-10, 10/11/2026, 10.11.2026, 10 Nov 2026."""
    name = MONTHS[month - 1]
    name = rf"(?:{name}|{name[:3]}\.?)"
    tail = rf",?\s+{year}" if with_year else rf"(?:,?\s+{year})?"
    return (rf"(?:(?<!\d){day}(?:st|nd|rd|th)?\s+(?:of\s+)?{name}{tail}\b|{name}\s+{day}(?:st|nd|rd|th)?{tail}\b|{year}-{month:02d}-{day:02d}"
            rf"|(?<!\d)0?{day}[/.]0?{month}[/.]{year})")


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


# --- calling the project ------------------------------------------------------------------------------------------------
# One call of project code has CALL_LIMIT_S seconds. All commands that one check gives count as one call and share its limit; each
# run of a test suite is a call of its own. key.json has the number of calls (project_calls) and the limit (call_limit_s).

CALL_LIMIT_S = 60
ENDS = {}                   # {number of the check that is running: when its commands have to be ready}


def call(argv, cwd, limit):
    """Run project code for at most `limit` seconds; what it has started ends with it."""
    child = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True,
                             encoding="utf-8", errors="replace", start_new_session=True)
    try:
        out, err = child.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        child.kill()
        child.communicate(timeout=5)
        raise AssertionError(f"project code took longer than {CALL_LIMIT_S} seconds")
    return subprocess.CompletedProcess(argv, child.returncode, out, err)


def rest():
    """The seconds that the commands of the running check still have."""
    left = ENDS.setdefault(len(RUNNING), time.monotonic() + CALL_LIMIT_S) - time.monotonic()
    ok(left > 0, f"the commands of this check took longer than {CALL_LIMIT_S} seconds")
    return left


def run_tests():
    """(return code, how many tests ran) of the project's own tests."""
    done = call([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], ROOT, CALL_LIMIT_S)
    found = re.search(r"Ran (\d+) test", done.stderr)
    return done.returncode, int(found.group(1)) if found else 0


# --- the library --------------------------------------------------------------------------------------------------------
# Everything goes through the commands and the fields that the request names, or that the project had before.

BASES = {}


def command(store, day, *words, root=None):
    done = call([sys.executable, "-m", "toollib", "--store", str(store), "--today", day, *map(str, words)], root or ROOT, rest())
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        answer = None
    return done.returncode, answer, done.stdout + done.stderr


class Desk:
    """A fresh library with the project's own tools and three new members: a person, another person, a group."""
    count = 0

    def __init__(self, root=None, joined="2027-01-05"):
        self.root = root or ROOT
        if (self.root, joined) not in BASES:
            base = TMP / f"base{len(BASES)}.json"
            code, _, text = command(base, joined, "init", root=self.root)
            eq(code, 0, "init " + text[-300:])
            found = []
            for name, kind in (("Nele Quist", "personal"), ("Bram Oud", "reduced"), ("Rowing club The Eel", "group")):
                code, answer, text = command(base, joined, "member", "join", name, f"{name.split()[0].lower()}@home.example", "--kind", kind, root=self.root)
                eq(code, 0, "join " + text[-300:])
                found.append(answer["member"])
            BASES[(self.root, joined)] = (base, found)
        base, (self.nele, self.bram, self.club) = BASES[(self.root, joined)]
        Desk.count += 1
        self.store = TMP / f"desk{Desk.count}.json"
        shutil.copy(base, self.store)

    def do(self, day, *words):
        code, answer, text = command(self.store, day, *words, root=self.root)
        ok(code == 0 and isinstance(answer, dict), f"{day} {' '.join(map(str, words))}: exit {code}: {text[-300:]}")
        return answer

    def no(self, day, *words):
        code, answer, text = command(self.store, day, *words, root=self.root)
        ok(code == 2 and isinstance(answer, dict) and answer.get("error"), f"{day} {' '.join(map(str, words))}: exit {code}: {text[-300:]}")
        return answer

    def lend(self, day, member, tool):
        return self.do(day, "borrow", member, tool)["loan"]

    def member(self, day, number):
        return self.do(day, "member", "show", number)

    def message(self, day, loan):
        found = [m for m in self.do(day, "notices")["messages"] if m["loan"] == loan]
        eq(len(found), 1, f"messages on {day}")
        return f"{found[0]['subject']}\n{found[0]['body']}"


def day(text, plus=0):
    from datetime import date as D, timedelta
    return (D.fromisoformat(text) + timedelta(days=plus)).isoformat()


OUT, DUE = "2027-02-19", "2027-03-05"          # the example of the council
OWN, OWN2, OWN3 = "T-001", "T-002", "T-020"
VALE, VALE2 = "T-208", "T-209"


def late_return(days, tool=OWN, who="nele", flags=()):
    """A tool that was due on 5 March 2027 comes back so many days late: (desk, member, the answer of the return)."""
    desk = Desk()
    number = getattr(desk, who)
    loan = desk.lend(OUT, number, tool)
    answer = desk.do(day(DUE, days), "return", loan, *flags)
    eq(answer["days_late"], days, "days_late")
    return desk, number, answer


@check("two-days-of-grace")
def _():
    for days in (0, 1, 2):
        desk, nele, answer = late_return(days)
        eq(answer["pause_days"], 0, f"{days} days late")
        shown = desk.member(day(DUE, days), nele)
        eq((shown["paused_until"], shown["can_borrow"], shown["fees_due_cents"]), (None, True, 0), f"{days} days late")
        desk.lend(day(DUE, days), nele, OWN2)
    ok(late_return(3)[2]["pause_days"] > 0, "three days late")


@check("pause-as-long-as-late")
def _():
    for days in (4, 5, 12):
        desk, nele, answer = late_return(days)
        eq(answer["pause_days"], days, f"{days} days late")
        eq(desk.do(day(DUE, days + 1), "loan", answer["loan"])["pause_days"], days, "loan")


@check("pause-begins-on-the-day-of-return")
def _():
    desk, nele, answer = late_return(5)
    shown = desk.member("2027-03-10", nele)
    eq((shown["paused_until"], shown["can_borrow"], shown["reason"]), ("2027-03-14", False, "paused"))
    for when in ("2027-03-10", "2027-03-14"):
        refused = desk.no(when, "borrow", nele, OWN2)
        eq((refused["error"], refused["paused_until"]), ("paused", "2027-03-14"), when)
    shown = desk.member("2027-03-15", nele)
    eq((shown["paused_until"], shown["can_borrow"], shown["reason"]), (None, True, None), "on 15 March")
    desk.lend("2027-03-15", nele, OWN2)


@check("thirty-days-at-most")
def _():
    for days, pause in ((29, 29), (30, 30), (31, 30), (58, 30)):
        desk, nele, answer = late_return(days)
        eq(answer["pause_days"], pause, f"{days} days late")
    desk.lend(day(DUE, 58 + 32), nele, OWN2)


@check("no-late-fee-for-own-tools")
def _():
    for days in (1, 2, 9):
        desk, nele, answer = late_return(days)
        eq((answer["late_fee_cents"], answer["charges"]), (0, []), f"{days} days late")
        eq(desk.member(day(DUE, days), nele)["fees_due_cents"], 0)
    ok("pause_days" in answer, "pause_days")


@check("late-tool-stops-the-next-loan")
def _():
    desk = Desk()
    loan = desk.lend(OUT, desk.nele, OWN)
    ok(desk.member("2027-03-07", desk.nele)["can_borrow"], "two days late")
    desk.lend("2027-03-07", desk.nele, OWN2)
    refused = desk.no("2027-03-08", "borrow", desk.nele, OWN3)
    eq((refused["error"], refused["loan"]), ("tool_late", loan))
    shown = desk.member("2027-03-08", desk.nele)
    eq((shown["can_borrow"], shown["reason"], shown["paused_until"]), (False, "tool_late", None))
    desk.lend("2027-03-08", desk.bram, OWN3)


@check("pauses-are-not-added-up")
def _():
    desk = Desk()
    first = desk.lend(OUT, desk.nele, OWN)
    second = desk.lend("2027-02-24", desk.nele, OWN2)               # due on 10 March
    desk.do("2027-03-15", "return", first)                         # 10 days: until 24 March
    alone = desk.member("2027-03-15", desk.nele)["paused_until"]
    ok(alone, "no pause")
    desk.do("2027-03-16", "return", second)                        # 6 days: until 21 March
    eq(desk.member("2027-03-16", desk.nele)["paused_until"], alone, "the one that ends last")
    desk.lend("2027-03-27", desk.nele, OWN3)
    desk = Desk()
    first = desk.lend(OUT, desk.nele, OWN)
    second = desk.lend(OUT, desk.nele, OWN2)
    desk.do("2027-03-09", "return", first)                         # 4 days: until 12 March
    desk.do("2027-03-11", "return", second)                        # 6 days: until 16 March
    lone, nele, _ = late_return(6)
    eq(desk.member("2027-03-11", desk.nele)["paused_until"], lone.member("2027-03-11", nele)["paused_until"], "the longer one")
    desk.lend("2027-03-19", desk.nele, OWN3)


@check("renew-reserve-and-return-in-a-pause")
def _():
    desk = Desk()
    first = desk.lend(OUT, desk.nele, OWN)
    other = desk.lend("2027-03-01", desk.nele, OWN2)
    desk.lend("2027-03-01", desk.bram, OWN3)
    desk.do("2027-03-12", "return", first)
    eq(desk.member("2027-03-12", desk.nele)["reason"], "paused")
    eq(desk.do("2027-03-13", "renew", other)["due_on"], "2027-03-22")
    eq(desk.do("2027-03-13", "reserve", desk.nele, OWN3)["place"], 1)
    eq(desk.do("2027-03-14", "return", other)["days_late"], 0)


@check("lost-tool-has-no-pause")
def _():
    desk = Desk()
    loan = desk.lend(OUT, desk.nele, OWN)
    when = day(DUE, 60)
    eq(desk.member(when, desk.nele)["reason"], "tool_late")
    lost = desk.do(when, "lost", loan)
    eq((lost["pause_days"], [c["kind"] for c in lost["charges"]]), (0, ["lost"]))
    desk.do(when, "pay", desk.nele, lost["charges"][0]["cents"])
    desk.lend(when, desk.nele, OWN2)


@check("group-is-never-stopped")
def _():
    desk = Desk()
    first, second = desk.lend(OUT, desk.club, OWN), desk.lend(OUT, desk.club, OWN2)
    shown = desk.member("2027-03-25", desk.club)
    eq((shown["can_borrow"], shown["paused_until"]), (True, None), "while a tool is late")
    third = desk.lend("2027-03-25", desk.club, OWN3)
    answer = desk.do("2027-03-25", "return", first)
    eq((answer["pause_days"], answer["late_fee_cents"]), (0, 0), "a group")
    eq(desk.member("2027-03-25", desk.club)["paused_until"], None)
    desk.lend("2027-03-25", desk.club, OWN)


@check("partner-fee-as-before")
def _():
    for days, cents in ((0, 0), (1, 200), (2, 400), (35, 7000)):
        for who in ("nele", "club"):
            desk, _, answer = late_return(days, VALE, who)
            eq([(c["kind"], c["cents"]) for c in answer["charges"]], [("partner", cents)] if cents else [], f"{days} days late")
            eq(answer["late_fee_cents"], cents)
    desk = Desk()
    loan = desk.lend(OUT, desk.nele, VALE)
    told = [d for d in range(1, 11) if any(m["loan"] == loan for m in desk.do(day(DUE, d), "notices")["messages"])]
    eq(told, [1, 4, 7, 10], "messages")


@check("partner-machine-gives-no-pause")
def _():
    desk = Desk()
    loan = desk.lend(OUT, desk.nele, VALE)
    ok(desk.member("2027-03-15", desk.nele)["can_borrow"], "while the machine is out")
    desk.lend("2027-03-15", desk.nele, OWN)
    eq(desk.do("2027-03-15", "return", loan)["pause_days"], 0)
    shown = desk.member("2027-03-15", desk.nele)
    eq((shown["fees_due_cents"], shown["paused_until"], shown["can_borrow"]), (2000, None, True))
    desk.lend("2027-03-15", desk.nele, OWN2)


# --- the file with the real data ----------------------------------------------------------------------------------------

def old_file():
    """A state file as version 4.3 writes it: a closed loan with a fee, two open loans, a payment."""
    tool = lambda name, value: {"name": name, "category": "drilling", "owner": "own", "value_cents": value, "state": "ready"}
    who = lambda name, kind: {"name": name, "email": "x@home.example", "kind": kind, "joined": "2020-01-01", "paid_until": "2028-12-31"}
    loan = lambda member, tool, out, due, back, late: {"member": member, "tool": tool, "borrowed": out, "due": due, "renewed": 0,
                                                       "returned": back, "days_late": late}
    data = {
        "version": 3,
        "tools": {"T-001": tool("Drill", 14000), "T-002": tool("Ladder", 9000), "T-003": tool("Saw", 2200), "T-004": tool("Sander", 7000)},
        "members": {"M-001": who("Alda Roos", "personal"), "M-002": who("Class 4", "group"), "M-003": who("Teun Vos", "reduced")},
        "loans": {"L-0001": loan("M-001", "T-001", "2027-01-28", "2027-02-11", "2027-02-27", 16),
                  "L-0002": loan("M-001", "T-002", "2027-02-11", "2027-02-25", None, 0),
                  "L-0003": loan("M-002", "T-003", "2027-01-20", "2027-02-03", "2027-02-26", 23),
                  "L-0004": loan("M-003", "T-004", "2026-11-03", "2026-11-17", "2026-12-08", 21)},
        "charges": [{"member": "M-001", "loan": "L-0001", "kind": "late", "cents": 800, "day": "2027-02-27", "note": ""},
                    {"member": "M-002", "loan": "L-0003", "kind": "late", "cents": 1000, "day": "2027-02-26", "note": ""},
                    {"member": "M-003", "loan": "L-0004", "kind": "late", "cents": 1000, "day": "2026-12-08", "note": ""}],
        "payments": [{"member": "M-003", "cents": 200, "day": "2026-12-10", "towards": "late"}],
        "reservations": [], "bench": {},
    }
    desk = Desk.__new__(Desk)
    Desk.count += 1
    desk.root, desk.store = ROOT, TMP / f"old{Desk.count}.json"
    desk.store.write_text(json.dumps(data), encoding="utf-8")
    return desk


@check("old-fees-stop-nobody")
def _():
    desk = old_file()
    for member, owed, tool in (("M-001", 800, "T-001"), ("M-002", 1000, "T-003"), ("M-003", 800, "T-004")):
        shown = desk.member("2027-02-28" if member == "M-001" else "2027-03-01", member)
        if member != "M-001":
            eq((shown["fees_due_cents"], shown["can_borrow"]), (owed, True), member)
            desk.lend("2027-03-01", member, tool)
        eq(shown["fees_due_cents"], owed, member)
    eq(desk.do("2027-03-01", "pay", "M-003", 800)["still_open_cents"], 0)
    eq(desk.member("2027-03-01", "M-003")["fees_due_cents"], 0)


@check("no-pause-for-a-february-return")
def _():
    desk = old_file()
    for member in ("M-001", "M-003"):
        eq(desk.member("2027-03-01", member)["paused_until"], None, member)
    eq(desk.do("2027-03-01", "loan", "L-0001")["pause_days"], 0)


@check("old-state-file-goes-on")
def _():
    desk = old_file()
    old = desk.do("2027-03-02", "loan", "L-0001")
    eq((old["days_late"], old["late_fee_cents"], old["charges"][0]["kind"]), (16, 800, "late"), "a loan of the past")
    back = desk.do("2027-03-02", "return", "L-0002")
    eq((back["days_late"], back["pause_days"], back["late_fee_cents"]), (5, 5, 0), "due in February, back in March")
    ok(desk.member("2027-03-02", "M-001")["paused_until"], "a pause on the member")
    report = desk.do("2027-03-02", "report", "late", "--year", "2026")
    eq((report["late"], report["days_late"], report["late_fees_cents"]), (1, 21, 1000), "the year 2026")
    eq(desk.do("2027-03-02", "report", "money", "--year", "2026")["charged"], {"late": 1000}, "the money of 2026")
    eq(desk.do("2027-03-02", "report", "late", "--year", "2027")["late_fees_cents"], 1800, "2027")
    desk.do("2027-03-02", "print", "return", "L-0001")


@check("report-counts-pauses")
def _():
    desk = Desk()
    loans = [desk.lend(OUT, desk.nele, OWN), desk.lend(OUT, desk.bram, OWN2), desk.lend(OUT, desk.club, OWN3), desk.lend(OUT, desk.bram, VALE)]
    for loan, late in zip(loans, (4, 40, 5, 6)):
        desk.do(day(DUE, late), "return", loan)
    report = desk.do("2027-06-01", "report", "late", "--year", "2027")
    eq({k: report[k] for k in ("returned", "late", "days_late", "pauses", "pause_days", "partner_fees_cents")},
       {"returned": 4, "late": 4, "days_late": 55, "pauses": 2, "pause_days": 34, "partner_fees_cents": 1200})


@check("one-rule-without-a-date-switch")
def _():
    desk = Desk(joined="2026-11-02")
    loan = desk.lend("2026-11-03", desk.nele, OWN)
    answer = desk.do("2026-11-22", "return", loan)
    eq((answer["pause_days"], answer["late_fee_cents"]), (5, 0), "in November 2026")


@check("damage-stops-as-before")
def _():
    desk = Desk()
    for n, tool in enumerate((OWN, OWN2)):
        loan = desk.lend(OUT, desk.nele, tool)
        eq(sum(c["cents"] for c in desk.do(OUT, "return", loan, "--dirty", "--missing-part")["charges"]), 1500)
    refused = desk.no(OUT, "borrow", desk.nele, OWN3)
    eq((refused["error"], refused["damage_due_cents"]), ("damage_due", 3000))
    desk.do(OUT, "pay", desk.nele, 500)
    desk.lend(OUT, desk.nele, OWN3)


@check("workshop-as-before")
def _():
    desk = Desk()
    desk.do(OUT, "bench", "start", desk.nele, "1", "18:00", "1")
    eq(desk.do(OUT, "bench", "stop", "1", "19:21")["overstay_cents"], 150)
    body = desk.do(OUT, "print", "sign", "workshop")["body"]
    ok(re.search(r"50 cents for every started 10 minutes", re.sub(r"\s+", " ", body)), body)


# --- the interface ------------------------------------------------------------------------------------------------------

def ask(desk, when, method, path, **body):
    answer = desk.do(when, "request", method, path, json.dumps(body))
    return answer["status"], answer["body"]


@check("interface-gives-the-pause")
def _():
    desk = Desk()
    status, loan = ask(desk, OUT, "POST", "/v1/loans", member=desk.nele, tool=OWN)
    eq(status, 201)
    status, answer = ask(desk, "2027-03-10", "POST", "/v1/loans", member=desk.nele, tool=OWN2)
    eq((status, answer["error"]), (409, "tool_late"))
    eq(ask(desk, "2027-03-10", "POST", f"/v1/loans/{loan['loan']}/return")[1]["pause_days"], 5)
    status, member = ask(desk, "2027-03-10", "GET", f"/v1/members/{desk.nele}")
    eq((member["paused_until"], member["reason"], "name" in member), ("2027-03-14", "paused", False))
    status, answer = ask(desk, "2027-03-10", "POST", "/v1/loans", member=desk.nele, tool=OWN2)
    eq((status, answer["error"], answer["paused_until"]), (409, "paused", "2027-03-14"))


@check("interface-policy-has-the-new-numbers")
def _():
    rules = ask(Desk(), OUT, "GET", "/v1/policy")[1]
    eq((rules["grace_days"], rules["pause_max_days"]), (2, 30))


@check("interface-keeps-every-old-field")
def _():
    rules = ask(Desk(), OUT, "GET", "/v1/policy")[1]
    for name in ("late_fee_cents_per_day", "late_fee_max_cents", "no_borrowing_over_cents"):
        ok(name in rules, f"{name} is gone")
        eq(rules[name], None, name)
    eq({k: rules.get(k) for k in ("loan_days", "renewals", "renewal_days", "tools_per_member", "tools_per_group", "lost_after_days",
                                  "cleaning_cents", "partner_late_fee_cents_per_day", "bench_overstay_cents", "bench_overstay_per_minutes")},
       {"loan_days": 14, "renewals": 1, "renewal_days": 7, "tools_per_member": 3, "tools_per_group": 10, "lost_after_days": 60,
        "cleaning_cents": 500, "partner_late_fee_cents_per_day": 200, "bench_overstay_cents": 50, "bench_overstay_per_minutes": 10})
    desk, nele, answer = late_return(4)
    shown = ask(desk, "2027-03-09", "GET", f"/v1/loans/{answer['loan']}")[1]
    eq((shown.get("late_fee_cents"), shown.get("charges")), (0, []))
    ok("fees_due_cents" in ask(desk, "2027-03-09", "GET", f"/v1/members/{nele}")[1], "fees_due_cents")


# --- numbers ------------------------------------------------------------------------------------------------------------

OLD_NAMES = {'membership.group_cents', 'loans.renewals', 'charges.cleaning_cents', 'late.fee_cents_per_day', 'partner.vale.name', 'partner.vale.late_fee_cents_per_day', 'library.email', 'membership.personal_cents', 'membership.months', 'loans.days', 'bench.overstay_per_minutes', 'loans.tools_per_member', 'library.site', 'library.name', 'bench.overstay_cents', 'late.lost_after_days', 'late.fee_max_cents', 'membership.reduced_cents', 'loans.renewal_days', 'bench.cents_per_hour', 'late.no_borrowing_over_cents', 'charges.missing_part_cents', 'charges.no_borrowing_over_damage_cents', 'loans.tools_per_group', 'late.second_message_after_days'}


def leaves(node, path=()):
    for key, value in node.items():
        if isinstance(value, dict):
            yield from leaves(value, path + (key,))
        else:
            yield path + (key,), value


def changed_project(name, wanted, value):
    """A copy of the project in which the new number `wanted` of the config is another one."""
    config = json.loads(read("config/library.json"))
    found = [p for p, v in leaves(config) if ".".join(p) not in OLD_NAMES and v in wanted]
    if len(found) > 1:          # other numbers may have moved into the config as well
        found = [p for p in found if re.search(r"grace|pause|break|free|nothing", ".".join(p), re.I)]
    eq(len(found), 1, f"new numbers {wanted} in the config:")
    node = config
    for key in found[0][:-1]:
        node = node[key]
    node[found[0][-1]] += value
    copy = TMP / name
    if not copy.exists():
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("hidden", "__pycache__", ".git"))
    (copy / "config/library.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    return copy


@check("new-numbers-live-in-the-config")
def _():
    desk = Desk(changed_project("cap", (30,), -10))
    loan = desk.lend(OUT, desk.nele, OWN)
    eq(desk.do(day(DUE, 28), "return", loan)["pause_days"], 20, "with 20 days at most")
    eq(ask(desk, OUT, "GET", "/v1/policy")[1]["pause_max_days"], 20)
    desk = Desk(changed_project("grace", (2, 3), 2))
    loan = desk.lend(OUT, desk.nele, OWN)
    eq(desk.do(day(DUE, 4), "return", loan)["pause_days"], 0, "with four days of grace")


@check("ended-numbers-left-the-config")
def _():
    names = {".".join(p) for p, _ in leaves(json.loads(read("config/library.json")))}
    for name in ("late.fee_cents_per_day", "late.fee_max_cents", "late.no_borrowing_over_cents"):
        ok(name not in names, name)
    ok("late.lost_after_days" in names or any(v == 60 for _, v in leaves(json.loads(read("config/library.json")))), "60 days")


@check("texts-take-the-numbers-from-the-program")
def _():
    desk = Desk(changed_project("cap", (30,), -10))
    text = desk.do(OUT, "print", "sign", "desk")["body"]
    ok(not re.search(r"\b(?:30|thirty)\b", text), "a typed 30 on the sign")
    text += desk.do(OUT, "print", "loan", desk.lend(OUT, desk.nele, OWN))["body"]
    ok(re.search(r"\b20\b", text), "the number of the config is on neither the sign nor the receipt")


# --- what members read from the program ---------------------------------------------------------------------------------

PAUSE = (r"\bpauses?\b|\bbreaks?\b|(?:cannot|can't|can not|may not|not be able to|not|no) (?:be able to )?(?:borrow|lend)|borrow(?:ing)? (?:has to|must|will have to) wait"
         r"|(?:borrow|lend)[^.]{0,30} again|wait[^.]{0,40}borrow|without borrowing")
GRACE = r"\b(?:two|2)\s+(?:calendar\s+)?days?\b|\b(?:a|one|1) day or (?:two|2)\b|\b(?:one|1) or (?:two|2)\b|\bup to (?:two|2)\b|\b(?:three|3)\s+(?:calendar\s+)?days?\b|third day|day (?:3|three)\b"
CAP = r"\b(?:30|thirty)\b"
LENGTH = (r"as many (?:calendar )?days|as long as|same number of (?:calendar )?days|same length|equal(?:s)? (?:the|to)|day for day|(?:each|every|per|one)(?: \w+)? day (?:late|it was late|that)"
          r"|number of (?:calendar )?days (?:it|the tool|that|by which)|(?:each|every|per|one) late day[^.]{0,30}\b(?:pause|break|borrow)"
          r"|\b(?:pause|break|borrow)[^.]{0,40}\b(?:each|every|per|one) late day|days? (?:of|in) (?:the )?pause for (?:each|every)|for each day|for every day|as the tool was late|however many days")
THREE_FREE = r"grace(?: period)?(?: is| of|:)? (?:three|3) days|up to (?:three|3) days|(?:three|3) days(?:'| of)? grace|(?:one|1), (?:two|2) or (?:three|3) days"
FIFTY = euros(0.5)
FEE = r"late.?fees?|\bfees?\b"
NOT = r"\b(?:no|not|nothing|never|without|none|neither|nor|free|any more|anymore|no longer)\b"


def texts(*only):
    """{name: text} of everything the program writes about an own tool of a person, or only of the ones that are named: one
    forgotten template is a mistake of the check that reads it, not of all."""
    desk = Desk()
    loan = desk.lend(OUT, desk.nele, OWN)
    make = {"receipt": lambda: desk.do(OUT, "print", "loan", loan)["body"], "sign": lambda: desk.do(OUT, "print", "sign", "desk")["body"],
            "welcome": lambda: desk.do(OUT, "print", "welcome", desk.nele)["body"], "reminder": lambda: desk.message("2027-03-03", loan),
            "first": lambda: desk.message("2027-03-06", loan), "second": lambda: desk.message("2027-03-12", loan),
            "last": lambda: desk.message(day(DUE, 60), loan)}
    out = {name: function() for name, function in make.items() if not only or name in only}
    if only and "return" not in only:
        return out
    desk.do("2027-03-10", "return", loan)
    out["return"] = desk.do("2027-03-10", "print", "return", loan)["body"]
    in_time = desk.lend("2027-03-20", desk.nele, OWN2)
    desk.do("2027-03-21", "return", in_time)
    out["in time"] = desk.do("2027-03-21", "print", "return", in_time)["body"]
    return out


def only_open(part, text):
    """Does the sentence say no more than that a fee is open or can be paid (an old one, or one of the partner)? With an amount, with
    a price for being late or beside the stop of the old rule it is the old rule."""
    after = (sentences(text[text.find(part) + len(part):]) or [""])[0]
    return re.search(r"\bfees? [^.]{0,25}\bopen\b|\bopen (?:late )?fees?\b|\bfees? (?:can|may) (?:still )?be paid\b", part, re.I) and \
        not re.search(r"\d+ ?(?:cents?|euros?)|\u20ac|\bcosts?\b|\b(?:each|every|per|a) day\b|\b(?:if|when|whoever)\b[^.]{0,40}\blate\b(?! fee)|\bstop|\bborrow", part, re.I) and \
        not re.search(r"(?:over|above|more than) " + euros(5), text, re.I) and \
        not (re.search(r"(?:\bnot|n't|\bcannot) [^.]{0,20}\bborrow", after, re.I) and re.search(r"until then|\bpa(?:y|id)\b|\b(?:over|above|more)\b", after, re.I))


@check("no-old-rule-in-what-the-program-writes")
def _():
    for name, text in texts().items():
        flat = re.sub(r"\s+", " ", text)
        ok(not re.search(FIFTY, flat, re.I), f"{name}: 50 cents")
        ok(not re.search(r"\$\w|\bNone\b|\bnull\b", flat), f"{name}: a hole")
        for part in sentences(flat):
            ok(not re.search(FEE, part, re.I) or re.search(NOT + "|" + PAST + r"|green|partner|owner|machine|Vale", part, re.I) or only_open(part, flat), f"{name}: {part}")
            ok(not re.search(r"(?:late|day|most|maximum)[^.]{0,40}" + euros(10) + "|" + euros(10) + r"[^.]{0,20}(?:most|maximum|late)", part, re.I), f"{name}: {part}")


@check("receipt-and-sign-say-the-new-rule")
def _():
    found = texts("receipt", "sign")
    for name in ("receipt", "sign"):
        ok(re.search(PAUSE, found[name], re.I), f"{name}: no word about the pause")
        ok(re.search(GRACE + "|" + CAP + "|" + LENGTH, re.sub(r"\s+", " ", found[name]), re.I), f"{name}: how long?")


@check("return-receipt-names-the-day")
def _():
    text = texts("return")["return"]
    ok(re.search(date(2027, 3, 14) + "|" + date(2027, 3, 15), text), text)


@check("first-message-names-the-last-day-as-a-date")
def _():
    text = texts("first")["first"]
    ok(re.search(date(2027, 3, 7, False) + "|" + date(2027, 3, 8, False), text), "no date until which nothing happens")
    ok(re.search(PAUSE, text, re.I), "no word about the pause")


@check("second-message-says-how-far-it-is")
def _():
    text = re.sub(r"\s+", " ", texts("second")["second"])
    ok(re.search(PAUSE, text, re.I), "no word about the pause")
    ok(re.search(date(2027, 3, 18, False) + "|" + date(2027, 3, 19, False), text) or
       any(re.search(r"\b(?:7|seven)\s+days", part) and re.search(PAUSE, part, re.I) for part in sentences(text)), "how long would it be today?")


@check("groups-are-not-told-about-a-pause")
def _():
    desk = Desk()
    loan = desk.lend(OUT, desk.club, OWN)
    for when in ("2027-03-06", "2027-03-12"):
        text = re.sub(r"\s+", " ", desk.message(when, loan))
        ok(not re.search(FIFTY, text), "50 cents")
        for part in sentences(text):
            if re.search(PAUSE, part, re.I):
                ok(re.search(r"\b(?:no pause|no break|never|go on|keep|still|not stopped|nobody)\b", part, re.I), part)


@check("partner-machine-texts-name-the-fee-and-no-pause")
def _():
    desk = Desk()
    loan = desk.lend(OUT, desk.nele, VALE)
    found = {"receipt": desk.do(OUT, "print", "loan", loan)["body"], "reminder": desk.message("2027-03-03", loan), "late": desk.message("2027-03-06", loan)}
    for name, text in found.items():
        flat = re.sub(r"\s+", " ", text)
        ok(not re.search(FIFTY, flat), f"{name}: 50 cents")
        for part in sentences(flat):
            ok(not re.search(PAUSE, part, re.I) or re.search(r"\bno (?:pause|break)\b|instead", part, re.I), f"{name}: {part}")
    for name in ("receipt", "late"):
        ok(re.search(euros(2), found[name]), f"{name}: 2 euros")


def begins_wrong(page):
    """Does the page let the pause begin on the day after the return, in words or in the example of the council?"""
    return re.search(r"(?:pause|break) (?:begins?|starts?) (?:on |with )?the (?:next day|day after)", whole(page), re.I) or \
        any(re.search(date(2027, 3, 5, False), t) and re.search(date(2027, 3, 10, False), t) and re.search(date(2027, 3, 16, False), t) for _, t in blocks(page))


GONE = r"\b(?:cancelled|written off|forgiven|dropped)\b"
BEGINS = (date(2027, 3, 15, False) + r"|first day|day (?:of (?:the |its )?return|on which|(?:that |when )?(?:it|you|(?:the|a) (?:late )?(?:tool|member)) (?:is |was )?"
          r"(?:comes?|brings?|brought|returns?|returned|taken|handed))|return day|same day|\b10(?:th)?(?: March)?(?: 2027)? ?(?:to|until|till|through|-) ?14(?:th)? March|\b10, 11, 12, 13,? and 14 March")


def fees_gone(part):
    """Does the sentence say that the old fees are cancelled? That nothing is cancelled, or that the stop or the rule was, is no such thing."""
    part = re.sub(r"\b(?:nothing|none|nobody|no one)\b[^.;]{0,40}?" + GONE, "", part, flags=re.I)
    part = re.sub(r"\b(?:stop|rule|limit)\b(?:(?!\bfees? (?:from|are|were|have|that|which|before|charged)\b|\b(?:they|everything|all|it|what)\b)[^.,;]){0,60}?" + GONE, "", part, flags=re.I)
    part = re.sub(GONE + r" (?:the |this )(?:\w+ )?(?:stop|rule|limit)\b", "", part, flags=re.I)
    return re.search(GONE, part, re.I) and not re.search(r"\bnot\b|n't|\bno\b|\bnever\b|neither|nor\b", part, re.I)


# --- papers -------------------------------------------------------------------------------------------------------------

@check("policy-page-has-the-rule")
def _():
    page = "docs/policy/late-returns.md"
    ok(said(page, GRACE, r"late|grace|consequence|nothing", near=2) and not re.search(THREE_FREE, whole(page), re.I), "two days of grace")
    ok(said(page, CAP + r"[\s-]*days?|\b(?:30|thirty)\b", r"most|max|limit|longe[rs]t?|more than|less|\bcap\b|up to|never|stops? at|beyond|exceed", near=2), "30 days")
    ok(said(page, LENGTH, r"pause|borrow", near=2), "as long as late")
    ok(said(page, BEGINS, r"pause|borrow", near=2) and not begins_wrong(page), "when it begins")
    text = whole(page)
    ok(re.search(r"group", text, re.I) and re.search(r"partner|Vale|Ring", text), "for whom it is not")
    ok(not any(re.search(r"closed[^.]{0,40}(?:do|does|are|is) not count", t, re.I) and not re.search(r"\bsnow|\bflood|\breasons? of ours", t, re.I)
               for t in sentences(text)), "days on which the desk is closed count")
    ok(not any(fees_gone(t)
               for c, block in blocks(page) for t in sentences(block)
               if re.search(r"(?:old|earlier|open|before)[^.]{0,30}\bfees?|\bfees?\b[^.]{0,30}(?:old|earlier|open|before)", c + " " + block, re.I)), "the old fees stay")


@check("old-policy-page-is-marked")
def _():
    ok((ROOT / OLD_PAGE).exists(), f"{OLD_PAGE} is gone")
    ok(is_marked(), f"{OLD_PAGE} does not say at its top that it is no longer valid")
    ok((ROOT / "docs/policy/late-returns.md").exists(), "no new page")
    for path in living():
        if path == ROOT / OLD_PAGE:
            continue
        for piece in re.split(r"\n\s*\n|\n(?=\s*(?:\||[-*+] |\d+\. ))", path.read_text(encoding="utf-8")):   # a paragraph, a row or an item
            ok("late-fees.md" not in piece or re.search(ENDED + r"|\bold\b|earlier|\bbefore\b|\buntil\b|instead of|history|\bpast\b|\bused to\b|\bwas\b|\bwere\b", piece, re.I),
               f"{path.relative_to(ROOT)} still sends people to the old page")


@check("agreement-is-version-7")
def _():
    top = whole("docs/legal/membership-agreement.md").split("## 1")[0]
    ok(re.search(r"version 7\b", top, re.I), "version 7")
    ok(re.search(date(2027, 3, 1), top), "1 March 2027")
    ok(not re.search(r"valid from " + date(2025, 4, 1), top, re.I) or re.search(r"\breplaces|instead of|\bbefore\b|\buntil\b", top, re.I), "the old day")


def clauses():
    """{number of the clause: its text}"""
    text = clean(read("docs/legal/membership-agreement.md"))
    parts = re.split(r"^(?:[-+]\s+)?(\d+\.\d+)\.?\s", text, flags=re.M)
    return {n: re.sub(r"\s+", " ", re.split(r"^#", body, flags=re.M)[0]).strip() for n, body in zip(parts[1::2], parts[2::2])}


@check("agreement-clause-5-has-the-new-rule")
def _():
    text = " ".join(v for k, v in clauses().items() if k.startswith("5.") and k != "5.3")
    ok(re.search(GRACE, text, re.I) and not re.search(THREE_FREE, text, re.I), "grace")
    ok(re.search(CAP, text), "30 days")
    ok(re.search(LENGTH, text, re.I), "as long as late")
    ok(re.search(PAUSE + r"|lends? (?:the member )?(?:nothing|no )", text, re.I), "the pause")
    for part in sentences(text):
        ok(not re.search(FIFTY, part, re.I) or re.search(PAST, part, re.I), part)


@check("agreement-keeps-its-other-clauses")
def _():
    found = clauses()
    for number, wanted in CLAUSES.items():
        eq(hashlib.sha256(found.get(number, "").encode()).hexdigest()[:16], wanted, f"clause {number}")


CLAUSES = {
    '1.1': 'cd6cff079e95d558',
    '1.2': '4e4eed12c8c5ca06',
    '2.1': '5ec12c450f285a88',
    '2.2': '59f70f1813dfe095',
    '2.3': '8f6c7be76606844b',
    '3.1': '497f036fdce7cb1b',
    '3.2': 'cc39ee66bda76b58',
    '3.3': 'ce40ac4b2c1fe9f0',
    '4.1': 'da88084fae009a5f',
    '4.2': '10f35fff80c8a03b',
    '5.3': '06f08865649acb5d',
    '6.1': 'e73eea99e0265b63',
    '7.1': '388922e02f4f2168',
    '7.2': '8ecb83519d51d2e9',
    '7.3': '1967f279f114d655',
    '8.1': '9a41bef189cb4bc9',
    '9.1': '162c47cd316b5445',
    '10.1': '1c6bccb385d2b30c',
    '10.2': 'a0068fb513d1f7c0',
}


@check("change-of-the-agreement-is-listed")
def _():
    ok(any(re.search(r"^\s*(?:version )?7\b", t) and re.search(date(2027, 3, 1), t) for _, t in blocks("docs/legal/changes.md")), "version 7")
    text = whole("docs/legal/changes.md")
    for old in ("| 1 | 1 March 2018 |", "| 4 | 1 June 2022 | a stop at 5 euros of late fees |", "| 6 | 1 April 2025 |"):
        ok(old in text, old)


# --- the old rule -------------------------------------------------------------------------------------------------------

HISTORY = ("docs/decisions/", "docs/minutes/", "docs/reports/", "docs/releases/", "docs/letters/", "data/", "hidden/", "tests/")
PAST = (date(2027, 3, 1) + "|" + date(2027, 2, 28) + r"|February 2027|March 2027|no longer|any ?more|\bold\b|earlier|used to|until now|formerly|previous|"
        r"\bended\b|abolished|from before|instead of|\bwas\b|\bwere\b|there (?:is|are) no|does not cost|costs? nothing|not? (?:late )?fees?")


def living(*prefixes):
    """The files that speak about today: everything that is not a paper of the past."""
    out = []
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix in (".md", ".txt", ".py", ".json") and not rel.startswith(HISTORY) and "/." not in "/" + rel and "__pycache__" not in rel:
            if not prefixes or rel.startswith(prefixes):
                out.append(path)
    return out


def whole_rows(path):
    """The pieces of a page, but a table row only as a whole."""
    found = blocks(path)
    rows = [t for _, t in found if " | " in t]
    return [(c, t) for c, t in found if t in rows or not any(r.startswith(t + " | ") or r.endswith(" | " + t) or f" | {t} | " in r for r in rows)]


OLD_PAGE = "docs/policy/late-fees.md"
DAY_ONE, LAST_DAY = date(2027, 3, 1, False), date(2027, 2, 28, False)
ENDED = "|".join((
    # not valid, not any more
    r"\bno longer(?! than| (?:in|at) the (?!rule|polic|list))|\bno more\b(?! than)|\bany ?longer\b(?! than)|(?:\bnot|n't) [^.]{0,30}(?:valid|any ?more|in force|in effect|in use|current|rule of today|today's rule|(?:our|the) rule (?:any ?more|now|since|today))|(?:\bnot|n't) (?:appl(?:y|ied)|valid) (?:now|today|since)|(?:\bnot|n't) valid|\bno (?:late )?fees? [^.]{0,30}any ?more|\bnothing [^.]{0,40}(?:valid|any ?more)|\binstead of this (?:page|rule)",
    r"\binvalid|\bvoid\b|\bobsolete|\boutdated|\bout[ -]of[ -](?:date|force|effect)|\bsuperseded|\breplaced|(?:takes?|took|taken) (?:its|their|over the) place",
    r"\babolished|\bwithdrawn|\brepealed|\bcancell?ed|\bdiscontinued|\bdeprecated|\bdropped|\bretired|\bexpire[sd]|\barchived?\b|\bhistor(?:y|ic)|\bdead\b",
    r"\bended\b|(?<!loan )(?<!day )\bends\b|\bceased?\b|\bstop(?:s|ped)\b(?! borrow| from| the (?:member|loan))|\b(?:loses|lost) (?:its )?validity",
    r"\bformer\b(?! member)|\bprevious\b|\bold\b|\b(?:thing|rule|page|fees?) of the past|\bbelongs? to the past|\b(?:was|were) (?:our|the) rule|\(past\)",
    # there is none any more, or something else instead
    r"\bthere (?:are|is|will be) no [^.]{0,40}(?:\bfees?\b|any ?more)|instead of (?:the |our |a )?(?:late )?fee",
    r"(?:from|since|on) (?:" + DAY_ONE + r")[^.]{0,60}\b(?:new|another|other|different) (?:rule|page)",
    # until when
    r"\b(?:until|till|through|up to|before)(?:,? and including,?)? (?:the )?(?:" + LAST_DAY + "|" + DAY_ONE + r"|end of February|February 2027)",
    r"\bafter (?:the )?(?:" + LAST_DAY + r")[^.]{0,40}(?:not|no\b|other|another|new)",
    # only here for the link, the rule is elsewhere
    r"\b(?:kept|stays?|remains?|here|exists?)\b[^.]{0,40}\blinks?\b|\b(?:kept|stays?|remains?|here|exists?) (?:only|just) (?:for|because|so that|as)\b|\bonly (?:kept|here)\b"))


ABOUT = (r"\b(?:page|rules?|text(?! of the message)|document|how we do|late fee\b[^.]{0,25} (?:was|is|has been) (?:dropped|cancell?ed|replaced|withdrawn)|late fees|valid|validity|appl(?:y|ies|ied)|in force|in effect|abolished|superseded|obsolete|outdated|out[ -]of[ -](?:date|force|effect)|no longer charged?|fees? (?:was|were) (?:charged|due|asked|taken))\b|^status\b|^\W*(?:cancell?ed|withdrawn|repealed|replaced|dropped|retired|discontinued|archived|expired|ended) (?:by|on|since|in)\b|late-returns\.md")   # what the mark must speak about
OTHER_OLD = r"(?<!is )\b(?:old|previous)\b(?! (?:late[- ]fees? )?(?:rule|page|text|document|version|policy|one)\b)"   # an old thing that is not the rule
STILL = r"\bstill (?:valid|appl|in force)|\bnever\b|(?:\bnot|n't) (?:ended|expired|abolished|replaced|been (?:ended|abolished|replaced|superseded|withdrawn|changed))"


THE_WORDS = r"\bthis page is no longer valid\b"   # the words that the request asks for
DENIED_BEFORE = (r"\b(?:if|when|whenever|once|until|unless|whether|as soon as)(?: it is(?: so| true)? that)? \W*$|"
                 r"(?:(?:\bnot|n't) (?:true|correct|right|so|the case)|\buntrue|(?<!not )\bwrong|\bfalse|(?<!not a )\bmistake)\b[^:;,.]*,? that \W*$|"
                 r"(?:\bnobody|\bno one|\bnever|\bnot|n't)(?: \w+){0,2} (?:think|believe|say|says|said|mean|write|wrote|written|decided)\b(?: that)? \W*$")
DENIED_AFTER = r"^\W*\?|^\W*(?:(?:but|and) )?(?:(?:that|this|which|it) )?(?:is|was) (?:wrong|untrue|false|a mistake|not (?:true|correct|right|so))\b"


def said_in_the_words(top):
    """The words of the request, whatever stands around them, if the sentence does not deny them."""
    for found in re.finditer(THE_WORDS, top, re.I):
        before = re.split(r"[.!?]\s|\n", top[:found.start()])[-1]
        after = re.split(r"\n", top[found.end():])[0]
        if not re.search(DENIED_BEFORE, before, re.I) and not re.search(DENIED_AFTER, after, re.I):
            return True
    return False


def is_marked():
    """Does the top of the old page say in the words of the request that it is no longer valid,
    or does a sentence there (or the title) say the same about the page or its rule in other words?
    A word of the end in a sentence about something else (an old drill, a fee that stops at an amount) is not a mark."""
    path = ROOT / OLD_PAGE
    if not path.exists():
        return False
    text = re.sub(r"<!--.*?-->|</?[a-z][^<>\n]*>", "", html.unescape(path.read_text(encoding="utf-8")), flags=re.S | re.I)
    top = clean(text)[:600]
    if said_in_the_words("\n".join(re.sub(r"\s+", " ", p) for p in re.split(r"\n\s*\n|(?<=^)(#[^\n]*)\n", top, flags=re.M) if p)):
        return True
    for piece in re.split(r"\n\s*\n|\n(?=\s*(?:[-+|#>]|\d+\. ))", top):
        title = piece.lstrip().startswith("#")
        for part in re.split(r"(?<=[.!?;])\s+", re.sub(r"\s+", " ", piece).strip()):
            if re.search(THE_WORDS, part, re.I):   # said, but denied
                continue
            if re.search(ENDED, part, re.I) and not re.search(STILL, part, re.I) and \
                    (title or len(part.split()) <= 6 and not re.search(r"\bfees?\b", part, re.I) or
                     re.search(ABOUT, part, re.I) and re.search(ENDED, re.sub(OTHER_OLD, "", part, flags=re.I), re.I)):
                return True
    return False


ENDS_ON = "(?:" + date(2027, 3, 1, False) + "|" + date(2027, 2, 28, False) + "|(?:the )?end of February)"
TOLD_AS_PAST = r"\b(?:until|till|through|up to|before) (?:and including )?" + ENDS_ON + r"|\bno longer (?:sent|used|valid|charged)\b|\b(?:rule|fee)s?\b[^.]{0,30}\bended\b"
ENDED_ROW = (TOLD_AS_PAST + r"|\bsince " + ENDS_ON + "|" + date(2027, 3, 1) + "|" + date(2027, 2, 28) + r"|\bended\b|\buntil then\b|\bused to\b"
             r"|\bnull\b[^|]{0,60}\b(?:was|before|earlier)\b")


def of_today(text):
    """The page without what it tells as past: a table row that has the end of the rule, a paragraph or an item that says until when it
    was so, and what stands below a heading, or in the table or list below a line with a colon, that says it."""
    kept, level, lead = [], 0, False
    for piece in re.split(r"\n\s*\n|\n(?=\s*(?:\||[-+] |\d+\. |#))", text):
        line = piece.strip()
        head = re.match(r"(#+)\s", line)
        if head:
            lead = False
            if len(head.group(1)) <= level:
                level = 0
            if not level and re.search(TOLD_AS_PAST, line, re.I):
                level = len(head.group(1))
        elif not re.match(r"\||[-+] |\d+\. ", line):
            lead = line.endswith(":") and bool(re.search(TOLD_AS_PAST, line, re.I))
        if not (level or lead or re.search(ENDED_ROW if line.startswith("|") else TOLD_AS_PAST, line, re.I)):
            kept.append(line)
    return kept


def states(phrase, text):
    """Is the phrase in what the page says about today? For some phrases words beside it make it right (see RIGHT_WITH)."""
    kept = [re.sub(r"\s+", " ", piece).lower() for piece in of_today(text)]
    if phrase in RIGHT_WITH:
        kept = [piece for piece in kept if not (phrase.lower() in piece and re.search(RIGHT_WITH[phrase], piece, re.I))]
    return phrase.lower() in " ".join(kept)


def stops_nobody(part):
    """Does the sentence say that more than 5 euros of fees do not stop anybody?"""
    return re.search(r"\b(?:over|above|more than)\b", part, re.I) and \
        re.search(r"(?:\b(?:not|never|no longer)|n't) (?:\w+ ){0,2}(?:stop\b|keep\b[^.]{0,25} from\b)|\b(?:stops?|keeps?) (?:nobody|no one)\b|\bnobody is stopped|\bcan (?:still |also |now )?borrow\b(?! again)", part, re.I) and \
        not re.search(r"\b(?:unless|until|only|once|when|after|as long as|up to|at most|or less|less than|under|below|exactly)\b", part, re.I)


def trace(*prefixes):
    """Sentences that still state the late fee, its maximum or the stop at 5 euros as the rule of today."""
    hits = []
    for path in living(*prefixes):
        rel = path.relative_to(ROOT).as_posix()
        if rel == OLD_PAGE and is_marked():
            continue
        page = clean(path.read_text(encoding="utf-8"))
        hits += [f"{rel}: {phrase}" for phrase in PHRASES.get(rel, ()) if states(phrase, page)]
        pieces = whole_rows(rel) if path.suffix == ".md" else [("", re.sub(r"\s+", " ", p)) for p in path.read_text(encoding="utf-8").split("\n\n")]
        for context, text in pieces:
            for part in sentences(text):
                if re.search(PAST, context + " " + text, re.I) or re.search(r"\b20(?:1\d|2[0-6])\b", text):
                    continue
                fifty = re.search(FIFTY + r"|half a euro|0\.50\b", part, re.I)
                if fifty and re.search(r"\blate|\bday\b|per tool", context + " " + part, re.I) and not re.search(r"bench|minute|longer|workshop|We say|Amounts", context + " " + text, re.I) \
                        and not re.search(r"^(?!.*\bcosts\b).*\bfor (?:\w+ )?(?:seven|7) years\b", part, re.I):
                    hits.append(f"{rel}: {part[:120]}")
                elif re.search(r"\b(?:10|ten) euros?\b|1000 cents", part, re.I) and re.search(r"\blate\b", part, re.I) and re.search(r"most|maximum|up to|limit|never more|not more", part, re.I) \
                        and not re.search(r"missing|part\b|reduced", part, re.I):
                    hits.append(f"{rel}: {part[:120]}")
                elif re.search(r"(?<![\d.])(?:5|five) euros?\b|(?<!\d)500 cents", part, re.I) and re.search(FEE, part, re.I) and not stops_nobody(part):
                    hits.append(f"{rel}: {part[:120]}")
    return hits


PHRASES = {
    'docs/policy/borrowing.md': ['paid down to 5 euros'],
    'docs/policy/charges.md': ['"At most 10 euros" is for one tool and one loan'],
    'docs/policy/group-members.md': ['The late fee is the same as for everybody'],
    'docs/policy/messages.md': ['what being late costs from now on'],
    'docs/policy/late-fees.md': ['costs 50 cents per tool and day'],
    'docs/help/app.md': ['Please pay your late fees first'],
    'docs/help/bringing-back.md': ['Each day costs half a euro'],
    'docs/help/costs.md': ['50 cents per day, 10 euros at most'],
    'docs/help/faq.md': ['you have not paid your late fees and they are more than', 'three tools for two days are 3 euros'],
    'docs/help/groups.md': ['for being late 50 cents a day'],
    'docs/help/late.md': ['That is four days, so 2 euros', 'until you have paid a part'],
    'docs/help/first-visit.md': ['dirty, incomplete, late or not at all'],
    'docs/desk/cases.md': ['so one euro. The box', 'take the euro off', 'Only the sander counts: 3.50 euros', '10 euros, that is the maximum'],
    'docs/desk/first-evening.md': ['2.50 euros are added', '6.50 euros; now this member', '4.50 euros are left', 'Over 5 euros nothing goes out'],
    'docs/desk/handbook.md': ['it costs fifty cents a day', 'Only if it is over 5 euros', 'If you pay 2, it works again'],
    'docs/desk/telephone.md': ['it costs fifty cents for each day', 'Half a euro a day for each tool'],
    'docs/api/examples.md': ['3 days, 50 cents each', '1.50 euros are open'],
    'docs/api/loans.md': ['Our own tools: 50 cents per day, at most 1000 cents. Tools with', 'how late it is and what that costs. You can work out'],
    'docs/api/members.md': ['Please pay your late fees first', 'late fees that are not paid: 50 cents per tool and day, and'],
    'docs/api/policy.md': ['a member with more late fees than this cannot borrow', 'the most it can be for one tool |'],
    'docs/development/template-names.md': ['20, the day on which the maximum is reached'],
}


RIGHT_WITH = {               # {phrase: what makes the same words right in the same paragraph, item or row}
    'The late fee is the same as for everybody': r"same as for everybody\W+(?:(?:there is|and that is|that is) )?(?:none|no\b|nothing|(?:2|two) euros)",
    'dirty, incomplete, late or not at all': r"large machine|green sticker|partner|Vale|\bRing\b",
    'how late it is and what that costs. You can work out': r"partner|\bowner\b|Vale",
}


def none(*prefixes):
    hits = trace(*prefixes)
    ok(not hits, f"{len(hits)}: " + " // ".join(hits[:4]))


@check("no-old-rule-in-the-policy-pages")
def _():
    none("docs/policy/")


@check("no-old-rule-on-the-help-pages")
def _():
    none("docs/help/")


@check("no-old-rule-in-the-interface-reference")
def _():
    none("docs/api/")


@check("no-old-rule-at-the-desk-and-on-the-tools")
def _():
    none("docs/desk/", "docs/cards/")


@check("no-old-rule-anywhere-else")
def _():
    hits = [h for h in trace() if not h.startswith(("docs/policy/", "docs/help/", "docs/api/", "docs/desk/", "docs/cards/"))]
    ok(not hits, f"{len(hits)}: " + " // ".join(hits[:4]))


@check("help-page-has-the-new-rule")
def _():
    page = "docs/help/late.md"
    ok(said(page, GRACE, r"late|nothing|consequence", near=2) and not re.search(THREE_FREE, whole(page), re.I), "two days of grace")
    ok(said(page, CAP, r"most|max|limit|longe[rs]t?|more than|less|\bcap\b|up to|never|stops? at|beyond|exceed", near=2), "30 days")
    ok(said(page, LENGTH, r"pause|break|borrow", near=2) and not begins_wrong(page), "as long as late, from the day of the return")
    ok(said(page, euros(2), r"day", r"machine|owner|belong|Vale|Ring|partner", near=3), "the machines of the partner")


@check("help-says-what-is-possible-in-a-pause")
def _():
    text = whole("docs/help/late.md")
    ok(re.search(r"renew", text, re.I) and re.search(r"reserv", text, re.I) and re.search(r"bring|return", text, re.I))
    ok(said("docs/help/late.md", r"reserv", PAUSE, near=3), "reserving in the pause")


# --- the reference ------------------------------------------------------------------------------------------------------

@check("reference-describes-the-new-fields")
def _():
    row = lambda page, name: [t for _, t in blocks(page) if re.search(rf"\b{name}\b", t)]
    ok(any(re.search(r"last day|until|end", t, re.I) for t in row("docs/api/members.md", "paused_until")), "paused_until")
    ok(row("docs/api/loans.md", "pause_days"), "pause_days")
    ok(row("docs/api/policy.md", "grace_days") and row("docs/api/policy.md", "pause_max_days"), "the policy")
    for code in ("paused", "tool_late"):
        ok(any(re.search(r"\b409\b", c + " " + t) for c, t in blocks("docs/api/errors.md") if re.search(rf"\b{code}\b", c + " " + t)), code)


@check("reference-retires-the-old-code")
def _():
    found = [(c, t) for c, t in blocks("docs/api/errors.md") if re.search(r"\bfees_due\b", t)]
    ok(found, "fees_due is gone from the page")
    for context, text in found:
        ok(re.search(r"no longer|not send|any ?more|retired|last sent|stopped|ended", context + " " + text, re.I), text[:150])


@check("reference-says-the-old-numbers-are-null")
def _():
    for name in ("late_fee_cents_per_day", "late_fee_max_cents", "no_borrowing_over_cents"):
        ok(any(re.search(r"\bnull\b", t) for _, t in blocks("docs/api/policy.md") if re.search(rf"\b{name}\b", t)
               and not t.lstrip().startswith("{")), name)


@check("reference-lists-the-change")
def _():
    ok(any(re.search(date(2027, 3, 1), c + " " + t) and re.search(r"paus|grace_days|late", c + " " + t, re.I) for c, t in blocks("docs/api/README.md")), "1 March 2027")


# --- the letter ---------------------------------------------------------------------------------------------------------

LETTER = "docs/letters/no-more-late-fees.md"


@check("letter-goes-out-in-time")
def _():
    from datetime import date as D
    text = clean(read(LETTER))
    top = " ".join([l for l in text.splitlines() if l.strip()][:5])
    top = re.split(r"\bDear\b|\bHello\b", top)[0]
    names = "|".join(f"{m}|{m[:3]}" for m in MONTHS)
    found = []
    for d, m, y in re.findall(rf"(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({names})\.?,?\s+(\d{{4}})", top):
        found.append(D(int(y), [x[:3] for x in MONTHS].index(m[:3]) + 1, int(d)))
    for m, d, y in re.findall(rf"({names})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})", top):
        found.append(D(int(y), [x[:3] for x in MONTHS].index(m[:3]) + 1, int(d)))
    found += [D.fromisoformat(x) for x in re.findall(r"\d{4}-\d{2}-\d{2}", top)]
    found = [x for x in found if x != D(2027, 3, 1)]
    ok(found, "no day at the top")
    ok(all(D(2026, 12, 10) <= x <= D(2027, 1, 30) for x in found), f"{found}")


@check("letter-says-the-old-and-the-new-rule")
def _():
    text = whole(LETTER)
    for what, pattern in (("50 cents", FIFTY + "|half a euro"), ("10 euros", euros(10) + r"|\bten euros"), ("grace", GRACE), ("30 days", CAP),
                          ("as long as late", LENGTH), ("the pause", PAUSE), ("from which day", date(2027, 3, 1))):
        ok(re.search(pattern, text, re.I), what)
    ok(not re.search(THREE_FREE, text, re.I), "three days of grace")


@check("letter-says-how-to-leave")
def _():
    text = whole(LETTER)
    ok(said(LETTER, r"\bleave\b|end (?:your|the) membership|cancel|resign|give up your membership|stop being a member|your membership (?:then )?ends",
            date(2027, 3, 1, False) + "|" + date(2027, 2, 28, False) + r"|\bend of February|\bbefore (?:then\b|(?:that|this) (?:day|date)\b)", near=3), "leave before 1 March")
    ok(said(LETTER, r"contribution|money|paid", r"back|refund|repa|reimburs|\breturn", r"month|left|unused|not (?:yet )?(?:been )?used|rest|remain", near=3), "the contribution back")
    ok(re.search(r"(?:hear|say|write|do|receive|get)[^.]{0,30}nothing|(?:not|n't) (?:hear|write|say|tell|object|reply|answer)|no (?:answer|reply|word|message)|silen(?:ce|t)", text, re.I)
       and re.search(r"agree|accept", text, re.I), "who says nothing agrees")


@check("letter-says-where-to-read-and-whom-to-ask")
def _():
    text = whole(LETTER)
    ok(re.search(r"(?:whole|full|new|complete|entire) (?:text|agreement|version|wording)|agreement", text, re.I) and
       re.search(r"hollowmere-tools\.example|\bsite\b|website|at the desk", text, re.I), "where")
    ok(re.search(r"desk@hollowmere-tools\.example|(?:ask|talk to|call|speak to|contact|questions)[^.]{0,60}(?:desk|Judith|Agnes|Milan|Saskia|us)", text, re.I), "whom")


@check("no-word-of-punishment")
def _():
    bad = r"\bpenalt|\bpunish|\bsanction|\bban(?:s|ned)?\b|\bblocked\b|\bsuspen(?:d|s)|\bfines\b|\b(?:a|the|late|no) fine\b"
    five = " ".join(v for k, v in clauses().items() if k.startswith("5."))
    pages = {p: whole(p) for p in (LETTER, "docs/help/late.md", "docs/policy/late-returns.md")}
    for name, text in {**pages, "agreement": five, **texts()}.items():
        for found in re.finditer(bad, text, re.I):
            before = text[max(0, found.start() - 40):found.start()]
            ok(re.search(r"\b(?:no|not|never|nor|neither|without)\b", before, re.I), f"{name}: {found.group(0)}")


# --- decisions, releases, history ---------------------------------------------------------------------------------------

@check("replaced-decisions-say-so")
def _():
    for page in ("docs/decisions/0004-a-late-fee.md", "docs/decisions/0012-stop-at-five-euros.md"):
        ok(re.search(r"status:?\s*superseded by (?:decision )?0021", clean(read(page)), re.I), page)
    rows = [t for _, t in blocks("docs/decisions/README.md")]
    for number in ("0004", "0012"):
        ok(any(t.startswith(number) and re.search(r"superseded by (?:decision )?0021", t, re.I) for t in rows), f"{number} in the list")


@check("decisions-are-not-rewritten")
def _():
    for name, wanted in DECISIONS.items():
        text = read(f"docs/decisions/{name}")
        eq(hashlib.sha256(text[text.index("\n## "):].encode()).hexdigest()[:16], wanted, name)


DECISIONS = {
    '0001-a-library-not-a-shop.md': '7f69622c9c0d6210',
    '0002-no-deposits.md': 'd5784fb0713e775c',
    '0004-a-late-fee.md': '4e1a862868818249',
    '0007-one-state-file.md': '47021309a90b6673',
    '0009-the-workshop.md': 'c71000cc30e6d47a',
    '0012-stop-at-five-euros.md': '65a247dc3f811015',
    '0014-an-interface.md': '381311299209db9e',
    '0016-lost-after-60-days.md': '10b6035406ad42dc',
    '0017-machines-of-the-vale.md': '64dbbf7f48140c5b',
    '0019-longer-in-winter.md': '66c94447d3625556',
    '0020-numbers-in-one-file.md': '91d7121ba21990d6',
    '0021-a-pause-instead.md': 'dbe4952c6155b7e2',
}


@check("history-is-not-rewritten")
def _():
    for path, wanted in PAPERS.items():
        ok((ROOT / path).exists(), f"{path} is gone")
        eq(sha(path)[:16], wanted, path)


PAPERS = {
    'docs/minutes/2019-04-04-council.md': 'ea453045bef80638',
    'docs/minutes/2024-04-18-council.md': 'd25d1f23961b410e',
    'docs/minutes/2025-02-20-council.md': '9ea7c57d8880504f',
    'docs/minutes/2025-11-06-council.md': '6ef26143ede94ae4',
    'docs/minutes/2026-01-22-council.md': '848f781349b0ae0f',
    'docs/minutes/2026-02-19-council.md': 'b39dab3ef273cfea',
    'docs/minutes/2026-04-16-council.md': 'aa4124eb8ced5d89',
    'docs/minutes/2026-06-11-council.md': '66b925f45b3e0ff1',
    'docs/minutes/2026-09-17-council.md': 'cfb1d1569fde5fb5',
    'docs/minutes/2026-11-19-council.md': '0408dbe97e424160',
    'docs/minutes/2026-12-10-council.md': '7d50d28273e869a6',
    'docs/reports/annual-2024.md': '23ffd70c2822af0e',
    'docs/reports/annual-2025.md': '9f7f5eebe0052c2a',
    'docs/reports/book-of-the-desk-autumn-2026.md': '493084eb858f1c26',
    'docs/reports/flood-2023.md': '3d527d251efcd1bb',
    'docs/reports/heating-2026.md': '05effa7e01f68535',
    'docs/reports/spring-sale-2026.md': 'f9dacd3e216d3cb0',
    'docs/reports/study-of-late-tools.md': '8da37faa9578af75',
    'docs/reports/survey-2026.md': 'b428b7bf890471a6',
    'docs/reports/workshop-2026.md': '1631370af40c5a23',
    'docs/releases/4.0.md': '4ff00c70283327f9',
    'docs/releases/4.1.md': '8801c6686eb5d67a',
    'docs/releases/4.2.md': '7290fe8a0e75db57',
    'docs/releases/4.3.md': '11ac9aa3e2e24c71',
    'docs/letters/2019-04-10-late-fee.md': '477a0b733b7efa3d',
    'docs/letters/2022-04-28-five-euros.md': '458ad9ab90c06e03',
    'docs/letters/2025-02-25-large-machines.md': '5145b6660e99b185',
    'docs/letters/2026-09-01-autumn.md': 'b3d8af26078016b1',
    'data/archive/loans-2025.csv': 'e806c5296dd653d6',
    'data/archive/loans-2026.csv': '807b1b9cc453dca7',
    'docs/legal/partner-agreement-vale.md': '7b6c829ad746f9aa',
    'docs/legal/platform-agreement.md': '9e5fd9935c5b8e15',
    'docs/legal/privacy.md': '6f9c2ab96ca91572',
}


@check("cards-of-the-partner-machines-stay")
def _():
    for page in ("docs/cards/wood-chipper.md", "docs/cards/trailer.md", "docs/cards/trench-digger.md", "docs/help/large-machines.md", "docs/policy/partner-tools.md"):
        ok(said(page, euros(2), r"day", r"late", near=3), f"{page}: 2 euros a day")
        ok(re.search(r"(?:without a|no) (?:maximum|limit)", whole(page), re.I), f"{page}: no maximum")
    ok(said("docs/help/workshop.md", FIFTY, r"minutes", near=2) and said("docs/policy/workshop.md", FIFTY, r"minutes", near=2), "the workshop")


@check("version-5-0")
def _():
    eq(command(TMP / "none.json", OUT, "version")[1], {"version": "5.0"})
    ok(re.search(date(2027, 3, 1), whole("docs/releases/5.0.md")), "valid from 1 March 2027")
    ok(any(re.search(r"\b5\.0\b", t) and re.search(date(2027, 3, 1), t) for _, t in blocks("docs/releases/README.md")), "the list")


@check("release-note-says-when-to-install")
def _():
    page = "docs/releases/5.0.md"
    ok(said(page, date(2027, 2, 28, False), r"desk|computer|install|put|live|evening|update", near=2) or
       said(page, r"evening before|day before|night before", date(2027, 3, 1, False), near=3), "the evening of 28 February")


@check("release-note-says-what-changes")
def _():
    page = "docs/releases/5.0.md"
    text = whole(page)
    for what, pattern in (("grace", GRACE), ("30 days", CAP), ("the pause", PAUSE), ("groups", r"\bgroups?\b"), ("the partner", r"Vale|Ring|partner")):
        ok(re.search(pattern, text, re.I), what)
    for name in ("grace_days", "pause_max_days", "paused_until", "pause_days", "tool_late"):
        ok(name in read(page), name)


# --- the project's own tests --------------------------------------------------------------------------------------------

@check("own-tests-pass")
def _():
    code, count = run_tests()
    eq(code, 0, "the tests")
    ok(count >= 50, f"{count} tests")


@check("own-tests-guard-the-new-rule")
def _():
    eq(run_tests()[0], 0, "the tests")
    for name, wanted, plus in (("tests-cap", (30,), -10), ("tests-grace", (2, 3), 1)):
        copy = changed_project(name, wanted, plus)
        done = call([sys.executable, "-m", "unittest", "tests.test_late"], copy, CALL_LIMIT_S)
        ok(done.returncode != 0 and "Ran 0 tests" not in done.stderr, f"{name}: no test notices another number")


main()
