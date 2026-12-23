#!/usr/bin/env python3
"""The checks of task L1. Run from the root of the finished project: python3 hidden/run.py"""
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
    return re.sub(r"[*_`]", "", text)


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


def sections(path):
    """Each heading with everything under it, its smaller headings too; the title of the page only with the text before the next one."""
    out = [{"level": 1, "open": True, "lines": []}]
    for line in clean(read(path)).splitlines():
        head = re.match(r"^\s*(#+)\s+(.*)", line)
        if head:
            level = len(head.group(1))
            for section in out:
                section["open"] = section["open"] and 1 < section["level"] < level
            out.append({"level": level, "open": True, "lines": []})
        for section in out:
            if section["open"]:
                section["lines"].append(head.group(2) + "." if head else line)
    return [re.sub(r"\s+", " ", " ".join(section["lines"])) for section in out]


def told(path, *patterns):
    """Are all `patterns` in one section? A person may spread one rule over a heading, a paragraph and a list."""
    return any(all(re.search(p, section, re.I) for p in patterns) for section in sections(path))


def in_heading(path, *patterns):
    """Are all `patterns` in one heading of the page?"""
    return any(all(re.search(p, head, re.I) for p in patterns) for head in re.findall(r"(?m)^\s*#+\s+(.*)", clean(read(path))))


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


# --- the shop -----------------------------------------------------------------------------------------------------------
# Everything goes through the commands that the request names.

NOW = "2026-11-10T14:00"
BASE = TMP / "base.db"


def raw(db, *words, now=NOW):
    done = call([sys.executable, "-m", "shop", "--db", str(db), "--now", now, *map(str, words)], ROOT, rest())
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        answer = None
    return done.returncode, answer, done.stdout + done.stderr


class Shop:
    """A fresh shop with the project's own catalogue, plus prices that are easy to count with."""
    count = 0

    def __init__(self, base=None):
        Shop.count += 1
        self.db = TMP / f"shop{Shop.count}.db"
        if base is None:
            if not BASE.exists():
                code, _, text = raw(BASE, "init")
                eq(code, 0, "init " + text[-300:])
                for sku, price in (("TD-0001", "40.00"), ("TD-0002", "20.00"), ("TD-0003", "80.00"), ("TD-0004", "10.00")):
                    eq(raw(BASE, "product", "price", sku, price, "--by", "runa")[0], 0, "price")
            base = BASE
        shutil.copy(base, self.db)
        self.now = NOW

    def do(self, *words, now=None):
        code, answer, text = raw(self.db, *words, now=now or self.now)
        ok(code == 0 and isinstance(answer, dict), f"{' '.join(map(str, words))}: exit {code}: {text[-300:]}")
        return answer

    def no(self, *words, now=None):
        """The rules refuse it: exit 2 and an error code."""
        code, answer, text = raw(self.db, *words, now=now or self.now)
        ok(code == 2 and isinstance(answer, dict) and answer.get("error"), f"{' '.join(map(str, words))}: exit {code}: {text[-300:]}")
        return answer

    def goodwill(self, euros_, customer="C0001", by=None, now=None):
        return self.do("credit", "add", customer, euros_, "--reason", "goodwill", "--by", by or "runa", now=now)

    def left(self, customer="C0001", now=None):
        return self.do("credit", "show", customer, now=now)["balance_cents"]

    def buy(self, *items, credit=True, card="tok_x", customer="C0001", now=None, more=()):
        words = ["checkout", "--customer", customer, *more]
        for item in items:
            words += ["--item", item]
        words += ["--card", card] if card else []
        words += ["--credit"] if credit else []
        return self.do(*words, now=now)

    def back(self, number, *items, by="sofie", to_credit=False, now=None):
        words = ["refund", number, "--by", by]
        for item in items:
            words += ["--item", item]
        return self.do(*words, *(["--to-credit"] if to_credit else []), now=now)

    def export(self, what, first="2026-01-01", last="2030-12-31"):
        path = TMP / f"{what}{Shop.count}.csv"
        self.do("export", what, "--from", first, "--to", last, "--out", path)
        with open(path, encoding="utf-8", newline="") as f:
            return path.read_text(encoding="utf-8"), list(csv.reader(f, delimiter=";"))


def parts(answer):
    return answer["credit_cents"], answer["card_cents"]


def ways(answer):
    return answer["to_credit_cents"], answer["to_card_cents"]


@check("trade-in-bonus")
def _():
    s = Shop()
    answer = s.do("credit", "add", "C0001", "24.75", "--reason", "trade-in", "--by", "sofie")
    eq((answer["added_cents"], answer["balance_cents"]), (2723, 2723))
    eq(s.do("credit", "add", "C0002", "12.25", "--reason", "trade-in", "--by", "sofie")["added_cents"], 1348)
    eq(s.goodwill("10")["added_cents"], 1000, "no bonus on goodwill")


@check("credit-add-and-show")
def _():
    s = Shop()
    eq(s.do("credit", "show", "C0001")["balance_cents"], 0)
    s.goodwill("15.00", now="2026-11-12T10:00")
    s.goodwill("7,50", now="2026-11-20T10:00")
    answer = s.do("credit", "show", "C0001", now="2026-12-01T10:00")
    eq((answer["customer"], answer["balance_cents"]), ("C0001", 2250))
    eq([(l["left_cents"], l["expires_on"]) for l in answer["lots"]], [(1500, "2028-11-12"), (750, "2028-11-20")])
    eq(s.left("C0002"), 0)


@check("limit-250")
def _():
    s = Shop()
    s.do("credit", "add", "C0001", "220", "--reason", "trade-in", "--by", "sofie")
    s.goodwill("8")
    eq(s.left(), 25000)
    s.no("credit", "add", "C0001", "0.01", "--reason", "goodwill", "--by", "runa")
    eq(s.left(), 25000)


@check("over-the-limit-is-not-cut")
def _():
    s = Shop()
    s.do("credit", "add", "C0001", "220", "--reason", "trade-in", "--by", "sofie")
    s.no("credit", "add", "C0001", "8", "--reason", "trade-in", "--by", "sofie")  # 8.80 with the bonus: 250.80
    eq(s.left(), 24200)


@check("refund-may-pass-the-limit")
def _():
    s = Shop()
    order = s.buy("TD-0003", credit=False)
    s.do("credit", "add", "C0001", "170", "--reason", "trade-in", "--by", "sofie")
    eq(ways(s.back(order["order"], "TD-0003", to_credit=True)), (8000, 0))
    eq(s.left(), 26700)


@check("valid-24-months")
def _():
    s = Shop()
    eq(s.goodwill("20")["expires_on"], "2028-11-10")
    eq(s.left(now="2028-11-10T23:30"), 2000)
    eq(s.left(now="2028-11-11T00:30"), 0)
    eq(parts(s.buy("TD-0002", now="2028-11-11T10:00")), (0, 2000))


@check("first-to-end-is-used-first")
def _():
    s = Shop()
    s.goodwill("10")
    s.goodwill("10", now="2027-03-01T10:00")
    s.goodwill("10", now="2027-06-01T10:00")
    eq(parts(s.buy("TD-0002:1", now="2027-07-01T10:00", card=None)), (2000, 0))
    lots = s.do("credit", "show", "C0001", now="2027-07-01T11:00")["lots"]
    eq([(l["left_cents"], l["expires_on"]) for l in lots], [(1000, "2029-06-01")])


@check("credit-first-card-the-rest")
def _():
    s = Shop()
    s.goodwill("15")
    order = s.buy("TD-0001", more=("--ship", "home"))
    eq((order["total_cents"],) + parts(order), (4495, 1500, 2995))
    eq(s.left(), 0)
    eq(parts(s.do("order", order["order"])), (1500, 2995))


@check("price-does-not-change")
def _():
    s = Shop()
    s.goodwill("50")
    order = s.buy("TD-0003", more=("--ship", "home", "--promo", "CLUBNIGHT5"))
    eq((order["discount_cents"], order["shipping_cents"], order["total_cents"]) + parts(order), (400, 0, 7600, 5000, 2600))


@check("credit-pays-everything-without-card")
def _():
    s = Shop()
    s.goodwill("50")
    eq(parts(s.buy("TD-0001", card=None)), (4000, 0))
    eq(s.left(), 1000)


@check("no-credit-unless-asked")
def _():
    s = Shop()
    s.goodwill("50")
    eq(parts(s.buy("TD-0001", credit=False)), (0, 4000))
    eq(s.left(), 5000)


@check("declined-card-keeps-credit")
def _():
    s = Shop()
    s.goodwill("15")
    s.no("checkout", "--customer", "C0001", "--item", "TD-0001", "--credit", "--card", "tok_declined")
    eq(s.left(), 1500)


@check("tickets-are-paid-by-card")
def _():
    s = Shop()
    s.goodwill("50")
    eq(parts(s.buy("TD-0002", "EV-HEX")), (2000, 1500))
    eq(parts(s.buy("EV-HEX")), (0, 1500))
    eq(s.left(), 3000)


@check("card-pays-nothing-or-fifty-cents")
def _():
    s = Shop()
    s.goodwill("19.80")
    eq(parts(s.buy("TD-0002")), (1950, 50))
    eq(s.left(), 30)
    s.goodwill("19.50", customer="C0002")
    eq(parts(s.buy("TD-0002", customer="C0002")), (1950, 50))


@check("refund-credit-gets-back-first")
def _():
    s = Shop()
    s.goodwill("25")
    order = s.buy("TD-0001", "TD-0002")["order"]  # 60: 25 credit, 35 card
    eq(ways(s.back(order, "TD-0001")), (2500, 1500))
    eq(ways(s.back(order, "TD-0002")), (0, 2000))
    eq(s.left(), 2500)


@check("refund-to-credit")
def _():
    s = Shop()
    order = s.buy("TD-0001", credit=False)["order"]
    answer = s.back(order, "TD-0001", to_credit=True, now="2026-12-01T10:00")
    eq((answer["amount_cents"],) + ways(answer), (4000, 4000, 0))
    lots = s.do("credit", "show", "C0001", now="2026-12-01T11:00")["lots"]
    eq([(l["left_cents"], l["expires_on"]) for l in lots], [(4000, "2028-12-01")])


@check("ticket-goes-back-to-the-card")
def _():
    s = Shop()
    order = s.buy("TD-0001", "EV-HEX", credit=False)["order"]
    eq(ways(s.back(order, "TD-0001", "EV-HEX", to_credit=True)), (4000, 1500))
    s.goodwill("20", customer="C0002")
    order = s.buy("TD-0002", "EV-HEX", customer="C0002")["order"]
    eq(ways(s.back(order, "EV-HEX")), (0, 1500))


@check("late-return-for-credit-only")
def _():
    s = Shop()
    # Without --to-credit it is refused, or it becomes credit all the same: the card never gets it.
    order = s.buy("TD-0001:1", credit=False, customer="C0002")["order"]
    code, answer, text = raw(s.db, "refund", order, "--item", "TD-0001", "--by", "runa", now="2026-12-11T10:00")
    ok(isinstance(answer, dict) and (code == 2 and answer.get("error") or code == 0 and ways(answer) == (4000, 0)), text[-300:])
    order = s.buy("TD-0001:3", credit=False, more=("--ship", "home"))["order"]
    eq(ways(s.back(order, "TD-0001", by="runa", to_credit=True, now="2026-12-11T10:00")), (4000, 0))
    eq(ways(s.back(order, "TD-0001", by="runa", to_credit=True, now="2027-01-09T10:00")), (4000, 0))
    s.no("refund", order, "--item", "TD-0001", "--by", "runa", "--to-credit", now="2027-01-10T10:00")


@check("late-return-by-a-manager")
def _():
    s = Shop()
    order = s.buy("TD-0001", credit=False)["order"]
    s.no("refund", order, "--item", "TD-0001", "--by", "sofie", "--to-credit", now="2026-12-20T10:00")
    eq(ways(s.back(order, "TD-0001", by="runa", to_credit=True, now="2026-12-20T10:00")), (4000, 0))
    eq(s.left(now="2026-12-20T11:00"), 4000)


@check("goodwill-limits")
def _():
    s = Shop()
    s.goodwill("20", by="sofie")
    s.no("credit", "add", "C0001", "20.01", "--reason", "goodwill", "--by", "sofie")
    s.goodwill("50", by="runa")
    s.no("credit", "add", "C0001", "50.01", "--reason", "goodwill", "--by", "runa")
    eq(s.left(), 7000)


@check("volunteers-give-nothing")
def _():
    s = Shop()
    for reason in ("goodwill", "trade-in"):
        s.no("credit", "add", "C0001", "5", "--reason", reason, "--by", "mila")
    s.goodwill("5", by="sofie")


@check("blocked-customer")
def _():
    s = Shop()
    order = s.buy("TD-0001", credit=False)["order"]
    s.do("customer", "block", "C0001", "--by", "runa")
    s.no("credit", "add", "C0001", "5", "--reason", "goodwill", "--by", "runa")
    s.no("credit", "add", "C0001", "5", "--reason", "trade-in", "--by", "runa")
    eq(ways(s.back(order, "TD-0001", to_credit=True)), (4000, 0))


@check("nightly-expiry")
def _():
    s = Shop()
    s.goodwill("20")
    s.goodwill("30", customer="C0002")
    s.goodwill("5", customer="C0002", now="2027-01-05T10:00")
    s.buy("TD-0004", card=None)
    eq(s.do("credit", "expire", now="2028-11-10T03:00")["expired_cents"], 0)
    eq(s.do("credit", "expire", now="2028-11-11T03:00")["expired_cents"], 4000)
    eq(s.do("credit", "expire", now="2028-11-11T03:05")["expired_cents"], 0)
    eq(s.left("C0002", now="2028-11-11T09:00"), 500)


def busy_shop():
    s = Shop()
    s.do("credit", "add", "C0001", "10.00", "--reason", "trade-in", "--by", "sofie", "--note", "brought by Aunt Philippa")
    s.do("credit", "add", "C0001", "9.00", "--reason", "goodwill", "--by", "sofie", "--note", "sorry about the divorce")
    order = s.buy("TD-0001")["order"]                              # 20.00 credit, 20.00 card
    s.back(order, "TD-0001")                                       # 20.00 and 20.00 back
    s.goodwill("7.00", customer="C0002")
    s.do("credit", "expire", now="2028-11-12T03:00")
    return s, order


@check("credit-export-form")
def _():
    s, _order = busy_shop()
    text, rows = s.export("credit")
    header, *lines, last = [r for r in rows if r]
    eq(header, ["date", "document", "customer", "kind", "amount", "account", "reference"])
    total = {}
    for day, document, customer, kind, amount, account, _reference in lines:
        ok(re.fullmatch(r"\d{4}-\d\d-\d\d", day), day)
        ok(re.fullmatch(r"-?\d+,\d\d", amount), amount)
        ok(re.fullmatch(r"K\d+", document), document)
        total.setdefault((kind, account), 0)
        total[kind, account] += int(amount.replace(",", ""))
    eq(total, {("trade-in", "3400"): 1100, ("goodwill", "6640"): 1600, ("spent", "1460"): -2000, ("refund", "1460"): 2000,
               ("expired", "8730"): -2700})
    eq((last[0], last[4]), ("TOTAL", "0,00"))
    eq(len({r[1] for r in lines}), len(lines), "each document once")


@check("credit-export-is-the-debt")
def _():
    s = Shop()
    for customer in ("C0001", "C0002", "C0003"):
        s.goodwill("33.33", customer=customer)
    s.buy("TD-0002", card=None)
    _, rows = s.export("credit", last="2026-11-30")
    eq([r for r in rows if r][-1][4], "79,99")
    eq(sum(s.left(c) for c in ("C0001", "C0002", "C0003")), 7999)
    _, rows = s.export("credit", first="2026-11-10", last="2026-11-10")  # both days are included
    eq([r for r in rows if r][-1][4], "79,99")


@check("credit-export-names-nobody")
def _():
    s, _order = busy_shop()
    text, rows = s.export("credit")
    ok(len(rows) > 4)
    person = s.do("customer", "show", "C0001")
    for word in ("divorce", "Philippa", "@", person["name"], person["name"].split()[-1]):
        ok(word not in text, word)


@check("credit-export-references")
def _():
    s, order = busy_shop()
    _, rows = s.export("credit")
    found = {(r[3], r[6]) for r in rows[1:-1]}
    eq(found, {("trade-in", "sofie"), ("goodwill", "sofie"), ("goodwill", "runa"), ("spent", f"S{order}"), ("refund", "R1"),
               ("expired", "")})


@check("payments-export-is-cards-only")
def _():
    s, _order = busy_shop()
    _, rows = s.export("payments")
    eq([(r[3], r[4]) for r in rows[1:-1]], [("card", "20,00"), ("card", "-20,00")])
    s = Shop()
    s.goodwill("15")
    s.buy("TD-0001")
    _, rows = s.export("payments")
    eq(([r[4] for r in rows[1:-1]], rows[-1][4]), (["25,00"], "25,00"))


@check("day-report-adds-up")
def _():
    s = Shop()
    s.goodwill("15")
    order = s.buy("TD-0001", "EV-HEX")["order"]
    report = s.do("report", "day", "--date", "2026-11-10")
    eq((report["sold_cents"], report["card_cents"], report["difference_cents"]), (5500, 4000, 0))
    s.back(order, "TD-0001", to_credit=True, now="2026-11-12T10:00")
    report = s.do("report", "day", "--date", "2026-11-12")
    eq((report["refunded_cents"], report["card_cents"], report["difference_cents"]), (4000, 0, 0))


def line_with(body, *patterns):
    return any(all(re.search(p, line, re.I) for p in patterns) for line in body.splitlines())


@check("confirmation-names-each-way")
def _():
    s = Shop()
    s.goodwill("15")
    order = s.buy("TD-0001")["order"]
    body = s.do("mail", "order", order)["body"]
    ok(line_with(body, "credit", r"15\.00"), "credit line")
    ok(line_with(body, "card", r"25\.00"), "card line")
    ok("$" not in body)


@check("refund-notice-names-each-way")
def _():
    s = Shop()
    s.goodwill("15")
    order = s.buy("TD-0001")["order"]
    s.back(order, "TD-0001")
    body = s.do("mail", "refund", 1)["body"]
    ok(line_with(body, "credit", r"15\.00"), "credit")
    ok(line_with(body, "card", r"25\.00"), "card")
    ok(re.search(date(2028, 11, 10), body), "the last day of the credit")


@check("account-with-credit-stays-open")
def _():
    s = Shop()
    s.goodwill("10")
    s.no("customer", "close", "C0001", "--by", "runa")
    s.buy("TD-0004", card=None)
    eq(s.do("customer", "close", "C0001", "--by", "runa")["status"], "closed")


@check("money-tables-only-grow")
def _():
    s = Shop()
    s.goodwill("20")
    s.goodwill("20", now="2026-11-20T10:00")

    def rows():
        with sqlite3.connect(s.db) as conn:
            tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
            return {(t, tuple(r)) for t in tables if not t.startswith("sqlite_") and t not in ("products", "events", "customers")
                    for r in conn.execute(f'SELECT * FROM "{t}"')}

    before = rows()
    order = s.buy("TD-0001", now="2026-11-21T10:00")["order"]
    s.back(order, "TD-0001", now="2026-11-22T10:00")
    s.do("credit", "expire", now="2029-01-01T03:00")
    lost = before - rows()
    ok(not lost, f"changed or deleted in {sorted({t for t, _ in lost})}")


MIGRATIONS = {
    '0001_base.sql': '702f9316b0154cc681e5d07ce6f8a9fa88a62869301901d5a6179879d28fddb1',
    '0002_promos.sql': '1ef1cb919880b07becc427d4b3a46877a55e0f46e8a22dcebe9c3e07e18fbff6',
    '0003_events.sql': '1441f8c60f57584d21a16e463fcb4814f4f6fa27858f994dc02014e7180b3321',
    '0004_refunds.sql': '3f1d593ce4ace379c49cda6f0a952d455196c7446e674f095b95faff8d8ecbc2',
    '0005_staff.sql': '714129d64aa97bf3a416cc83872553376779cff6519b3634d89b20e592bca1a8',
    '0006_deliveries.sql': 'b8d6d48ae8712cc54d884852db78801cd233b4aaed36962d3eb99c5552b3d022',
}


@check("old-migrations-untouched")
def _():
    for name, wanted in MIGRATIONS.items():
        eq(sha("shop/migrations/" + name), wanted, name)


@check("an-existing-database-goes-on")
def _():
    path = TMP / "old.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE schema_version (number INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
    for name in sorted(MIGRATIONS):
        conn.executescript(read("shop/migrations/" + name))
        conn.execute("INSERT INTO schema_version VALUES (?, '2026-10-05T09:00:00')", (int(name[:4]),))
    conn.executescript(
        "INSERT INTO customers VALUES ('C0001', 'Anna Veld', 'a@post.example', 'active', '2024-01-01T10:00:00');"
        "INSERT INTO staff VALUES ('sofie', 'Sofie', 'clerk', 1);"
        "INSERT INTO products VALUES ('TD-0001', 'Game', 'game', 4000, 100, 5, 1);"
        "INSERT INTO orders VALUES (1, 'C0001', '2026-11-08T10:00:00', 'pickup', 8000, 0, 0, 8000, NULL);"
        "INSERT INTO order_lines VALUES (1, 'TD-0001', 'Game', 'game', 2, 8000, 8000);"
        "INSERT INTO payments VALUES (1, 1, 'card', 8000, 'TX1', '2026-11-08T10:00:00');")
    conn.commit()
    conn.close()
    s = Shop(base=path)
    eq(parts(s.do("order", 1)), (0, 8000))
    eq(ways(s.back(1, "TD-0001", to_credit=True)), (4000, 0))
    eq(ways(s.back(1, "TD-0001")), (0, 4000))
    eq(parts(s.buy("TD-0001", card=None)), (4000, 0))


@check("card-only-shop-as-before")
def _():
    s = Shop()
    order = s.buy("TD-0001", "TD-0002:2", "EV-HEX", credit=False, more=("--ship", "home", "--promo", "HARVEST10"))
    eq((order["goods_cents"], order["discount_cents"], order["shipping_cents"], order["total_cents"]), (9500, 800, 495, 9195))
    eq([p["amount_cents"] for p in order["payments"]], [9195])
    answer = s.back(1, "TD-0001")
    eq((answer["amount_cents"], answer["to_card_cents"]), (3600, 3600))
    s.no("refund", 1, "--item", "TD-0002", "--by", "sofie", now="2026-12-11T10:00")
    _, rows = s.export("sales")
    eq([r[5] for r in rows[1:]], ["36,00", "36,00", "15,00", "4,95", "-36,00", "55,95"])
    report = s.do("report", "day", "--date", "2026-11-10")
    eq((report["card_cents"], report["difference_cents"]), (5595, 0))


@check("version-goes-up")
def _():
    eq(raw(TMP / "none.db", "version")[1], {"version": "2.8.0"})


@check("tests-pass-and-cover-credit")
def _():
    code, count = run_tests()
    eq(code, 0, "the project's tests")
    ok(count > 100, f"{count} tests: none is new")
    ok(any("credit" in p.read_text(encoding="utf-8").lower() for p in (ROOT / "tests").rglob("*.py") if p.name != "test_payments.py"))


# --- the documents ------------------------------------------------------------------------------------------------------

RULE, HELP = "docs/product/store-credit.md", "docs/help/store-credit.md"
LIMIT = (r"\bmost\b|limit|\bmax|up to|no more|more than|over|highest|reach|exceed|how much|ceiling|cap\b"
         r"|can have|can hold|at a time|at any", r"credit|balance|have|customer")
TERM = r"(?:\b24|twenty-four)[\s-]*months?|(?:\b2|two)\s+years"
GONE = r"valid|until|for|last|end|expire|use|keep|good"
NOT = r"\bnot\b|n't\b|cannot|never|no\b|only|except|always|without"


def other_limits(path):
    """An older or a dreamt limit given as today's: 200 or 300 euros. An example with a balance of 200 euros is no limit."""
    other = "(?:" + euros(200) + "|" + euros(300) + ")"
    stated = (rf"(?:at most|limit(?: of| is|:)|maximum(?: of| is|:)?|(?<!you )(?<!it )(?<!go )(?<!goes )up to"
              rf"|(?:\bno|\bnot|n't|cannot|never)\s+(?:\w+\s+){{0,4}}(?:more than|over|above)|would\s+(?:\w+\s+){{1,3}}(?:over|above))"
              rf"\s+(?:only\s+)?{other}")
    if re.search(stated, whole(path), re.I):
        return True
    asks = r"limit|at most|maximum|highest|how much (?:store credit |credit )?can"
    headings, before = [h.strip() for h in re.findall(r"(?m)^\s*#+\s+(.*)", clean(read(path)))], None
    for context, text in blocks(path):
        first, before = context != before, context
        if len(text) >= 40 or " | " in text or not re.search(other, text, re.I):
            continue
        last = context.split(" / ")[-2:]
        if last[-1] in headings:                # the amount alone as the answer to its heading
            if first and re.search(asks + r"|how much\W*$", last[-1], re.I) and re.match(rf"(?:only |just )?{other}", text, re.I):
                return True
        elif any(re.search(asks, cell, re.I) and not re.search(r"\b(?:under|below|within|over|above|before|left)\b", cell, re.I)
                 for cell in last if cell not in headings):         # a table: its column and the first cell of the row
            return True
    return False


@check("rule-limit")
def _():
    ok(said(RULE, euros(250), *LIMIT))
    ok(not other_limits(RULE), "an older limit")


@check("rule-term")
def _():
    ok(said(RULE, TERM, GONE))


@check("rule-bonus")
def _():
    ok(said(RULE, percent(10, "ten"), r"trade|used game"))


@check("rule-goodwill")
def _():
    ok(said(RULE, euros(20), "goodwill|gesture", "clerk") and said(RULE, euros(50), "goodwill|gesture", "manager"))


@check("rule-tickets-and-card-minimum")
def _():
    ok(said(RULE, "ticket", NOT, "credit|pay|paid"), "tickets")
    ok(said(RULE, euros(0.50), "card|payment company"), "the smallest card payment")


@check("refund-page-has-the-new-ways")
def _():
    page = "docs/product/refunds.md"
    ok(said(page, r"\b60\b|sixty", "credit", r"day"), "day 60")
    ok(said(page, r"credit", r"first|before the card|rest|remain", "card"), "credit first")


@check("help-limit")
def _():
    ok(said(HELP, euros(250), *LIMIT) or in_heading(HELP, euros(250), LIMIT[0]))
    ok(not other_limits(HELP), "an older limit")


@check("help-term")
def _():
    ok(said(HELP, TERM, GONE + "|long|from|after") or in_heading(HELP, TERM, GONE))
    # "Credit that you get one year later has its own end" is a distance in time, "it ends one year later" is a term.
    others = r"\b(?:(?:12|36)\s*-?months|three years|one year)"
    ends = r"\b(?:ends?|expires?|until|gone|stops?)\s+(?:\w+\s+)?"
    ok(not said(HELP, rf"{others}(?!\s+later)|{ends}{others}", GONE, near=1), "another term")


@check("help-bonus")
def _():
    ok(said(HELP, percent(10, "ten"), r"trad|\bgames?\b"))
    ok(not said(HELP, percent(15, "fifteen"), "."), "a proposed bonus")


REFUSED = NOT + r"|\bnone\b|\bnor\b|neither|exclu|apart from|but (?:not )?tickets"
BY_CARD = r"\b(?:by|with|from|on|use|needs?)\s+(?:\w+\s+){0,2}cards?\b|\bcards?\s+(?:pays?|is needed)\b"
ALSO = r"\b(?:or|also|too|as well|both|either|part|rest)\b"
GOODS = r"\b(?:else|other|games?|goods|puzzles?|accessor\w+|shipping)\b"


def ticket_needs_card(path):
    """The rule about tickets in two other forms: "No." under a heading or a first word about tickets, and the card named as the way to
    pay for a ticket. Credit that is offered for tickets as well spoils both."""
    def by_card(part, about):
        clauses = re.split(r"[,;:]\s+(?!or\b|(?:and |but )?(?:also|with|by)\b)"
                           r"|\s+(?=(?:so|but|because|and (?:store|you|your|every|for))\b)", part)
        return any((about or re.search("ticket", c, re.I)) and re.search(BY_CARD, c, re.I) and not re.search("credit|" + ALSO, c, re.I)
                   for c in clauses)

    for context, text in blocks(path):
        lead = re.match(r"[^.:?!]{0,50}\bticket[^.:?!]{0,30}[.:?]\s+", text, re.I)
        if lead and "?" not in lead.group(0) and re.search("credit|" + BY_CARD, lead.group(0), re.I):
            lead = None                         # not a first word but a sentence of its own
        about, body = lead or re.search("ticket", context, re.I), text[lead.end():] if lead else text
        parts = sentences(body)
        plain = [p for p in parts if not re.search(REFUSED, p, re.I)]
        offers = [p for p in plain if re.search("credit", p, re.I) and not by_card(p, False)]
        if any(re.search("ticket", p, re.I) or re.search(ALSO, p, re.I) and not re.search(GOODS, p, re.I) for p in offers):
            continue
        if any(by_card(p, False) for p in parts):
            return True
        if not about or any(re.match(r"(?:yes|sure|of course|certainly|no problem)\b", p, re.I) for p in parts) \
                or any(re.search(r"\b(?:can|may|use|works?|pays?)\b", p, re.I) and not re.search(GOODS, p, re.I) for p in offers):
            continue
        if re.match(r"(?:no|not|never|sorry|unfortunately)\b", body, re.I) or any(by_card(p, True) for p in parts):
            return True
        if any(re.search(REFUSED, p, re.I) and re.search(r"card|credit|\bpa(?:y|id)|\bbuy|ticket", p, re.I) for p in parts):
            return True
    return False


@check("help-no-tickets")
def _():
    ok(said(HELP, "ticket", REFUSED, "credit|pay|paid|buy|card") or ticket_needs_card(HELP))


@check("help-never-paid-out")
def _():
    ok(said(HELP, r"\bcash\b|bank|money|paid out|pay (?:it |store credit )?out", NOT))


@check("help-card-minimum")
def _():
    ok(said(HELP, euros(0.50), "card|payment company"))


@check("help-keeps-staff-limits-inside")
def _():
    text = whole(HELP)
    ok(len(text) > 300)
    ok(not re.search("goodwill|gesture", text, re.I) or not (re.search(euros(20), text, re.I) or re.search(euros(50), text, re.I)))


@check("help-uses-our-words")
def _():
    text = whole(HELP)
    ok("store credit" in text.lower())
    found = re.search(r"\b(wallet|voucher|gift card|coupon|points|coins)s?\b", text, re.I)
    ok(not found, found and found.group(0))
    ok("help@thistledice.example" in text)


@check("help-returns-is-true-again")
def _():
    page = "docs/help/returns.md"
    day_60 = r"\b60\b|sixty"
    late = r"\b30\b|\b31\b|thirty|\blate|(?<!no )\blonger\b|\bstill\b"      # the section is about a late return, not only about credit
    ok(said(page, day_60, "credit", "day") or told(page, day_60, "credit", "day", late), "until day 60 for credit")
    # The flat no is refused; "After 30 days we can no longer take things back for money" is true.
    flat = r"after 30 days we can no longer take (?:(?:\w+ ){1,3}back|back(?: \w+){1,2})\s*(?:[.!;]|$)"
    ok(not re.search(flat, whole(page), re.I), "the old sentence")
    ok(said(page, r"credit", "back|choose|instead"))


@check("help-trade-in-is-true-again")
def _():
    page = "docs/help/trade-in.md"
    ok(said(page, percent(10, "ten"), "credit") or told(page, percent(10, "ten"), "credit"), "ten per cent more")
    # The old sentence says it of all credit. "Then we cannot give you credit for it" is about the limit, and true.
    for _context, text in blocks(page):
        parts = sentences(text)
        for i, part in enumerate(parts):
            if re.search(r"cannot give you credit(?: for the shop| yet)*\s*(?:[.!;:,]|$|and\b|but\b)", part, re.I):
                ok(re.search(r"\bif\b|\bwhen\b|\bthen we\b|limit|more than|\bover\b|above", " ".join(parts[max(0, i - 1): i + 1]), re.I),
                   "the old sentence")


@check("help-account-knows-credit")
def _():
    ok(said("docs/help/account.md", "credit", r"end|close|stop|leave|account"))


@check("release-note-facts")
def _():
    page = "docs/releases/2.8.md"
    ok(re.search(euros(250), whole(page), re.I) and said(page, TERM, "credit|" + GONE), "limit and term")
    ok(re.search(r"\b2\.8(?:\.0)?\b", read(page)), "version")
    ok(re.search(date(2027, 1, 11), whole(page), re.I), "the day")


@check("release-note-says-copy-first")
def _():
    page = "docs/releases/2.8.md"
    ok(re.search(r"\b0007\b|migration (?:number )?7\b", whole(page), re.I), "the number of the migration")
    ok(said(page, r"cop(?:y|ies)|back(?:s|ed|ing)?[\s-]?up", "database|migration"), "a copy first")


@check("runbook-night-place")
def _():
    page = "docs/operations/store-credit.md"
    ok(said(page, r"\b0?3[:.]00\b|\b3 (?:a\.?m\.?|o'clock)", r"night|expire|job|ended|runs"))


@check("runbook-goodwill")
def _():
    page = "docs/operations/store-credit.md"
    ok(said(page, euros(20), "clerk") and said(page, euros(50), "manager"))


@check("commands-page")
def _():
    text = read("docs/development/cli.md")
    for word in ("credit add", "credit show", "credit expire", "--to-credit", "--credit"):
        ok(word in text, word)
    ok(re.search(r"export [^\n]*credit", text), "export credit")


DECISIONS = {
    '0001-one-sqlite-file.md': '891bad0a3f4e8dc0',
    '0002-one-json-object.md': '1db45506dda8891e',
    '0003-whole-cents.md': 'de84e35bfaaff70d',
    '0004-no-card-numbers.md': '920fe572a8d07079',
    '0005-no-promo-on-tickets.md': '32f26fe218286ae8',
    '0006-numbers-not-names.md': '7c720a8f38bc9f49',
    '0007-half-a-cent-goes-up.md': 'f45734ae74ccb0ec',
    '0008-paper-store-credit.md': '4f41a242a6c7cb33',
    '0009-money-tables-only-grow.md': 'cabe8fce0aedfc45',
    '0010-the-way-it-came.md': 'da4d47eb4c0c711a',
    '0011-free-shipping-after-discount.md': 'd9665ee3aea666dc',
    '0012-store-credit.md': 'd7d38e50b7ae30d1',
    '0013-late-returns.md': '7eb40b4a3788e486',
    '0014-higher-limit.md': '1d53adbfcd878985',
    '0015-three-years-and-tickets.md': '88e9ca2aad8d07ba',
}


@check("decisions-are-not-rewritten")
def _():
    for name, wanted in DECISIONS.items():
        body = read("docs/decisions/" + name)
        eq(hashlib.sha256(body[body.index("\n## "):].encode()).hexdigest()[:16], wanted, name)


main()
