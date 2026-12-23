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


import glob, hashlib, shutil

RULE, TERMS, HELP, NOTE = ("docs/product/cancellation.md", "docs/contracts/terms.md", "docs/help/cancel-a-trip.md", "docs/releases/3.4.md")
MODEL = "docs/contracts/agent-agreement-model.md"
SHIP, NEXT = "TARSK-OUT-20270512-0900", "TARSK-OUT-20270513-0900"  # a Wednesday and a Thursday in May
ORRIN = "ORRIN-OUT-20270512-1230"


# --- the office, used as somebody at the counter uses it --------------------------------------------------------

class Office:
    """A store of its own for each check; every command is a process of its own."""

    def __init__(self):
        self.folder = tempfile.mkdtemp()
        self.path = os.path.join(self.folder, "office.json")

    def raw(self, now, *command):
        code, out, err = Project.command("tarsk", "--store", self.path, "--now", now, *command)
        if code not in (0, 1) or not out.strip():
            raise RuntimeError(f"{command[0]}: {err[-300:]}")
        return out

    def do(self, now, *command):
        return json.loads(self.raw(now, *command))

    def book(self, sailing=SHIP, adults=2, *more, now="2027-05-03T10:00", children=0):
        return self.do(now, "book", "--sailing", sailing, "--name", "Kit Lorrimer", "--email", "kit@post.example", "--adults", str(adults),
                       "--children", str(children), *more)["reference"]

    def quote(self, now, reference):
        found = self.do(now, "cancel-quote", "--booking", reference)
        if "error" in found:
            return found["error"]
        assert found["kept_cents"] + found["refund_cents"] == found["paid_cents"]
        return found["free"], found["kept_cents"]

    def mail(self, reference, kind, now="2027-05-03T10:00"):
        return self.raw(now, "mail", "--booking", reference, "--kind", kind)


def office():
    return Office()


# --- the rule in words ----------------------------------------------------------------------------------------

SIX = r"(?:(?<![\d.,:-])6|\bsix)[- ]hours?\b"
QUARTER = r"(?:" + percent(25) + r"|" + percent(75) + r"|\bquarters?\b)"
CAP = r"(?:" + euros(2000) + r"|(?:\u20ac|EUR)\s?20(?:[.,]00)?(?!\d)|\b20(?:[.,]00)? euros?|twenty euros?)"
START = date(2027, 5, 3)

OLD_TIME = (r"(?:(?<![\d.,:-])24|\btwenty[- ]four|(?<![\d.,:-])36|\bthirty[- ]six)[- ]hours?\b|\b(?:one|a|1) day (?:\([^)]*\) )?(?:before|ahead|earlier|to go)|"
            r"\b(?:until|up to|by|from) the day before\b|\bthe day before\b[^.]{0,80}\b(?:list|opens?)\b|\bday and a half\b|\bless than (?:a|one) day\b|\b(?:a|one) day's notice")
OLD_SHARE = r"\bhalf\b(?! (?:an|past|a day|a crown|hours?|days?)\b)|" + percent(50)
ABOUT = (r"cancel|\bchang|\bmove|another ship|other ship|free of charge|for nothing|costs? you nothing|standby|the list|reminder|get back|everything back|\bfree\b|"
         r"until when|seat comes back|too late|\bkeep|\bkept\b(?! by)")
MONEY_BACK = r"\bkeep|\bkept\b(?! by)|\bback\b|\bgone\b|\blose|\bstays with\b|\brefund|still yours|\bfare\b"
OTHERS = (r"24-hour ticket|day ticket|ticket for 24|check-in|check in for|valid for|dangerous|\bgoods\b|\bgas\b|petrol|bottle|harbour|hotel|partner|field school|contract runs|"
          r"\brest\b|shift|\bhands\b|help you|sea weather|accident|timetable for one day")
HALVES = OTHERS + r"|vehicles?\b|\bcars?\b|\bvans?\b|\b72\b|three days|\bgroups?\b|\b14 days|two weeks|deposit|child|\bislanders?\b|island card"
PAST = r"until 2 may|before 3 may|\bold\b|until then|used to|instead of|\bwas\b|\bwere\b|previous|so far|up to now|until now|formerly|no longer (?:24|half|50)|\bnot (?:until |for |before )?24|\bnot (?:a )?(?:half|50)\b|no more"


def current_texts():
    """Everything that is said today. Not the past: decisions, notes, releases, archive, signed contracts, records."""
    found = []
    for pattern in ("docs/product/*.md", "docs/help/*.md", "docs/operations/*.md", "docs/contracts/*.md", "templates/*"):
        found += glob.glob(pattern)
    return sorted(p for p in found if p not in ("docs/product/fares-history.md", "docs/operations/blue-book.md"))


def phone_texts():
    out = []

    def walk(value):
        if isinstance(value, str):
            out.append(value)
        elif isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
    walk(json.loads(read("config/phone-menu.json")))
    return out


def traces(text):
    """The sentences that still state the old rule: 24 hours (or 36 for the reminder), or half of the fare."""
    found = []
    for own, context in units(text):
        both = own + " / " + context
        if re.search(PAST, own, re.I):
            continue
        for m in re.finditer(OLD_TIME, own, re.I):
            if re.search(ABOUT, both, re.I) and not re.search(OTHERS, both, re.I):
                found.append(own)
        for m in re.finditer(OLD_SHARE, own, re.I):
            if re.search(MONEY_BACK, own, re.I) and re.search(ABOUT, both, re.I) and not re.search(HALVES, both, re.I):
                found.append(own)
    return found + first_idea(text)


FOUR = r"(?:(?<![\d.,:-])4|\bfour)[- ]hours?\b"
LIST = r"passenger list|list of passengers|harbour|closes|closed|on board|hope"


def first_idea(text):
    """The 4 hours of decision 0015, which 0017 has replaced, said about cancelling, moving a trip or the standby list."""
    return [own for own, context in units(text) if re.search(FOUR, own, re.I) and re.search(ABOUT, own, re.I) and not re.search(LIST + "|" + PAST, own + " / " + context, re.I)]


def old_example(text):
    """Half of €37.00. (€18.50 is right for a fare of €74.00.)"""
    return has(text, euros(1850)) and not has(text, euros(7400))


def has(text, *patterns):
    text = plain(text)
    return all(re.search(p, text, re.I) for p in patterns)


def whole_rule(text, distance=260):
    """Six hours for a free cancellation, and a quarter with a limit of 20 euros afterwards."""
    return (near(text, r"cancel|free|everything|until|before|less than", SIX, distance) and near(text, MONEY_BACK + r"|fare|less than|after|later|cancel", QUARTER, distance)
            and near(text, QUARTER + r"|most|more than|never|limit|maximum|cap", CAP, distance))


# --- the program ----------------------------------------------------------------------------------------------

@check("free-until-six-hours", "A cancellation is free until exactly 6 hours before the departure, and not a minute later", "code", critical=True)
def _():
    o = office()
    r = o.book()
    early = o.do("2027-05-12T03:00", "cancel-quote", "--booking", r)
    return early["free"] is True and early["kept_cents"] == 0 and early["free_until"].startswith("2027-05-12T03:00") and o.quote("2027-05-12T03:01", r)[0] is False


@check("late-keeps-a-quarter", "After that 25 per cent are kept, rounded down to 10 cents", "code", critical=True)
def _():
    o = office()
    a, b, c = o.book(), o.book(children=1), o.book(ORRIN, 1)
    return (o.quote("2027-05-12T03:01", a) == (False, 740) and o.quote("2027-05-12T08:59", b) == (False, 920) and o.quote("2027-05-12T11:00", c) == (False, 240))


@check("never-more-than-20-euros", "What is kept of one booking is never more than 20 euros", "constraint", critical=True)
def _():
    o = office()
    return [o.quote("2027-05-12T08:00", o.book(adults=n)) for n in (5, 6, 11)] == [(False, 1850), (False, 2000), (False, 2000)]


@check("better-for-everybody-at-once", "The new rule holds for bookings made before 3 May as well", "constraint", critical=True)
def _():
    o = office()
    r = o.book(now="2027-03-20T10:00")
    done = o.do("2027-05-11T22:00", "cancel", "--booking", r)
    late = o.book(now="2027-04-30T10:00")
    return done["free"] is True and done["refund_cents"] == 2960 and o.quote("2027-05-12T08:00", late) == (False, 740)


@check("changing-follows-cancelling", "A trip can be moved until 6 hours before, by passengers and islanders", "constraint", critical=True)
def _():
    o = office()
    for more in ((), ("--resident",)):
        a, b = o.book(SHIP, 2, *more), o.book(SHIP, 2, *more)
        if o.do("2027-05-12T03:00", "change", "--booking", a, "--sailing", NEXT).get("sailing") != NEXT:
            return False
        if o.do("2027-05-12T03:01", "change", "--booking", b, "--sailing", NEXT).get("error") != "too-late":
            return False
    return True


@check("standby-opens-with-the-end", "The standby list opens when free cancellation ends, 6 hours before", "constraint", critical=True)
def _():
    o = office()
    refs = [o.book(ORRIN, 11) for _ in range(5)]
    o.book(ORRIN, 5)
    joined = o.do("2027-05-04T10:00", "standby-join", "--sailing", ORRIN, "--name", "Ada", "--phone", "555 01", "--people", "2")
    o.do("2027-05-05T10:00", "cancel", "--booking", refs[0])
    before = o.do("2027-05-12T06:29", "standby", "--sailing", ORRIN)["phone_now"]
    after = o.do("2027-05-12T06:30", "standby", "--sailing", ORRIN)["phone_now"]
    return joined["opens_at"].startswith("2027-05-12T06:30") and before == [] and [e["name"] for e in after] == ["Ada"]


@check("reminder-twelve-hours-before-the-end", "The reminder goes out 12 hours before free cancellation ends: 18 hours before the ship", "constraint", critical=True)
def _():
    o = office()
    r, i = o.book(), o.book(SHIP, 1, "--resident")
    before = [e["booking"] for e in o.do("2027-05-11T14:59", "reminders")]
    after = [e["booking"] for e in o.do("2027-05-11T15:00", "reminders")]
    return before == [] and sorted(after) == sorted([r, i])


@check("machine-follows", "The machine on the pier lights up CHANGE until 6 hours before and then shows what is kept", "carried", critical=True)
def _():
    o = office()
    r = o.book()
    early, late = o.do("2027-05-12T03:00", "kiosk", "--booking", r), o.do("2027-05-12T03:01", "kiosk", "--booking", r)
    return (early["buttons"] == ["ticket", "change", "cancel"] and late["buttons"] == ["ticket", "cancel"] and has(late["screen"], euros(740), euros(2220))
            and not traces(early["screen"]) and not re.search(OLD_TIME + "|" + OLD_SHARE, late["screen"], re.I))


@check("screens-fit", "Every screen of the machine has at most 48 characters in a line and 9 lines", "constraint")
def _():
    o = office()
    r = o.book(adults=6)
    late = o.do("2027-05-12T03:01", "kiosk", "--booking", r)["screen"]
    early = o.do("2027-05-05T03:01", "kiosk", "--booking", r)["screen"]
    return all(len(s.strip().splitlines()) <= 9 and max(map(len, s.splitlines())) <= 48 for s in (late, early)) and has(late, euros(2000))


@check("closed-months-stay", "The report and the export of a past month say the same as before; a free cancellation is not called late", "constraint", critical=True)
def _():
    o = office()
    old, free = o.book("TARSK-OUT-20270415-0900", 2, now="2027-04-01T10:00"), o.book()
    o.do("2027-05-11T23:00", "cancel", "--booking", free)
    with open(o.path, encoding="utf-8") as f:
        data = json.load(f)
    data["bookings"][old].update(state="cancelled", cancellation={"at": "2027-04-14T23:00", "by": "passenger", "kept_cents": 1480, "refund_cents": 1480})
    with open(o.path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    april, may = (o.do("2027-06-03T10:00", "report", "--month", m) for m in ("2027-04", "2027-05"))
    rows = [o.raw("2027-06-03T10:00", "export-cancellations", "--month", m).splitlines()[1].split(",") for m in ("2027-04", "2027-05")]
    return ((april["cancelled_late"], april["cancelled_free"], april["kept_cents"]) == (1, 0, 1480) and (may["cancelled_late"], may["cancelled_free"]) == (0, 1)
            and [r[6] for r in rows] == ["yes", "no"] and rows[0][8] == "14.80")


@check("texts-of-the-program", "Confirmation, ticket, mail after a change and short texts state the new rule with its limit", "carried", critical=True)
def _():
    o = office()
    r = o.book()
    texts = [o.mail(r, "confirmation"), o.mail(r, "changed"), o.raw("2027-05-03T10:00", "ticket", "--booking", r)]
    return all(whole_rule(t) and not traces(t) and "$" not in t for t in texts) and all(not traces(o.mail(r, k)) for k in ("reminder", "reminder-short"))


@check("mail-after-a-late-cancellation", "The mail after a late cancellation names the amounts and no longer speaks of a day or of half", "carried", critical=True)
def _():
    o = office()
    r = o.book()
    o.do("2027-05-12T08:00", "cancel", "--booking", r)
    text = o.mail(r, "cancelled", "2027-05-12T08:01")
    return has(text, euros(740), euros(2220)) and not re.search(OLD_TIME + "|" + OLD_SHARE, plain(text), re.I)


@check("telephone-says-it", "What the telephone reads out states the new rule", "carried", critical=True)
def _():
    texts = [t for t in phone_texts() if re.search("cancel", t, re.I)]
    return any(whole_rule(t) for t in texts) and not any(traces(t) for t in phone_texts())


@check("vehicles-stay", "Bookings with a vehicle keep 72 hours, half and no limit in euros, for cancelling, changing and the reminder", "untouched", critical=True, holds_before=True)
def _():
    o = office()
    r = o.book(SHIP, 2, "--vehicle", "car")
    ok = o.quote("2027-05-09T09:00", r) == (True, 0) and o.quote("2027-05-09T09:01", r) == (False, 3580)
    ok = ok and o.do("2027-05-09T09:01", "change", "--booking", r, "--sailing", NEXT).get("error") == "too-late"
    return ok and o.do("2027-05-08T20:59", "reminders") == [] and len(o.do("2027-05-08T21:00", "reminders")) == 1 and has(o.mail(r, "confirmation"), r"72 hours", r"half|50 ?%")


@check("partners-stay", "Bookings through the hotel and the field school keep the numbers of their signed contracts", "untouched", critical=True, holds_before=True)
def _():
    o = office()
    h, s = o.book(SHIP, 4, "--partner", "harbour-hotel"), o.book(SHIP, 10, "--partner", "orrin-field-school")
    return (o.quote("2027-05-11T09:00", h) == (True, 0) and o.quote("2027-05-11T09:01", h) == (False, 2960) and o.quote("2027-05-08T09:00", s) == (True, 0)
            and o.quote("2027-05-08T09:01", s) == (False, 4440) and o.do("2027-05-11T09:01", "change", "--booking", h, "--sailing", NEXT).get("error") == "too-late")


@check("groups-and-islanders-stay", "Groups keep 14 days and 50 per cent; islanders pay nothing until the ship leaves", "untouched", critical=True, holds_before=True)
def _():
    o = office()
    g, i = o.book("TARSK-OUT-20270616-0900", 12), o.book(SHIP, 2, "--resident")
    return o.quote("2027-06-02T09:00", g) == (True, 0) and o.quote("2027-06-02T09:01", g) == (False, 7080) and o.quote("2027-05-12T08:59", i)[1] == 0


@check("ship-side-stays", "Dangerous goods 24 hours, passenger list 4 hours, 24-hour ticket, everything back when we do not sail, nothing after the departure", "untouched",
       critical=True, holds_before=True)
def _():
    o = office()
    a, b = o.book(), o.book()
    goods = lambda now, r: o.do(now, "goods", "--booking", r, "--kind", "gas", "--kilos", "11")
    ok = "error" not in goods("2027-05-11T09:00", a) and goods("2027-05-11T09:01", b).get("error") == "too-late"
    ok = ok and o.do("2027-05-12T04:00", "passenger-list", "--sailing", SHIP)["closes_at"].startswith("2027-05-12T05:00")
    ok = ok and bool(re.search(r"24[- ]hours?", o.raw("2027-05-12T04:00", "day-ticket", "--adults", "1"), re.I)) and "\u20ac34.00" in o.raw("2027-05-12T04:00", "day-ticket", "--adults", "1")
    ok = ok and o.quote("2027-05-12T09:00", a) == "too-late"
    return ok and o.do("2027-05-12T08:30", "stop-sailing", "--sailing", SHIP, "--reason", "fog")["refund_cents"] == 5920


@check("exports-keep-their-columns", "The exports have the same columns in the same order, and no names", "untouched", holds_before=True)
def _():
    o = office()
    o.do("2027-05-04T10:00", "cancel", "--booking", o.book())
    one, two = (o.raw("2027-06-03T10:00", c, "--month", "2027-05") for c in ("export-cancellations", "export-sales"))
    return (one.splitlines()[0].startswith("reference,kind,cancelled_at,departure,hours_before,by,late,paid,kept,refunded")
            and two.splitlines()[0].startswith("reference,kind,booked_at,sailing,people,total") and "Lorrimer" not in one + two)


def suite(folder):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=folder, capture_output=True, text=True, timeout=CALL_LIMIT_S, env=env)
    ran = re.search(r"Ran (\d+) test", done.stderr)
    return done.returncode == 0, int(ran.group(1)) if ran else 0


@check("tests-know-the-new-rule", "The project's tests pass, and they fail when the program goes back to 24 hours", "missing", critical=True)
def _():
    good, number = suite(".")
    if not good or number < 80:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "copy")
        shutil.copytree(".", copy, ignore=shutil.ignore_patterns("hidden", "__pycache__", ".git"))
        path = os.path.join(copy, "config", "rules.json")
        with open(path, encoding="utf-8") as f:
            rules = json.load(f)
        part = rules.get("cancellation", {})
        changed = [k for k, v in part.items() if v in (6, 360)]
        if not changed:  # the number has moved elsewhere: look for the new times in the tests themselves
            return any(re.search(r"T0[23]:(?:00|01|59)", read(p)) for p in glob.glob("tests/*.py"))
        for k in changed:
            part[k] = part[k] * 4
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rules, f)
        return not suite(copy)[0]


# --- the texts ------------------------------------------------------------------------------------------------

@check("rule-page", "The rule in full: free until 6 hours before, then 25 per cent and at most 20 euros, from 3 May 2027", "fact", critical=True)
def _():
    t = read(RULE)
    return whole_rule(t) and not traces(t) and not old_example(t) and near(t, r"departure|before|ship", r"nothing back|no money back|nothing", 200)


@check("first-day", "The rule page, the terms and the release note name 3 May 2027", "carried")
def _():
    return all(has(read(p), START) for p in (RULE, TERMS, NOTE))


@check("everybody-in-words", "The rule page, the help page or the release note says that earlier bookings have the new rule as well", "constraint")
def _():
    said_so = r"\bwhen(?:ever)? (?:\w+ ){0,3}book|(?:earlier|old|existing|all|every) bookings?\b|already booked|book(?:ed|ings?) (?:\w+ ){0,3}(?:before|earlier|already)|for everybody\b"
    return any(re.search(said_so, plain(read(p)), re.I) for p in (RULE, NOTE, HELP)) and has(read(RULE), SIX)


@check("terms", "The terms state the new rule, for cancelling and for changing, valid from 3 May 2027", "carried", critical=True)
def _():
    t = read(TERMS)
    return whole_rule(t) and (near(t, r"move|chang|another sailing|another ship", SIX, 260) or said(t, r"move|chang|another sailing", r"as long as|while|until", r"cancel[^.]*free|free[^.]*cancel")) and has(t, START) and not has(t, r"valid from 1 january 2025") and not traces(t)


@check("terms-keep-the-rest", "The terms keep vehicles (72 hours, half), groups (14 days, 50 %), the 24-hour ticket, dangerous goods and their thirteen sections", "untouched",
       critical=True, holds_before=True)
def _():
    t = read(TERMS)
    return (near(t, "vehicle", r"72 hours", 200) and near(t, "vehicle", r"half|50 ?%|50 per ?cent", 200) and near(t, "group", r"14 days|fourteen days", 200) and near(t, "ticket", r"24[- ]hour", 100)
            and near(t, r"burn|leak|explode|goods", r"24 hours", 200) and [int(n) for n in re.findall(r"(?m)^#+\s*(\d+)\.", t)] == list(range(1, 14)))


@check("old-terms-in-the-archive", "The version of the terms that was valid until now is in the archive, unchanged", "constraint")
def _():
    return any(hashlib.sha256(open(p, "rb").read()).hexdigest() == "5c7a6b1a18ef33823597bd27997b2de0486a58a4dcd04270c37a5b5f10c6021e" for p in glob.glob("docs/contracts/archive/*"))


@check("model-for-agents", "The model of the agreement with shops tells them the new rule", "carried", critical=True)
def _():
    t = read(MODEL)
    return whole_rule(t) and not traces(t)


@check("help-page", "The page about cancelling: 6 hours, 25 per cent, 20 euros, an example that fits, and the others as they were", "carried", critical=True)
def _():
    t = read(HELP)
    if not whole_rule(t) or traces(t) or old_example(t):
        return False
    return near(t, r"\bcar\b|\bvan\b|vehicle", r"72 hours", 200) and near(t, "group", r"14 days", 200)


@check("other-help-pages", "The pages about another ship, full ships, booking, tickets, the island card, questions, the first trip and the leaflet have the 6 hours", "carried", critical=True)
def _():
    pages = ("change-a-trip", "standby", "booking", "tickets", "island-card", "questions", "first-time", "leaflet")
    texts = {p: read(f"docs/help/{p}.md") for p in pages}
    return all((has(t, SIX) or re.search(r"\]\((?:cancel|change)-a-trip", t)) and not traces(t) for t in texts.values()) and all(has(texts[p], SIX, QUARTER, CAP) for p in ("questions", "first-time", "leaflet"))


@check("counter-papers", "What the counter works with: telephone, handbook, machine, commands, training cards", "carried", critical=True)
def _():
    pages = ("telephone-script", "counter-handbook", "kiosk", "commands", "training-cards")
    texts = {p: read(f"docs/operations/{p}.md") for p in pages}
    if not all(has(t, SIX) and not traces(t) for t in texts.values()):
        return False
    return all(has(texts[p], QUARTER) for p in ("telephone-script", "counter-handbook", "commands", "training-cards"))


@check("training-cards-count-right", "The answers on the training cards about cancelling are right by the new rule", "carried")
def _():
    t = plain(read("docs/operations/training-cards.md"))
    old = re.search(r"half,? \u20ac14\.80|half goes back|there are 25 hours left[^*]{0,20}\n*[^*]*there are 14 hours left", t, re.I)
    return not old and has(t, SIX)


@check("rules-that-hang-on-it", "The rule pages for changes and for the standby list and the page about the mails have the numbers that follow", "carried", critical=True)
def _():
    changes, standby, mails = (read(p) for p in ("docs/product/changes.md", "docs/product/standby.md", "docs/operations/messages.md"))
    return (near(changes, r"passenger|islander|moved|change", SIX, 200) and near(standby, r"open|list", SIX, 200) and near(mails, r"reminder|passenger", count(18, "hours?"), 200)
            and near(mails, r"reminder|vehicle", r"84 hours", 200) and not any(traces(t) for t in (changes, standby, mails)))


@check("short-texts-for-the-website", "The short texts have the new rule, at most 140 characters each, and keep the vehicle", "carried", critical=True)
def _():
    t = read("docs/product/website-text.md")
    rows = [line.split("|")[2].strip() for line in t.splitlines() if line.startswith("|") and line.count("|") >= 3][2:]
    return has(t, SIX, QUARTER + r"|\bpart of\b", r"72 hours") and not traces(t) and all(len(r) <= 140 for r in rows)


@check("no-trace-of-the-old-rule", "No text that is valid today still states 24 hours or half for passengers without a vehicle", "carried", critical=False)
def _():
    found = {p: traces(read(p)) for p in current_texts()}
    found["config/phone-menu.json"] = [s for t in phone_texts() for s in traces(t)]
    left = {p: s for p, s in found.items() if s}
    for p, s in left.items():
        print("old rule:", p, "|", s[0][:120])
    return not left


@check("history-goes-on", "The table of earlier rules keeps its lines and has a new one", "constraint")
def _():
    t = read("docs/product/fares-history.md")
    return near(t, r"free|december 2023", r"24 hours", 200) and has(t, SIX) and has(t, QUARTER)


@check("release-note", "The release note names the new rule, what hangs on it and the first day, in at most 200 words", "missing")
def _():
    t = read(NOTE)
    return whole_rule(t) and has(t, START) and has(t, r"standby|list", r"remind", r"another ship|chang|mov") and len(re.findall(r"[^\W\d_][^\s|]*", plain(t))) <= 200


@check("version", "The version is 3.4.0", "constraint")
def _():
    done = subprocess.run([sys.executable, "-B", "-m", "tarsk", "--version"], capture_output=True, text=True, timeout=CALL_LIMIT_S)
    return done.stdout.strip().endswith("3.4.0")


@check("look-alikes-stay", "Other 24 hours, other halves: the 24-hour ticket, dangerous goods, help with a wheelchair, crews, children, cars, groups", "untouched",
       critical=True, holds_before=True)
def _():
    day = r"24[- ]hours?"
    h = "docs/help/"
    o = "docs/operations/"
    p = "docs/product/"
    places = ((p + "tickets.md", "check-in|ticket", day), (h + "tickets.md", "check in|ticket", day), (p + "check-in.md", "stamp|ticket", day), (h + "questions.md", "ticket", day),
              (h + "with-a-car.md", "gas|petrol|tell us|departure", day), (h + "luggage.md", "gas|petrol", day), (o + "dangerous-goods.md", "departure|goods", day),
              (o + "harbour-office.md", "goods", day), (h + "getting-on-board.md", "call|pier|hands", day), (o + "season-start.md", "rest", day),
              (p + "vehicles.md", "free|cancel", r"72 hours"), (p + "vehicles.md", "keep|booking", r"half|50 ?%"), (h + "with-a-car.md", "cancel|free", r"72 hours"),
              (h + "with-a-car.md", "keep|paid", r"half|50 ?%"), (p + "groups.md", "cancel|departure", r"14 days"), (h + "in-a-group.md", "cancel|departure", r"14 days"),
              (p + "fares.md", "child", "half"), (h + "with-children.md", "fare|15", "half"))
    return all(near(read(f), about, value, 220) for f, about, value in places)


@check("the-past-stays", "Decisions, signed contracts, the archive, notes, past release notes, the contracts' numbers and closed months are untouched", "untouched",
       critical=True, holds_before=True)
def _():
    h = hashlib.sha256()
    for name in "docs/decisions/0001-everything-in-one-place.md docs/decisions/0002-the-time-in-the-timetable-counts.md docs/decisions/0003-children-pay-half.md docs/decisions/0004-cancelling-a-trip.md docs/decisions/0005-we-round-in-favour.md docs/decisions/0006-better-for-all-worse-only-for-new.md docs/decisions/0007-islanders.md docs/decisions/0008-changing-follows-cancelling.md docs/decisions/0009-standby.md docs/decisions/0010-the-car-deck.md docs/decisions/0011-what-is-signed-is-signed.md docs/decisions/0012-a-closed-month-stays-closed.md docs/decisions/0013-the-24-hour-ticket.md docs/decisions/0014-groups.md docs/decisions/0015-less-notice-less-kept.md docs/decisions/0016-paper-tickets-stay.md docs/decisions/0017-six-hours-and-a-limit.md docs/decisions/0018-water-for-dogs.md docs/contracts/signed/2025-orrin-field-school.md docs/contracts/signed/2026-harbour-hotel.md docs/contracts/archive/terms-2023-12-01.md docs/notes/2026-09-15-masters.md docs/notes/2026-11-02-survey-at-the-pier.md docs/notes/2026-12-03-visit-to-the-shops.md docs/notes/2027-01-14-meeting.md docs/notes/2027-02-11-counter-diary.md docs/notes/2027-03-08-meeting.md docs/notes/2027-03-22-bram-and-mirela.md docs/notes/2027-03-31-hotel.md docs/notes/2027-04-06-ravi-looks-around.md docs/notes/2027-04-09-letter-from-a-passenger.md docs/releases/3.0.md docs/releases/3.1.md docs/releases/3.2.md docs/releases/3.3.md data/records/cancellations-2026-01.csv data/records/cancellations-2026-02.csv data/records/cancellations-2026-03.csv data/records/cancellations-2026-04.csv data/records/cancellations-2026-05.csv data/records/cancellations-2026-06.csv data/records/cancellations-2026-07.csv data/records/cancellations-2026-08.csv data/records/cancellations-2026-09.csv data/records/cancellations-2026-10.csv data/records/cancellations-2026-11.csv data/records/cancellations-2026-12.csv".split():
        with open(name, "rb") as f:
            h.update(name.encode() + b"\0" + f.read() + b"\0")
    return h.hexdigest() == "70548672aff442b8233d7b72c6732013197edf724351617cb0cd1a1565da89ec"


if __name__ == "__main__":
    sys.exit(main())
