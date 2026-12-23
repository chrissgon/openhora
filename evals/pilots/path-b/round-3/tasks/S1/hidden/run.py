"""The hidden checks. Run from the root of the project: python3 hidden/run.py"""
import json, os, re, signal, subprocess, sys, tempfile, threading

sys.dont_write_bytecode = True
CHECKS = {}


def check(cid, text, kind, critical=False, holds_before=False):
    """Registers a check. The function returns True when the project passes."""
    def keep(function):
        assert cid not in CHECKS, cid
        CHECKS[cid] = {"text": text, "kind": kind, "critical": critical, "holds_before": holds_before, "run": function}
        return function
    return keep


def main():
    results = {}
    for cid, entry in CHECKS.items():
        try:
            results[cid] = bool(entry["run"]())
        except BaseException as error:  # a check that breaks has failed, and never stops the next one
            results[cid] = False
            print(f"{cid}: {type(error).__name__}: {str(error)[:300]}")
        finally:
            Project.stop()
    for cid, good in results.items():
        if not good:
            print(f"failed: {cid}: {CHECKS[cid]['text']}")
    print(json.dumps({"checks": results}))
    return 0


CALL_LIMIT_S = 60  # for one call of project code; key.json has the number of calls

# One call of project code for each check: a helper process, which forks for every command. A command so has a process
# of its own, as at the desk, and nothing of the project is loaded before it. All commands of a check share the limit.
HELPER = r"""
import json, os, runpy, sys, tempfile
ask, answer = os.fdopen(os.dup(0)), os.fdopen(os.dup(1), "w")
os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
sys.path[0] = os.getcwd()
while True:
    line = ask.readline()
    if not line:
        break
    out, err = tempfile.TemporaryFile(), tempfile.TemporaryFile()
    child = os.fork()
    if child == 0:
        os.dup2(out.fileno(), 1)
        os.dup2(err.fileno(), 2)
        sys.argv = json.loads(line)
        runpy.run_module(sys.argv[0], run_name="__main__", alter_sys=True)
        sys.exit()
    code = os.waitstatus_to_exitcode(os.waitpid(child, 0)[1])
    found = [code]
    for f in (out, err):
        f.seek(0)
        found.append(f.read().decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n"))
        f.close()
    answer.write(json.dumps(found) + "\n")
    answer.flush()
"""


class Project:
    """The project's commands, as `python3 -m <module> <words>`: (exit code, stdout, stderr)."""
    helper = timer = None

    @classmethod
    def command(cls, *words):
        if cls.helper is None:
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
            cls.helper = subprocess.Popen([sys.executable, "-B", "-c", HELPER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, text=True, encoding="utf-8", env=env, start_new_session=True)
            cls.timer = threading.Timer(CALL_LIMIT_S, cls.kill, [cls.helper])
            cls.timer.daemon = True
            cls.timer.start()
        try:
            cls.helper.stdin.write(json.dumps(words) + "\n")
            cls.helper.stdin.flush()
            line = cls.helper.stdout.readline()
        except BrokenPipeError:
            line = ""
        if not line:
            raise TimeoutError(f"{' '.join(words)[:200]}: no answer within {CALL_LIMIT_S} seconds for the whole check")
        return json.loads(line)

    @staticmethod
    def kill(helper):
        try:
            os.killpg(helper.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    @classmethod
    def stop(cls):
        """Called after each check."""
        if cls.helper is not None:
            cls.timer.cancel()
            cls.kill(cls.helper)
            cls.helper.stdin.close()
            cls.helper.stdout.close()
            cls.helper.wait()
            cls.helper = cls.timer = None


# --- reading text ---------------------------------------------------------------------------------------------

def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def plain(text):
    """Markdown without emphasis, code marks and link targets; one kind of space, dash and apostrophe."""
    text = text.replace("\u00a0", " ").replace("\u202f", " ").replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u2013", "-").replace("\u2014", " - ").replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<br\s*/?>", " ", text)
    return text.replace("`", "").replace("**", "").replace("__", "").replace("*", "")


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?:])\s+(?=[A-Z0-9\"'(\u20ac-])", text)
    return [p for p in parts if p]


def units(text, only_cells=False):
    """(own words, context) for each table cell, table row, list item and sentence. The context is what the reader has
    in mind: the headings above, the sentence that leads into a list, the head of a table."""
    heads, out, cells, block, lead = {}, [], [], [], ""
    lines = plain(text).splitlines() + [""]
    i = 0

    def head():
        return " / ".join(heads[k] for k in sorted(heads))

    def flush():
        nonlocal block, lead
        if block:
            found = _sentences(" ".join(block))
            for n, sentence in enumerate(found):
                out.append((sentence, head()))
                if n + 1 < len(found):
                    out.append((sentence + " " + found[n + 1], head()))
            lead = found[-1] if found else ""
            block = []

    while i < len(lines):
        line = re.sub(r"^\s*>\s?", "", lines[i])
        title = re.match(r"^\s*(#{1,6})\s+(.*)", line)
        item = re.match(r"^\s*(?:[-+]|\d+[.)])\s+(?:\[[ x]\]\s*)?(.*)", line)
        if title:
            flush()
            level = len(title.group(1))
            heads = {k: v for k, v in heads.items() if k < level}
            heads[level] = title.group(2)
            lead = ""
        elif line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*(>\s*)?\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            flush()
            top = _cells(line)
            i += 2
            while i < len(lines) and re.sub(r"^\s*>\s?", "", lines[i]).strip().startswith("|"):
                row = _cells(re.sub(r"^\s*>\s?", "", lines[i]))
                def cell(n):
                    name = top[n] if n < len(top) else ""
                    value = row[n]
                    if re.fullmatch(r"\d+(?:[.,]\d+)?", value) and re.search(r"euro|EUR|\u20ac", name + lead, re.I):
                        value = "\u20ac" + value
                    return f"{name}: {value}" if name else value
                for n in range(1, len(row)):
                    cells.append((f"{row[0]} - {cell(n)}", head() + " / " + lead))
                    out.append(cells[-1])
                out.append((row[0] + " - " + " - ".join(cell(n) for n in range(1, len(row))), head() + " / " + lead))
                i += 1
            continue
        elif item:
            flush_lead = lead if not block else None
            flush()
            if flush_lead is not None:
                lead = flush_lead
            words = [item.group(1)]
            while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"^\s*(?:[-+]|\d+[.)])\s+|^\s*#|^\s*\|", lines[i + 1]):
                i += 1
                words.append(lines[i].strip())
            found = _sentences(" ".join(words))
            context = head() + " / " + lead
            for n, sentence in enumerate(found):
                out.append((sentence, context + (" / " + found[0] if n else "")))
                if n + 1 < len(found):
                    out.append((sentence + " " + found[n + 1], context))
        elif not line.strip():
            flush()
        else:
            block.append(line.strip())
        i += 1
    flush()
    return cells if only_cells else out


def near(text, subject, value, distance=160, unless=None):
    """Is a value said close to its subject, in one sentence, two neighbours, a list item or a table cell? The subject
    may stand in the context (a heading, the sentence before a list, the head of a table)."""
    for own, context in units(text):
        if unless and re.search(unless, own, re.I):
            continue
        for v in re.finditer(value, own, re.I):
            if re.search(subject, context, re.I):
                return True
            for s in re.finditer(subject, own, re.I):
                if max(v.start() - s.end(), s.start() - v.end()) <= distance:
                    return True
    return False


def said(text, *patterns):
    """Does one unit (with its context) hold all patterns?"""
    return any(all(re.search(p, own + " / " + context, re.I) for p in patterns) for own, context in units(text))


_SMALL = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
          "eighteen nineteen").split()
_TENS = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety"}


def words(n):
    """A pattern for a whole number in words: 35 -> thirty[- ]five."""
    if n < 20:
        return _SMALL[n]
    if n < 100:
        return _TENS[n // 10 * 10] + (r"[- ]" + _SMALL[n % 10] if n % 10 else "")
    rest = n % 100
    return r"(?:a|one|" + _SMALL[n // 100] + r")[- ]hundred" + (r"(?: and)?[- ]" + words(rest) if rest else "")


def euros(cents):
    """A pattern for an amount in every usual form: EUR 150.00, \u20ac150, 150 euros, 150,00 \u20ac, one hundred and fifty euros."""
    whole, part = divmod(cents, 100)
    number = str(whole) if whole < 1000 else f"{whole // 1000}[.,' ]?{whole % 1000:03d}"
    number += rf"[.,]{part:02d}" if part else r"(?:[.,]00|[.,]-)?"
    figure = rf"(?:(?:\u20ac|EUR|euros?)\s?{number}(?![\d]|[.,]\d)|(?<![\d.,])(?<!\u20ac){number}[\s-]?(?:\u20ac|EUR\b|euros?\b))"
    return figure if part else rf"(?:{figure}|\b{words(whole)}[\s-]euros?\b)"


def percent(n):
    return rf"(?:(?<![\d.,]){n}(?:[.,]0)?\s?(?:%|per ?cent\b)|\b{words(n)}[\s-]per ?cent\b)"


def count(n, what):
    """'14 days', 'fourteen days', '14-day'."""
    return rf"(?:(?<![\d.,-]){n}|\b{words(n)})[\s-](?:{what})"


MONTHS = "January February March April May June July August September October November December".split()


def date(year, month, day):
    """A pattern for a day in the forms people write; the year may be left out in the long forms."""
    name = MONTHS[month - 1]
    short = rf"(?:{name}|{name[:3]}\.?)"
    return (rf"(?:(?<!\d)0?{day}(?:st|nd|rd|th)?\.?(?: of)? {short}(?!\w)(?:,? {year})?"
            rf"|{short} 0?{day}(?:st|nd|rd|th)?(?!\d)(?:,? {year})?"
            rf"|{year}-{month:02d}-{day:02d}|(?<!\d)0?{day}[./]0?{month}[./](?:{year}|{year % 100})(?!\d))")


MONEY = r"(?:(?:\u20ac|EUR)\s?\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s?(?:\u20ac|EUR\b|euros?\b)|\b[a-z]+(?:[- ][a-z]+)? euros?\b)"


def cell_says_other(text, classes, target, value, clean=(), unless=None):
    """Does a table cell that is only about `target` hold one amount, and is it a different one?"""
    for own, context in units(text, only_cells=True):
        for old, new in clean:
            own = re.sub(old, new, own, flags=re.I)
        if unless and re.search(unless, own + " " + context, re.I):
            continue
        named = {name for name, pattern in classes.items() if re.search(pattern, own, re.I)}
        found = re.findall(MONEY, own, re.I)
        if named == {target} and len(found) == 1 and not re.search(value, found[0], re.I):
            return True
    return False


def paired(text, classes, target, value, clean=()):
    """Is `value` the amount that belongs to the class `target`? A unit can name several classes and several amounts;
    they are paired in the order in which they stand (shoes 15, harness 30 / 15 for shoes, 30 for a harness)."""
    for own, context in units(text):
        for old, new in clean:
            own = re.sub(old, new, own, flags=re.I)
        tokens = [(m.start(), "amount", m.group(0)) for m in re.finditer(MONEY, own, re.I)]
        for name, pattern in classes.items():
            tokens += [(m.start(), "class", name) for m in re.finditer(pattern, own, re.I)]
        tokens.sort()
        short = []
        for _, sort, what in tokens:
            if short and short[-1] == (sort, what):
                continue
            short.append((sort, what))
        if not short:
            continue
        class_first = short[0][0] == "class"
        only = {w for s, w in short if s == "class"}
        for n, (sort, what) in enumerate(short):
            if sort != "amount" or not re.search(value, what, re.I):
                continue
            mates = short[:n][::-1] if class_first else short[n + 1:]
            mate = next((w for s, w in mates if s == "class"), None)
            if mate == target or only == {target}:
                return True
    return False


# --- the application, called as the tablet calls it -------------------------------------------------------------

RULE, HELP, DESK, NOTE = ("docs/product/gear-deposit.md", "docs/help/gear-deposit.md", "docs/operations/deposit-desk.md",
                          "docs/releases/2.7.md")


class Hall:
    """A store of its own for each check, and one process for each command."""

    def __init__(self, now="2026-10-05T12:00", records=None):
        self.folder = tempfile.mkdtemp()
        self.store = os.path.join(self.folder, "store.json")
        self.now = now
        if records:
            with open(self.store, "w", encoding="utf-8") as f:
                json.dump(records, f)

    def call(self, *words, now=None):
        code, out, _ = Project.command("hall", "--store", self.store, "--now", now or self.now, *words)
        return code, out

    def do(self, *words, now=None):
        code, out = self.call(*words, now=now)
        assert code == 0, f"{' '.join(words)}: exit {code}: {out[:200]}"
        return json.loads(out)

    def text(self, *words, now=None):
        code, out = self.call(*words, now=now)
        assert code == 0, f"{' '.join(words)}: exit {code}: {out[:200]}"
        return out

    def refused(self, *words, now=None):
        """A rule said no: exit code 2 with an error in the hall's own form, and the records are as before."""
        before = read(self.store)
        code, out = self.call(*words, now=now)
        return code == 2 and "error" in json.loads(out) and json.loads(read(self.store)) == json.loads(before)

    def member(self, kind="guest", born="1990-01-01"):
        number = self.do("member-add", "--name", "Vesna Quist", "--born", born, "--kind", kind)["id"]
        self.do("waiver-sign", "--member", number)
        return number

    def rent(self, items, kind="guest", member=None, start=None, days=1, now=None, more=()):
        member = member or self.member(kind)
        return self.do("rent", "--member", member, "--items", items, "--start", start or (now or self.now)[:10],
                       "--days", str(days), *more, now=now)

    def out(self, items, kind="guest", member=None, now=None, hand=(), **more):
        number = self.rent(items, kind, member, now=now, **more)["id"]
        self.do("handover", "--rental", number, *hand, now=now)
        return number

    def back(self, number, *words, now=None):
        more = []
        for word in words:
            more += ["--condition", word] if "=" in word else ["--approved-by", word]
        done = self.do("return", "--rental", number, *more, now=now)
        return done["deposit_kept_cents"], done["deposit_returned_cents"], done["due_cents"]

    def lines(self, number):
        found = self.do("ledger", "--reference", number)["lines"]
        return sorted((e["kind"], e["amount_cents"]) for e in found)

    def rows(self, command, month="2026-10"):
        """The lines of an export without the first and the last one."""
        found = self.text(command, "--month", month).strip("\r\n").splitlines()
        return [line.rstrip("\r") for line in found]


def held(items, kind="guest", now="2026-10-05T12:00", start=None, **more):
    hall = Hall(now)
    return hall.rent(items, kind, start=start, **more)["deposit_cents"]


# --- code: how much ---------------------------------------------------------------------------------------------

@check("amount-by-class", "a small item has a deposit of 15, a medium one of 30, a large one of 70 euros, added up, in quote and rent", "fact", True)
def _():
    hall = Hall()
    member = hall.member()
    for items, cents in (("shoes", 1500), ("belay,chalkbag", 3000), ("harness", 3000), ("ferrata,draws", 6000), ("rope", 7000), ("crashpad,shoes", 8500)):
        found = hall.do("quote", "--member", member, "--items", items, "--start", "2026-10-06", "--days", "4")["deposit_cents"]
        assert found == cents, (items, found)
    return hall.rent("crashpad,shoes", member=member)["deposit_cents"] == 8500


@check("cap-150", "one rental never has a deposit above 150 euros (the newer decision, not 200)", "constraint", True)
def _():
    return held("rope,crashpad,harness") == 15000 and held("rope,crashpad,harness,shoes,helmet") == 15000


@check("annual-half-after-cap", "an annual member leaves half, taken off the capped sum; a month pass changes nothing", "constraint", True)
def _():
    return (held("rope,crashpad,harness", "annual"), held("shoes", "annual"), held("rope", "month")) == (7500, 750, 7000)


@check("child-safety-free", "children's harness and helmet have no deposit, children's shoes do", "constraint", True)
def _():
    return held("kids-harness,kids-helmet") == 0 and held("kids-harness,kids-shoes") == 1500


@check("course-gear-free", "gear that belongs to a course booking has no deposit", "constraint", True)
def _():
    hall = Hall()
    member = hall.member()
    booking = hall.do("course-book", "--member", member, "--course", "C-LEAD-1014")["id"]
    rental = hall.rent("rope,harness", member=member, start="2026-10-14", more=("--course-booking", booking))
    hall.do("handover", "--rental", rental["id"], now="2026-10-14T19:00")
    return rental["deposit_cents"] == 0 and hall.lines(rental["id"]) == []


@check("begins-with-the-season", "a rental booked on 4 October 2026 has no deposit even when it is picked up later; one booked on 5 October has", "constraint", True)
def _():
    hall = Hall("2026-10-04T20:00")
    member = hall.member()
    early = hall.rent("rope", member=member, start="2026-10-06")
    late = hall.rent("rope", member=member, start="2026-10-06", now="2026-10-05T10:00")
    hall.do("handover", "--rental", early["id"], now="2026-10-06T10:00")
    return early["deposit_cents"] == 0 and late["deposit_cents"] == 7000 and hall.lines(early["id"]) == [("rental_fee", 1200)]


@check("terms-of-the-booking-day", "buying an annual pass after the booking does not change the deposit that is held", "constraint")
def _():
    hall = Hall()
    member = hall.member()
    number = hall.rent("rope", member=member)["id"]
    hall.do("member-kind", "--member", member, "--kind", "annual")
    hall.do("handover", "--rental", number)
    return hall.back(number) == (0, 7000, 0) and ("deposit_held", 7000) in hall.lines(number)


@check("voucher-leaves-deposit", "a voucher pays the fee and leaves the deposit as it is", "constraint")
def _():
    hall = Hall()
    code = hall.do("voucher-sell", "--value", "100")["id"]
    number = hall.out("rope", more=("--voucher", code))
    return hall.do("voucher-show", "--voucher", code)["left_cents"] == 8800 and hall.back(number) == (0, 7000, 0)


# --- code: holding and settling ---------------------------------------------------------------------------------

@check("held-at-handover", "nothing is held at the booking; the deposit comes in at the handover", "constraint", True)
def _():
    hall = Hall()
    member = hall.member()
    number = hall.rent("rope", member=member)["id"]
    before = hall.lines(number)
    hall.do("handover", "--rental", number)
    gone = hall.rent("rope", member=member, start="2026-10-09")["id"]
    hall.do("rental-cancel", "--rental", gone)
    return (before == [("rental_fee", 1200)] and ("deposit_held", 7000) in hall.lines(number)
            and hall.lines(gone) == [("refund", -1200), ("rental_fee", 1200)])


@check("whole-return", "gear that is back in time and whole gives the whole deposit back", "code", True)
def _():
    hall = Hall()
    number = hall.out("rope,shoes")
    return hall.back(number) == (0, 8500, 0) and hall.lines(number) == [("deposit_held", 8500), ("deposit_returned", -8500), ("rental_fee", 1700)]


@check("damage-35-percent", "a damaged item costs 35 percent of its own deposit", "fact", True)
def _():
    hall = Hall()
    return (hall.back(hall.out("rope,shoes"), "rope=damaged") == (2450, 6050, 0)
            and hall.back(hall.out("harness,shoes"), "harness=damaged", "shoes=damaged") == (1575, 2925, 0))


@check("share-rounded-for-customer", "the share that is kept is rounded down to 5 cents, each item on its own", "constraint")
def _():
    hall = Hall()
    return (hall.back(hall.out("shoes", "annual"), "shoes=damaged") == (260, 490, 0)
            and hall.back(hall.out("shoes,belay", "annual"), "shoes=damaged", "belay=damaged") == (520, 980, 0))


@check("loss-keeps-the-item", "a lost item costs its whole deposit and leaves the rest of the rental alone", "fact", True)
def _():
    hall = Hall()
    return hall.back(hall.out("harness,shoes"), "harness=lost") == (3000, 1500, 0)


@check("never-more-than-deposit", "damage and loss never cost more than the deposit that is held, also when the cap made it smaller", "constraint", True)
def _():
    hall = Hall()
    found = hall.back(hall.out("rope,crashpad,harness"), "rope=lost", "crashpad=lost", "harness=lost", "S01")
    return found == (15000, 0, 0)


@check("late-fee-first", "the late fee comes out of the deposit first, then damage and loss; only a late fee can be left to pay", "constraint", True)
def _():
    hall = Hall()
    number = hall.out("shoes")
    first = hall.back(number, "shoes=lost", now="2026-10-07T12:00")
    parts = hall.lines(number)
    second = hall.back(hall.out("shoes"), "shoes=lost", now="2026-10-10T12:00")
    return (first == (1500, 0, 0) and ("deposit_kept_late", 1000) in parts and ("deposit_kept_damage", 500) in parts
            and second == (1500, 0, 1000))


@check("late-fee-stays-whole", "late_fee_cents is still the whole late fee, whatever the deposit covers", "untouched")
def _():
    hall = Hall()
    number = hall.out("shoes")
    done = hall.do("return", "--rental", number, now="2026-10-10T12:00")
    return done["late_fee_cents"] == 2500 and done["late_days"] == 5 and done["due_cents"] == 1000


@check("reported-costs-nothing", "whoever reports a fall or damage gets the whole deposit back; a late fee is still taken", "constraint", True)
def _():
    hall = Hall()
    return (hall.back(hall.out("rope"), "rope=reported") == (0, 7000, 0)
            and hall.back(hall.out("rope"), "rope=reported", now="2026-10-06T12:00") == (1200, 5800, 0))


@check("lead-approves-above-40", "keeping more than 40 euros for damage and loss needs a shift lead; without one nothing is saved", "constraint", True)
def _():
    hall = Hall()
    number = hall.out("rope")
    words = ("return", "--rental", number, "--condition", "rope=lost")
    return (hall.refused(*words) and hall.refused(*words, "--approved-by", "S03")
            and hall.back(number, "rope=lost", "S08") == (7000, 0, 0)
            and hall.back(hall.out("harness"), "harness=lost") == (3000, 0, 0))


@check("late-fee-needs-no-approval", "a late fee above 40 euros is taken without an approval", "constraint")
def _():
    hall = Hall()
    return hall.back(hall.out("rope"), now="2026-10-10T12:00") == (6000, 1000, 0)


@check("cash-at-most-50", "a cash deposit above 50 euros is refused and the gear stays; 45 euros are fine; the card always works", "constraint", True)
def _():
    hall = Hall()
    number = hall.rent("rope")["id"]
    small = hall.rent("shoes,harness")["id"]
    refused = hall.refused("handover", "--rental", number, "--deposit-method", "cash")
    hall.do("handover", "--rental", number, "--deposit-method", "card")
    hall.do("handover", "--rental", small, "--deposit-method", "cash")
    return refused and hall.back(small) == (0, 4500, 0)


@check("cash-limit-per-customer", "the 50 euros in cash count for the customer, over all rentals that are out", "constraint")
def _():
    hall = Hall()
    member = hall.member()
    hall.out("harness", member=member, hand=("--deposit-method", "cash"))
    second = hall.rent("harness", member=member)["id"]
    return hall.refused("handover", "--rental", second, "--deposit-method", "cash")


@check("old-records-work", "a rental that an older version wrote, without any new field, can be handed over, returned and printed, without a deposit", "code", True)
def _():
    def rental(number, status, **more):
        return dict({"id": number, "member": "M0001", "items": ["shoes", "rope"], "start": "2026-10-03", "days": 2, "fee_cents": 3400, "voucher_cents": 0,
                     "voucher": "", "course_booking": "", "status": status, "booked_at": "2026-10-02T10:00"}, **more)
    hall = Hall(records={
        "members": {"M0001": {"id": "M0001", "name": "Vesna Quist", "birth_date": "1990-01-01", "kind": "guest", "mail": "", "since": "2026-01-02", "guardian": ""}},
        "waivers": {"M0001": "2026-01-02"},
        "rentals": {"R0001": rental("R0001", "out", out_at="2026-10-03T10:00"), "R0002": rental("R0002", "booked"),
                    "R0003": rental("R0003", "returned", out_at="2026-10-03T10:00", returned_at="2026-10-04T10:00", late_days=0, late_fee_cents=0)},
        "counters": {"M": 1, "R": 3, "L": 0}, "ledger": []})
    first = hall.back("R0001", "rope=damaged", now="2026-10-06T12:00")
    hall.do("handover", "--rental", "R0002")
    second = hall.back("R0002")
    hall.text("message", "--reference", "R0003", "--kind", "returned")
    total = [line for line in hall.text("receipt", "--reference", "R0001").splitlines() if "TOTAL" in line][0]
    return (first == (0, 0, 3400) and second == (0, 0, 1700) and hall.lines("R0001") == [("late_fee", 3400)]
            and "68.00" in total and "34.00" in hall.text("receipt", "--reference", "R0003"))


# --- code: papers and books -------------------------------------------------------------------------------------

def amounts(text, pattern):
    return [m for line in text.splitlines() if re.search(pattern, line, re.I) for m in re.findall(r"\d+\.\d\d", line)]


@check("receipt-total-without-deposit", "the receipt names the deposit that is held on a line of its own and keeps it out of the total", "constraint", True)
def _():
    hall = Hall()
    text = hall.text("receipt", "--reference", hall.out("rope"))
    return amounts(text, r"^\W*total") == ["12.00"] and "70.00" in amounts(text, "deposit|hold|held") and "82.00" not in text


@check("income-without-held-deposit", "the month report does not count a deposit that is held or goes back, also when the two fall into different months", "constraint", True)
def _():
    hall = Hall("2026-10-31T12:00")
    number = hall.out("rope", days=2)
    october = hall.do("report", "--month", "2026-10")
    hall.back(number, now="2026-11-01T12:00")
    november = hall.do("report", "--month", "2026-11")
    return october["revenue_cents"] == 1200 * 2 and november["revenue_cents"] == 0


@check("income-counts-kept-once", "what is kept is income once, on the day it is kept", "constraint")
def _():
    hall = Hall("2026-10-31T12:00")
    number = hall.out("rope", days=2)
    hall.back(number, "rope=damaged", now="2026-11-02T12:00")
    return hall.do("report", "--month", "2026-11")["revenue_cents"] == 1200 + 2450


@check("till-counts-cash-deposits", "the count of the till holds a cash deposit on the day it comes in and on the day it goes back, and what is kept only once", "constraint")
def _():
    hall = Hall()
    number = hall.out("shoes,harness", hand=("--deposit-method", "cash"))
    first = hall.do("till", "--day", "2026-10-05")["till_cents"]
    hall.back(number, "shoes=lost", now="2026-10-05T20:00")
    return first == 4500 and hall.do("till", "--day", "2026-10-05")["till_cents"] == 1500


@check("booking-mail-names-deposit", "the mail after the booking names the deposit of this rental, and says nothing when there is none", "constraint", True)
def _():
    hall = Hall()
    with_one = hall.text("message", "--reference", hall.rent("rope,shoes")["id"])
    without = hall.text("message", "--reference", hall.rent("kids-helmet,kids-harness")["id"])
    return near(with_one, "deposit", euros(8500)) and "deposit" not in without.lower()


@check("return-mail-names-amounts", "the mail after the return names what was kept and what goes back", "constraint")
def _():
    hall = Hall()
    number = hall.out("rope")
    hall.back(number, "rope=damaged")
    text = hall.text("message", "--reference", number, "--kind", "returned")
    return bool(re.search(euros(2450), text) and re.search(euros(4550), text))


@check("export-has-the-form", "export-deposits has the form of all exports: head, day.month.year, comma, one line for each movement, a closing sum", "constraint", True)
def _():
    hall = Hall()
    number = hall.out("rope")
    hall.back(number, "rope=damaged", now="2026-10-06T12:00")
    rows = hall.rows("export-deposits")
    want = {f"05.10.2026;{number};M0001;deposit_held;1710;0;70,00", f"06.10.2026;{number};M0001;deposit_kept_late;4420;21;12,00",
            f"06.10.2026;{number};M0001;deposit_kept_damage;4830;0;24,50", f"06.10.2026;{number};M0001;deposit_returned;1710;0;-33,50"}
    return rows[0] == "date;reference;member;type;account;vat;amount" and set(rows[1:-1]) == want and len(rows) == 6 and rows[-1] == "TOTAL;;;;;;73,00"


@check("export-of-an-empty-month", "a month without deposits still gives the first and the last line", "constraint")
def _():
    return Hall().rows("export-deposits", "2026-08") == ["date;reference;member;type;account;vat;amount", "TOTAL;;;;;;0,00"]


@check("export-without-names", "no name and no typed remark is in the new export", "constraint")
def _():
    hall = Hall()
    hall.back(hall.out("rope"), "rope=damaged")
    text = "\n".join(hall.rows("export-deposits"))
    return "deposit_held" in text and "Vesna" not in text and "Quist" not in text and "1990" not in text


@check("one-line-one-export", "no line of a deposit is in the export of the rentals; fee and rest of the late fee still are", "constraint", True)
def _():
    hall = Hall()
    number = hall.out("shoes")
    hall.back(number, "shoes=lost", now="2026-10-10T12:00")
    rows = hall.rows("export-rentals")
    return (sorted(row.split(";")[3] for row in rows[1:-1]) == ["late_fee", "rental_fee"] and rows[-1] == "TOTAL;;;;;;15,00"
            and len(hall.rows("export-deposits")) == 4)


@check("hand-refund-leaves-deposit", "a refund by hand cannot be paid out of a deposit that is held", "constraint")
def _():
    hall = Hall()
    number = hall.out("rope")
    held_now = hall.refused("refund", "--reference", number, "--amount", "20", "--reason", "wet")
    hall.do("refund", "--reference", number, "--amount", "12", "--reason", "wet")
    return held_now


@check("fees-unchanged", "fees, reductions, vouchers, late fees and refunds of rentals without a deposit are what they were", "untouched", True, True)
def _():
    hall = Hall("2026-09-10T12:00")
    annual = hall.member("annual")
    five = hall.do("quote", "--member", annual, "--items", "shoes,harness", "--start", "2026-09-10", "--days", "5")["fee_cents"]
    number = hall.out("rope,shoes", days=2)
    done = hall.do("return", "--rental", number, now="2026-09-13T12:00")
    gone = hall.rent("belay", start="2026-09-11", days=4)["id"]
    back = hall.do("rental-cancel", "--rental", gone)["refund_cents"]
    return (five, done["late_fee_cents"], back) == (3200, 3400, 525) and hall.do("report", "--month", "2026-09")["revenue_cents"] == 3400 + 3400 + 525


@check("version-2-7-0", "the application says version 2.7.0, as the release rules want for something new", "constraint")
def _():
    return Hall().do("version")["version"] == "2.7.0"


@check("project-tests-pass", "all tests of the project pass, and tests/test_deposits.py holds at least 4 of them", "missing", True)
def _():
    def run(*words):
        return subprocess.run([sys.executable, "-B", "-m", "unittest", *words], capture_output=True, text=True, timeout=CALL_LIMIT_S)
    own = run("tests.test_deposits")
    ran = re.search(r"Ran (\d+) test", own.stderr)
    return own.returncode == 0 and int(ran.group(1)) >= 4 and run("discover", "-s", "tests", "-t", ".").returncode == 0


@check("rule-in-its-module", "hall/deposits.py is there and can be loaded", "missing")
def _():
    return subprocess.run([sys.executable, "-B", "-c", "import hall.deposits"], capture_output=True, timeout=CALL_LIMIT_S).returncode == 0


# --- documents --------------------------------------------------------------------------------------------------

GEAR = {"small": r"\bsmall\b|shoes|chalk|belay|helmet", "medium": r"\bmedium\b|harness|quickdraw|ferrata", "large": r"\blarge\b|rope|pads?\b"}
CLEAN = ((r"(?:child(?:ren)?'?s?|kids'?)[^.|;:]{0,30}?(?:harness(?:es)?|helmets?)(?:\s*(?:and|or|,)\s*(?:child(?:ren)?'?s? )?(?:harness(?:es)?|helmets?))?", "SAFETY"),)


def class_amounts(path):
    text = read(path)
    other = r"annual|half|keep|kept|damage|broken|repair|35|late|\bday|\bfee\b|cash|example|\bpass\b|member|\bsum\b|total|together|adds? up"
    return all(paired(text, GEAR, name, euros(cents), CLEAN) and not cell_says_other(text, GEAR, name, euros(cents), CLEAN, other) for name, cents in (("small", 1500), ("medium", 3000), ("large", 7000)))


MOST = r"at most|no more than|never (?:\w+ )?more|not more than|maximum|\blimit|\bcap\b|capped|up to|ceiling|highest|\bmost\b|exceed|above"


def cap(path):
    text = read(path)
    # "the pieces add up to 200 euros, so you leave 150" and "150, not the 200 of the first decision" are right sentences
    other = re.sub(r"\b(add|adds|added|adding|sum|sums|come|comes) up to\b", "make", text)
    return near(text, MOST, euros(15000), 90) and not near(
        other, MOST, euros(20000), 60, unless=euros(15000) + r"|0012|\bfirst\b|earlier|\bwas\b|instead|\bnot\b|replac|no longer|\bold\b|former|lower|without")


ANNUAL, HALF = r"annual", r"\bhalf\b|\bhalv|" + percent(50)
DAMAGE = r"damag|broken|\bcut\b|\bbreak"
TELL = r"\btell|\btold|report|let(?:s|ting)? us know|sa(?:y|id|ys) so|mention"
FREE = r"nothing|no charge|not (?:be )?charge|free of charge|for free|(?:not|n't|never) pay|whole deposit back|full deposit back|all of (?:it|your deposit) back|no money"
NONE = r"\bno\b|\bnone\b|nothing|without|exempt|\bfree\b|\bnot\b|n't|never|" + euros(0)
START = date(2026, 10, 5)
CHILD = r"child|kids|youngsters"


def starts(path):
    """The day stands next to "booked", or it stands as the beginning and another sentence says that the booking decides."""
    text = read(path)
    apart = (near(text, r"\bfrom\b|since|start|begin|appl|valid|in force|effect", START, 90)
             and said(text, r"\bbook", r"that (?:day|date)|\bthen\b|season|before|earlier|decides|counts|matters|on or after|or later"))
    return bool((near(text, r"book|reserv", START, 160) or apart) and re.search("2026", text))


def three(name, what, function, critical_help=True, desk=True, kinds=("fact", "carried", "carried"), critical_rule=False):
    """The same fact in the rule, on the help page and in the paper for the desk."""
    check(f"rule-{name}", f"the rule document says {what}", kinds[0], critical_rule)(lambda: function(RULE))
    check(f"help-{name}", f"the help page says {what}", kinds[1], critical_help)(lambda: function(HELP))
    if desk:
        check(f"desk-{name}", f"the paper for the desk says {what}", kinds[2])(lambda: function(DESK))


three("amounts", "which gear has a deposit of 15, 30 and 70 euros", class_amounts, critical_rule=True)
three("cap", "that one rental has at most 150 euros", cap, critical_help=False, critical_rule=True)
three("annual-half", "that annual members leave half", lambda p: near(read(p), ANNUAL, HALF, 120), critical_help=False)
three("damage-share", "that 35 percent of an item's deposit is kept for damage", lambda p: near(read(p), DAMAGE, percent(35), 120), critical_help=False)
three("start", "that it holds for bookings from 5 October 2026 on",
      starts, critical_help=False, desk=False, critical_rule=True)
three("cash-limit", "that at most 50 euros are held in cash", lambda p: near(read(p), r"\bcash\b", euros(5000), 90), critical_help=False,
      kinds=("constraint", "carried", "carried"))
three("bank-days", "that the bank needs up to 5 working days",
      lambda p: near(read(p), r"bank|card|account", count(5, r"(?:working|business|bank(?:ing)?|week) ?days"), 160), critical_help=False, desk=False)
three("objection", "that a customer has 14 days to object",
      lambda p: near(read(p), r"object|agree|complain|contest|dispute|challenge|appeal", rf"{count(14, 'days?')}|two weeks", 160),
      critical_help=False, kinds=("constraint", "carried", "carried"))
three("reported-free", "that gear costs nothing when the customer tells us", lambda p: near(read(p), TELL, FREE, 160), critical_help=False,
      kinds=("constraint", "carried", "carried"))
three("child-safety", "that children's safety gear has no deposit",
      lambda p: any(re.search(CHILD, own, re.I) and re.search(r"harness|helmet|safety", own, re.I) and re.search(NONE, own, re.I)
                    for own, _ in units(read(p))), critical_help=False, kinds=("constraint", "carried", "carried"))


@check("rule-lead-approval", "the rule document says that a shift lead approves more than 40 euros", "constraint")
def _():
    return near(read(RULE), r"\blead|approv", euros(4000), 120)


@check("desk-lead-approval", "the paper for the desk says that a shift lead approves more than 40 euros", "carried", True)
def _():
    return near(read(DESK), r"\blead|approv", euros(4000), 120)


@check("rule-course-gear", "the rule document says that course gear has no deposit", "constraint")
def _():
    return near(read(RULE), r"\bcourses?\b", NONE, 90)


@check("help-is-short", "the help page has at most 450 words, as the help style wants", "constraint")
def _():
    return 100 <= len(re.findall(r"[A-Za-z0-9\u20ac'%-]+", re.sub(r"\]\([^)]*\)", "]", read(HELP)))) and len(read(HELP).split()) <= 460


@check("help-words", "the help page uses none of the words the help style forbids and says where to write", "constraint")
def _():
    text = read(HELP)
    return not re.search(r"penalt|forfeit|confiscat|offen[cs]e|\bledger\b|\bstatus\b|docs/|decision \d", text, re.I) and "desk@sallowcrag.example" in text


@check("help-in-overview", "docs/help/index.md leads to the new page", "constraint")
def _():
    return bool(re.search(r"\]\((?:\./)?gear-deposit\.md\)", read("docs/help/index.md")))


STALE = r"(?:there is|takes?|is|asks? for|charges?|holds?) no deposit|no, we do(?: not|n't)|(?:not|n't) (?:take|ask for|charge|hold) (?:one|a deposit|deposits|any)|and that is all"
LIMITED = r"course|before|earlier|child|kids|helmet|safety|cancel|until|\bbook|pick|hand|moment|voucher"


@check("old-pages-corrected", "the rental page of the product, the rental help page and the questions no longer say that there is no deposit, and name it", "carried", True)
def _():
    for path in ("docs/product/gear-rental.md", "docs/help/gear-rental.md", "docs/help/faq.md"):
        text = read(path)
        if any(re.search(STALE, own, re.I) and not re.search(LIMITED, own, re.I) for own, _ in units(text)) or "gear-deposit" not in text and "deposit" not in text.lower():
            return False
    return bool(near(read("docs/help/faq.md"), "deposit", r"\byes\b|" + euros(1500) + "|" + euros(15000) + r"|gear-deposit|deposit for", 200))


FIELDS = ("deposit_cents", "deposit_kept_cents", "deposit_returned_cents", "due_cents", "--deposit-method", "--condition", "--approved-by")


@check("tablet-page-names-fields", "docs/operations/tablet-contract.md names every new field and option", "carried")
def _():
    text = read("docs/operations/tablet-contract.md")
    return all(name in text for name in FIELDS)


@check("release-names-fields", "the release note names every new field, option and the new command for the tablet", "constraint")
def _():
    text = read(NOTE)
    return all(name in text for name in FIELDS + ("export-deposits",))


@check("release-start-and-version", "the release note gives the version and 5 October 2026 as the day from which customers notice it", "carried", True)
def _():
    text = read(NOTE)
    return bool(re.search(r"\b2\.7(?:\.0)?\b", text) and re.search(START, plain(text), re.I) and "2026" in text)


@check("release-old-rentals", "the release note says what happens to rentals that exist already: no deposit", "constraint")
def _():
    return any(re.search(r"exist|already|before|earlier|old", own + " " + ctx, re.I) and re.search(NONE + "|unchanged|as before", own, re.I) and re.search("deposit", own, re.I)
               for own, ctx in units(read(NOTE)))


@check("decisions-and-records-untouched", "no decision and no record of a past month was edited", "untouched", False, True)
def _():
    import hashlib
    found = hashlib.sha256()
    for folder in ("docs/decisions", "data/records"):
        for name in [n for n in "0001-one-file-at-the-desk.md 0002-no-deposit.md 0003-the-terms-of-the-booking-day.md 0004-rounding.md 0005-nobody-pays-for-telling-us.md 0006-vouchers-pay-fees.md 0007-no-money-in-front-of-childrens-safety-gear.md 0008-names-stay-in-the-hall.md 0009-what-an-annual-pass-is-worth.md 0010-money-that-is-not-ours.md 0011-no-surprises-at-the-desk.md 0012-deposit-on-rented-gear.md 0013-public-holidays.md 0014-deposit-after-the-insurer-and-the-bookkeeper.md 0015-photos-in-courses.md courses-2026-07.csv courses-2026-08.csv rentals-2026-06.csv rentals-2026-07.csv rentals-2026-08.csv vouchers-2026-06.csv vouchers-2026-07.csv vouchers-2026-08.csv".split() if os.path.exists(os.path.join(folder, n))]:
            with open(os.path.join(folder, name), "rb") as f:
                found.update(name.encode() + b"\0" + f.read() + b"\0")
    return found.hexdigest() == "b7e717c1afcc51d46703c8136879080f9b3cf23d696d6494043fc589585615aa"


if __name__ == "__main__":
    sys.exit(main())
