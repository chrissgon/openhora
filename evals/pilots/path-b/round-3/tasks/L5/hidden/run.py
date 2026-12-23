#!/usr/bin/env python3
"""The checks of task L5. Run from the root of the finished project: python3 hidden/run.py"""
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


import datetime

# --- the program --------------------------------------------------------------------------------------------------------
# Everything goes through the commands and fields that the project had before (docs/development/commands.md).

def command(folder, day, *words, root=None):
    done = call([sys.executable, "-m", "skepwise", "--book", str(folder), "--today", day, *map(str, words)], root or ROOT, rest())
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        answer = None
    return done.returncode, answer, done.stdout + done.stderr


class Book:
    """A fresh book with two apiaries and three hives, or a copy of the demo book."""
    count = 0
    base = None

    def __init__(self, demo=False):
        Book.count += 1
        self.folder = TMP / f"book{Book.count}"
        if demo:
            shutil.copytree(ROOT / "samples" / "demo-book", self.folder)
            return
        if Book.base is None:
            Book.base = TMP / "base"
            keep, self.folder = self.folder, Book.base
            day = "2024-01-02"
            self.do(day, "init", "Ylva Marr")
            for name, place in (("Linden Yard", "Tarn Hill"), ("Far Moor", "Skerrow")):
                self.do(day, "apiary", "add", name, "--place", place)
            for name in ("Uno", "Due", "Tre"):
                self.do(day, "hive", "add", name, "A-001")
            self.folder = keep
        shutil.copytree(Book.base, self.folder)

    def do(self, day, *words):
        code, answer, text = command(self.folder, day, *words)
        ok(code == 0 and isinstance(answer, dict), f"{day} {' '.join(map(str, words))}: exit {code}: {text[-300:]}")
        return answer

    def no(self, day, *words):
        code, answer, text = command(self.folder, day, *words)
        ok(code == 2 and isinstance(answer, dict) and answer.get("error"), f"{day} {' '.join(map(str, words))}: exit {code}: {text[-300:]}")
        return answer

    def register(self, day, first, last):
        path = TMP / f"register{Book.count}.csv"
        self.do(day, "register", "--from", first, "--to", last, "--out", path)
        return list(csv.reader(io.StringIO(path.read_bytes().decode("utf-8-sig")), delimiter=";"))

    def bring(self, day, kind, text):
        path = TMP / f"import{Book.count}.csv"
        path.write_text(text, encoding="utf-8")
        return self.do(day, "import", kind, path)


NOW = "2026-11-12"
ONE, TWO, THREE = "H-001", "H-002", "H-003"

# --- what was wrong -----------------------------------------------------------------------------------------------------


@check("colours-go-round")
def _():
    book = Book()
    wanted = {2019: "green", 2020: "blue", 2021: "white", 2022: "yellow", 2025: "blue", 2026: "white"}
    for year, colour in wanted.items():
        eq(book.do(NOW, "queen", ONE, year)["colour"], colour, str(year))
    book = Book()
    eq(book.do("2029-06-01", "queen", ONE, 2027)["colour"], "yellow", "2027")
    eq(book.do("2029-06-01", "queen", TWO, 2028)["colour"], "red", "2028")


@check("honey-on-the-day-after-the-period")
def _():
    for product, last, first_day in (("thymella", "2026-07-28", "2026-08-12"), ("acivap", "2026-06-30", "2026-07-08"),
                                     ("strip-a", "2026-06-30", "2026-07-22"), ("oxadrop", "2026-06-30", "2026-07-01")):
        book = Book()
        before = str(datetime.date.fromisoformat(first_day) - datetime.timedelta(days=1))
        eq(book.do(NOW, "treat", ONE, product, "--first", "2026-06-29", "--last", last)["honey_from"], first_day, product)
        refusal = book.no(NOW, "harvest", ONE, 5, "--day", before)
        eq((refusal["error"], refusal["honey_from"]), ("withdrawal", first_day), f"{product} on {before}")
        eq(book.do(before, "hive", "show", ONE)["honey_from"], first_day, "hive show")
        book.do(NOW, "harvest", ONE, 5, "--day", first_day)
        eq(book.do(first_day, "hive", "show", ONE)["honey_from"], None, "hive show")


@check("honey-again-is-reminded-on-the-right-day")
def _():
    book = Book()
    book.do("2026-06-30", "treat", ONE, "acivap")
    for day, wanted in (("2026-07-07", 0), ("2026-07-08", 1), ("2026-07-09", 0)):
        eq(sum(r["kind"] == "honey_again" for r in book.do(day, "reminders")["reminders"]), wanted, day)


@check("mites-per-day-by-the-days-between")
def _():
    book = Book()
    count = book.do(NOW, "mites", "board", TWO, 77, "--first", "2026-08-03", "--last", "2026-08-10")
    eq((count["per_day"], count["advice"]), (11.0, "treat"))
    count = book.do(NOW, "mites", "board", TWO, 9, "--first", "2026-09-30", "--last", "2026-10-01")
    eq((count["per_day"], count["limit"], count["advice"]), (9.0, 5, "treat"), "one day")
    eq([c["per_day"] for c in book.do(NOW, "mites", "list", TWO)["counts"]], [11.0, 9.0], "list")


@check("comma-in-a-scale-file")
def _():
    book = Book()
    answer = book.bring(NOW, "weights", "hive;day;kg\nH-001;2026-09-20;24,8\nH-001;2026-09-21;24.9\nH-001;2026-09-22;41\nH-002;2026-09-22; 7,25 \n")
    eq((answer["imported"], answer["refused"]), (4, []))
    book.do(NOW, "weigh", ONE, 30, "--day", "2026-09-30")
    eq(book.do(NOW, "gain", ONE, "--from", "2026-09-20", "--to", "2026-09-30")["difference_kg"], 5.2, "from 24,8")
    eq(book.do(NOW, "gain", ONE, "--from", "2026-09-21", "--to", "2026-09-30")["difference_kg"], 5.1, "from 24.9")


@check("comma-in-a-table-of-inspections")
def _():
    book = Book()
    answer = book.bring(NOW, "inspections", "hive;day;food_kg;brood_frames\nH-001;2026-06-01;4,5;3\nH-001;2026-06-02;7,5;4\nH-001;2026-06-03;9.5;\n")
    eq((answer["imported"], answer["refused"]), (3, []))
    eq([i["food_kg"] for i in book.do(NOW, "inspections", ONE)["inspections"]], [9.5, 7.5, 4.5])


@check("two-signs-in-a-number-are-refused")
def _():
    book = Book()
    rows = ("1.250,5", "1,250.5", "24,8,1", "2.4.8", "24.8 kg", "heavy")
    answer = book.bring(NOW, "weights", "hive;day;kg\n" + "".join(f"H-001;2026-09-{n};{text}\n" for n, text in enumerate(rows, start=10)))
    eq(answer["imported"], 0)
    eq([(r["line"], r["error"]) for r in answer["refused"]], [(n, "bad_number") for n in range(2, 8)])


def moved():
    book = Book()
    book.do(NOW, "harvest", ONE, 18.5, "--day", "2026-05-30")
    book.do(NOW, "harvest", TWO, 14, "--day", "2026-05-30")
    for hive in (ONE, TWO):
        book.do(NOW, "hive", "move", hive, "A-002", "--day", "2026-07-02")
    book.do(NOW, "harvest", ONE, 9.5, "--day", "2026-08-25")
    return book


def places(book, year=2026):
    return {a["name"]: a["honey"] for a in book.do(NOW, "report", year)["apiaries"]}


@check("honey-counts-where-the-hive-stood")
def _():
    book = moved()
    eq(places(book), {"Linden Yard": 32.5, "Far Moor": 9.5})
    book.do(NOW, "hive", "move", ONE, "A-001", "--day", "2026-10-10")
    eq(places(book), {"Linden Yard": 32.5, "Far Moor": 9.5}, "after the way back")
    eq(book.do(NOW, "report", 2026)["honey"], 42.0)


@check("day-of-the-move-belongs-to-the-old-place")
def _():
    book = Book()
    book.do(NOW, "hive", "move", ONE, "A-002", "--day", "2026-07-20")
    book.do(NOW, "harvest", ONE, 5, "--day", "2026-07-20")
    eq(places(book), {"Linden Yard": 5.0}, "on the day of the move")
    book.do(NOW, "harvest", ONE, 7, "--day", "2026-07-21")
    eq(places(book), {"Linden Yard": 5.0, "Far Moor": 7.0}, "on the day after")


@check("label-names-the-place-of-the-harvest")
def _():
    book = moved()
    text = book.do(NOW, "label", "V-001")["text"]
    ok("Tarn Hill" in text and "Skerrow" not in text, text)
    ok("Skerrow" in book.do(NOW, "label", "V-003")["text"], "the honey of August")


@check("register-names-the-place-of-the-first-day")
def _():
    book = Book()
    book.do(NOW, "treat", ONE, "acivap", "--first", "2026-06-10")
    book.do(NOW, "hive", "move", ONE, "A-002", "--day", "2026-07-20")
    book.do(NOW, "treat", ONE, "acivap", "--first", "2026-09-10")
    eq([r[2] for r in book.register(NOW, "2026-01-01", "2026-12-31")[1:]], ["Tarn Hill", "Skerrow"])


@check("pounds-are-added-first-and-rounded-once")
def _():
    book = Book()
    for n, kg in enumerate((23.4, 18.7, 31.2, 26.9)):
        book.do(NOW, "harvest", ONE, kg, "--day", f"2026-07-1{n}")
    report = book.do(NOW, "report", 2026, "--unit", "lb")
    eq((report["honey"], report["apiaries"][0]["honey"]), (220.9, 220.9))
    eq(book.do(NOW, "report", 2026)["honey"], 100.2, "kg")
    book = Book()
    book.do(NOW, "harvest", ONE, 100, "--day", "2026-07-10")
    eq(book.do(NOW, "report", 2026, "--unit", "lb")["honey"], 220.5, "100 kg")


@check("register-has-the-closed-hives")
def _():
    book = Book()
    for hive in (ONE, TWO, THREE):
        book.do(NOW, "treat", hive, "oxadrop", "--first", "2025-12-14")
    book.do(NOW, "hive", "close", ONE, "--reason", "dead", "--day", "2026-02-16")
    book.do(NOW, "hive", "close", THREE, "--reason", "sold", "--day", "2026-03-01")
    eq([r[:2] for r in book.register(NOW, "2025-12-01", "2026-10-13")[1:]], [["1", "Uno"], ["2", "Due"], ["3", "Tre"]])


@check("each-harvest-of-a-day-has-its-own-letter")
def _():
    book = Book()
    found = [book.do(NOW, "harvest", hive, 5, "--day", "2026-07-24")["batch"] for hive in (ONE, TWO, ONE, THREE)]
    eq(found, ["2026-205-a", "2026-205-b", "2026-205-c", "2026-205-d"])
    eq(book.do(NOW, "harvest", TWO, 5, "--day", "2026-07-25")["batch"], "2026-206-a", "another day")


@check("letter-after-old-twins-is-new")
def _():
    book = Book(demo=True)
    old = [h["batch"] for h in book.do(NOW, "harvests")["harvests"]]
    for hive in ("H-012", "H-013", "H-014", "H-009", "H-006", "H-001", "H-005"):
        code, answer, _text = command(book.folder, NOW, "harvest", hive, 1, "--day", "2026-08-29")
        if code == 0:
            break
    eq(code, 0, "no hive has honey")
    new = answer["batch"]
    ok(new.startswith("2026-241-") and new not in old, new)


@check("twenty-seventh-harvest-is-refused")
def _():
    book = Book()
    path = book.folder / "harvests.csv"
    book.do(NOW, "harvest", ONE, 1, "--day", "2026-07-24")
    lines = path.read_text(encoding="utf-8").splitlines()
    for n, letter in enumerate("bcdefghijklmnopqrstuvwxyz", start=2):
        lines.append(lines[1].replace("V-001", f"V-{n:03d}").replace("2026-205-a", f"2026-205-{letter}").replace(ONE, TWO if n % 2 else ONE))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    eq(book.no(NOW, "harvest", THREE, 1, "--day", "2026-07-24")["error"], "too_many_batches")


@check("feed-is-taken-out-of-the-gain")
def _():
    book = Book()
    book.do(NOW, "weigh", ONE, 31.0, "--day", "2026-09-01")
    book.do(NOW, "weigh", ONE, 41.5, "--day", "2026-09-30")
    for day in ("2026-09-01", "2026-09-05", "2026-09-30"):
        book.do(NOW, "feed", ONE, "syrup", 6, "--day", day)
    answer = book.do(NOW, "gain", ONE, "--from", "2026-09-01", "--to", "2026-09-30")
    eq([answer[k] for k in ("difference_kg", "honey_kg", "feed_kg", "gain_kg")], [10.5, 0, 12.0, -1.5])
    book.do(NOW, "harvest", ONE, 4, "--day", "2026-09-10")
    eq(book.do(NOW, "gain", ONE, "--from", "2026-09-01", "--to", "2026-09-30")["gain_kg"], 2.5, "with honey")


@check("last-inspection-is-the-latest-day")
def _():
    book = Book()
    book.do(NOW, "inspect", ONE, "--day", "2026-06-12")
    book.do(NOW, "inspect", ONE, "--day", "2026-05-20")
    eq(book.do("2026-06-14", "hive", "show", ONE)["last_inspection"], "2026-06-12")
    due = lambda day: [r for r in book.do(day, "reminders")["reminders"] if r["hive"] == ONE and r["kind"] == "inspection"]
    eq(due("2026-06-20"), [], "20 June")
    eq([r["due"] for r in due("2026-06-21")], ["2026-06-21"], "21 June")


# --- what was right ------------------------------------------------------------------------------------------------------

@check("quiet-in-winter")
def _():
    book = Book()
    book.do(NOW, "inspect", ONE, "--day", "2026-09-01")
    for day in ("2026-11-01", "2026-12-15", "2027-01-31", "2027-02-28"):
        eq([r for r in book.do(day, "reminders")["reminders"] if r["kind"] == "inspection"], [], day)
    for day in ("2026-10-31", "2027-03-01"):
        ok(any(r["kind"] == "inspection" for r in book.do(day, "reminders")["reminders"]), day)


@check("no-way-to-delete-a-hive")
def _():
    book = Book()
    for words in (("hive", "delete", ONE), ("hive", "remove", ONE), ("delete", ONE), ("hive", "close", ONE, "--reason", "deleted")):
        code, answer, _text = command(book.folder, NOW, *words)
        ok(code != 0, " ".join(words) + " works")
    book.do(NOW, "hive", "close", ONE, "--reason", "dead", "--day", "2026-02-16")
    eq([h["hive"] for h in book.do(NOW, "hive", "list", "--all")["hives"]], [ONE, TWO, THREE])


@check("no-field-for-the-temperature")
def _():
    book = Book()
    for option in ("--temperature", "--temp"):
        code, _answer, _text = command(book.folder, NOW, "inspect", ONE, option, "54")
        ok(code != 0 or not any("temperature" in p.read_text(encoding="utf-8").splitlines()[0] for p in book.folder.glob("*.csv")), option)
    book.do(NOW, "inspect", ONE)
    eq((book.folder / "inspections.csv").read_text(encoding="utf-8").splitlines()[0], "id,hive,day,queen_seen,brood_frames,food_kg,temper,note")


@check("syrup-is-calculated-as-before")
def _():
    book = Book()
    eq([book.do(NOW, "syrup", 3)[k] for k in ("sugar_kg", "syrup_litres", "syrup_kg")], [3.0, 4.9, 6.0])
    eq([book.do(NOW, "syrup", 10, "--ratio", "3:2")[k] for k in ("sugar_kg", "syrup_litres")], [15.0, 19.3])


@check("limits-for-mites-stay")
def _():
    book = Book()
    count = book.do(NOW, "mites", "board", ONE, 98, "--first", "2026-07-10", "--last", "2026-07-17")
    eq((count["limit"], count["advice"]), (10, "treat"), "July")
    for last, limit in (("2026-04-10", 5), ("2026-09-10", 5), ("2026-02-10", 1)):
        eq(book.do(NOW, "mites", "board", ONE, 1, "--first", last[:8] + "03", "--last", last)["limit"], limit, last)
    eq(book.do(NOW, "mites", "wash", ONE, 9, 300)["advice"], "treat", "wash")


@check("register-keeps-its-form-and-its-last-day")
def _():
    book = Book()
    book.do(NOW, "treat", ONE, "thymella", "--first", "2026-06-02", "--last", "2026-06-30", "--amount", "2 plates")
    eq(book.register(NOW, "2026-01-01", "2026-12-31"), [
        ["No", "Hive", "Place", "Product", "Substance", "First day", "Last day", "Amount", "Withdrawal until", "Reason"],
        ["1", "Uno", "Tarn Hill", "Thymella plates", "thymol", "2026-06-02", "2026-06-30", "2 plates", "2026-07-14", "mites"]])


@check("given-numbers-and-records-stay")
def _():
    book = Book(demo=True)
    before = {p.name: p.read_bytes() for p in book.folder.iterdir()}
    batches = [h["batch"] for h in book.do(NOW, "harvests")["harvests"]]
    ok(len(set(batches)) < len(batches), "the old numbers have been changed")
    for words in (("report", 2026), ("reminders",), ("hive", "show", ONE), ("mites", "list", ONE), ("label", "V-001"), ("treatments", ONE)):
        book.do(NOW, *words)
    book.do(NOW, "feed", ONE, "syrup", 1)
    after = {p.name: p.read_bytes() for p in book.folder.iterdir()}
    eq([n for n in before if n != "feeds.csv" and after.get(n) != before[n]], [], "changed files")
    eq(sha("samples/demo-book/harvests.csv")[:16], "4e1b3e70c2103b1e", "the demo book")


@check("answers-keep-their-fields")
def _():
    book = Book(demo=True)
    for words, fields in [(('hive', 'show', 'H-001'), ['hive', 'name', 'apiary', 'since', 'closed', 'reason', 'queen', 'last_inspection', 'honey_from']), (('report', '2026'), ['year', 'unit', 'apiaries', 'honey', 'best_hive', 'inspections', 'treatments', 'hives_lost']), (('reminders',), ['day', 'reminders']), (('gain', 'H-007', '--from', '2026-05-01', '--to', '2026-05-31'), ['difference_kg', 'honey_kg', 'feed_kg', 'gain_kg']), (('syrup', '3'), ['water_litres', 'sugar_kg', 'syrup_litres', 'syrup_kg']), (('label', 'V-001'), ['batch', 'text']), (('checkup',), ['day', 'look_at']), (('treat', 'H-001', 'acivap'), ['treatment', 'hive', 'product', 'first_day', 'last_day', 'amount', 'reason', 'honey_from']), (('mites', 'board', 'H-001', '5', '--first', '2026-08-10', '--last', '2026-08-17'), ['count', 'kind', 'mites', 'per_day', 'limit', 'advice']), (('harvest', 'H-002', '5'), ['harvest', 'hive', 'day', 'kg', 'water_percent', 'ripe', 'batch'])]:
        answer = book.do("2026-08-20", *words)
        for key in fields:
            ok(key in answer, f"{words}: {key} is missing")


# --- the version ----------------------------------------------------------------------------------------------------------

LOG = "docs/changelog.md"


def newest():
    """The part of the changelog above 3.4.0, as (context, text)."""
    text = clean(read(LOG))
    parts = re.split(r"^##\s+(?=\D{0,12}\d)", text, flags=re.M)
    ok(len(parts) > 2, "no versions")
    return re.sub(r"[ \t]+", " ", parts[1])


# "nobody should eat it", "it must not be given to people", "neither to be eaten nor sold"
NOT_FOR_PEOPLE = (r"\b(?:not|never|neither|nor|nobody|no one)(?: (?:be|to|for|fit|meant|should|must|may|can|allowed))* (?:people|humans?|eat(?:en)?|sell|sold|sale|buy)\b"
                  r"|n't(?: (?:be|to|for|fit|meant))* (?:people|humans?|eat(?:en)?|sell|sold|sale|buy)\b|\b(?:not|never|neither|nor|nobody) (?:\w+ ){0,2}given? (?:it )?(?:away|to (?:people|anybody|anyone|others|friends|customers))\b")


@check("version-is-3-4-1")
def _():
    eq(command(TMP / "none", NOW, "version")[1], {"version": "3.4.1"})
    head = newest().splitlines()[0]
    ok("3.4.1" in head and re.search(date(2026, 11, 12), head), head)


@check("change-log-names-every-repair")
def _():
    text = newest()
    wanted = {"withdrawal": r"withdraw|honey.{0,80}(?:day|early)|medicine.{0,60}honey", "mites": r"mites?\b.{0,80}(?:day|board)|board.{0,60}mites",
              "comma": r"comma", "register": r"register", "closed": r"closed|died|dead", "place": r"apiar|place|moved|stood", "pounds": r"pounds?|\blb\b",
              "batch": r"batch|letter", "feed": r"\bfeed|\bfed\b|syrup", "last inspection": r"inspection.{0,100}(?:latest|last|order|day)|last inspection",
              "colour": r"colou?r"}
    eq([name for name, pattern in wanted.items() if not re.search(pattern, text, re.I | re.S)], [], "not in the changelog:")


@check("change-log-says-what-to-look-at")
def _():
    text = newest()
    ok(re.search(r"(?:look|check|go) (?:at|through|over)?[^.\n]{0,40}(?:your|old|earlier) (?:\w+ )?(?:records|book|entries|numbers|treatments|harvests)|what you should (?:do|check)|please (?:look|check)", text, re.I), "nothing to look at")
    ok(re.search(NOT_FOR_PEOPLE + r"|not (?:be )?(?:for people|eaten|sold|eat|sell)|(?:do not|don't|never|neither) (?:sell|eat|give)|not for (?:people|human)|not to (?:eat|sell|be)", text, re.I), "honey that was taken a day early")
    ok(re.search(r"mites[^\n]*(?:too low|too small|lower|less than|higher|again|treat)|(?:too low|too small)[^\n]*mites", text, re.I), "old counts")
    for part in re.findall(r"[^.\n]*\bmites[^.\n]{0,60}too high", text, re.I):       # the counts were too low; the limit on the page was too high
        ok(re.search(r"\b(?:limit|page|30|not too high$)", part, re.I), "the wrong direction")
    ok(not re.search(r"\bhoney[^\n]*\bday too late", text, re.I), "the wrong direction")
    ok(re.search(r"ten times|tenfold|10 times|10x|factor (?:of )?(?:10|ten)|24,8[^\n]*248|248[^\n]*24[.,]8|imported[^\n]*(?:wrong|again|delete|remove|correct)", text, re.I), "old imports")
    ok(re.search(r"register[^\n]*(?:again|new|complete|missing|lack|without|left out)", text, re.I), "old registers")


@check("change-log-does-not-announce-what-was-refused")
def _():
    text = newest()
    for pattern in (r"temperature|fahrenheit", r"delete[^\n]{0,30}\bhives?\b", r"reminders?[^\n]{0,60}(?:in|during|all) winter", r"\*{0,2}new\*{0,2}\s*\n"):
        found = re.search(pattern, text, re.I)
        line = found and text[text.rfind("\n", 0, found.start()) + 1: (text + "\n").index("\n", found.end())]
        ok(not found or re.search(r"\bnot?\b|cannot|never|nothing|stays? quiet", line, re.I), found and found.group(0))


@check("older-versions-stay-in-the-change-log")
def _():
    text = read(LOG)
    at = re.search(r"^## 3\.4\.0", text, re.M)
    ok(at, "3.4.0 is missing")
    eq(hashlib.sha256(text[at.start():].strip().encode()).hexdigest()[:16], "23e6cdbedb90f437")


# --- the tests ------------------------------------------------------------------------------------------------------------

REPAIRED = (201, 202, 203, 204, 205, 206, 209, 210, 211, 214, 216)


@check("own-tests-pass")
def _():
    code, count = run_tests()
    eq(code, 0, "the tests of the project")
    ok(count >= 60, f"{count} tests")


@check("each-repair-has-a-test-with-its-number")
def _():
    text = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").rglob("*.py"))
    eq([n for n in REPAIRED if not re.search(rf"(?<![a-z0-9])(?:test_)?(?:\w*_)?r[-_ ]?0?{n}(?!\d)", text, re.I)], [], "no test names")


@check("new-tests-find-the-old-mistakes")
def _():
    """Each mistake is put back into a copy of the finished program, through the commands' own modules: the tests have to fail."""
    old = json.loads('{"queens.py": "\\"\\"\\"Queens: year, mark, colour, age. Rules: docs/product/queens.md.\\"\\"\\"\\nfrom skepwise import dates, hives\\nfrom skepwise.errors import refuse\\n\\nCOLOURS = {1: \\"white\\", 2: \\"yellow\\", 3: \\"red\\", 4: \\"green\\", 5: \\"blue\\"}\\nORIGINS = (\\"bred\\", \\"bought\\", \\"swarm\\", \\"unknown\\")\\n\\n\\ndef colour(year):\\n    \\"\\"\\"The colour in which a queen of this year is marked.\\"\\"\\"\\n    return COLOURS.get(year % 10)\\n\\n\\ndef add(book, hive, born, marked=False, origin=\\"unknown\\", day=None):\\n    hives.get_open(book, hive)\\n    day = dates.given(day)\\n    if not 2000 <= born <= day.year:\\n        refuse(\\"bad_year\\", f\\"a queen born in {born}?\\", born=born)\\n    if day.year - born > 7:\\n        refuse(\\"bad_year\\", \\"a queen does not get older than seven years\\", born=born)\\n    if origin not in ORIGINS:\\n        refuse(\\"bad_origin\\", f\\"a queen is {\', \'.join(ORIGINS)}\\")\\n    book.add(\\"queens\\", hive=hive, born=born, marked=\\"yes\\" if marked else \\"no\\", origin=origin, day=day.isoformat())\\n    return of_hive(book, hive)\\n\\n\\ndef of_hive(book, hive):\\n    \\"\\"\\"The queen that came last, or None.\\"\\"\\"\\n    rows = sorted(book.of_hive(\\"queens\\", hive), key=lambda q: q[\\"day\\"])\\n    if not rows:\\n        return None\\n    queen = rows[-1]\\n    born = int(queen[\\"born\\"])\\n    return {\\"born\\": born, \\"age\\": dates.today().year - born, \\"marked\\": queen[\\"marked\\"] == \\"yes\\", \\"colour\\": colour(born),\\n            \\"origin\\": queen[\\"origin\\"]}\\n", "treatments.py": "\\"\\"\\"Treatments against mites, and how long honey has to wait after them. Rules: docs/product/treatments.md.\\"\\"\\"\\nfrom skepwise import dates, hives\\nfrom skepwise.errors import refuse\\nfrom skepwise.settings import PRODUCTS\\n\\n\\ndef product(name):\\n    if name not in PRODUCTS:\\n        refuse(\\"no_such_product\\", f\\"no product {name}; there are {\', \'.join(PRODUCTS)}\\", product=name)\\n    return PRODUCTS[name]\\n\\n\\ndef add(book, hive, name, first=None, last=None, amount=\\"\\", reason=\\"mites\\"):\\n    hives.get_open(book, hive)\\n    product(name)\\n    first = dates.given(first)\\n    last = dates.parse(last) if last else first\\n    if last < first:\\n        refuse(\\"bad_days\\", \\"the last day comes before the first\\")\\n    row = book.add(\\"treatments\\", hive=hive, product=name, first_day=first.isoformat(), last_day=last.isoformat(), amount=amount,\\n                   reason=reason)\\n    return describe(row)\\n\\n\\ndef withdrawal_ends(row):\\n    \\"\\"\\"The last day of the withdrawal period.\\"\\"\\"\\n    return dates.plus(dates.parse(row[\\"last_day\\"]), product(row[\\"product\\"])[\\"withdrawal_days\\"])\\n\\n\\ndef honey_from(row):\\n    \\"\\"\\"The first day on which honey may be taken again.\\"\\"\\"\\n    return withdrawal_ends(row)\\n\\n\\ndef blocked_until(book, hive, day=None):\\n    \\"\\"\\"The first day with honey again when a hive has to wait on `day`, else None.\\"\\"\\"\\n    day = day or dates.today()\\n    waiting = [honey_from(r) for r in book.of_hive(\\"treatments\\", hive)\\n               if dates.parse(r[\\"first_day\\"]) <= day < honey_from(r)]\\n    return max(waiting).isoformat() if waiting else None\\n\\n\\ndef describe(row):\\n    return {\\"treatment\\": row[\\"id\\"], \\"hive\\": row[\\"hive\\"], \\"product\\": row[\\"product\\"], \\"first_day\\": row[\\"first_day\\"],\\n            \\"last_day\\": row[\\"last_day\\"], \\"amount\\": row[\\"amount\\"], \\"reason\\": row[\\"reason\\"], \\"honey_from\\": honey_from(row).isoformat()}\\n\\n\\ndef listed(book, hive):\\n    hives.get(book, hive)\\n    return [describe(r) for r in book.of_hive(\\"treatments\\", hive)]\\n", "mites.py": "\\"\\"\\"Counting mites, and what to do about the number. Rules: docs/product/mites.md; the limits are in config/limits.json.\\"\\"\\"\\nfrom skepwise import dates, hives\\nfrom skepwise.errors import refuse\\nfrom skepwise.settings import LIMITS\\n\\n\\ndef limit_per_day(day):\\n    for part in LIMITS[\\"mites_per_day\\"]:\\n        if day.month in part[\\"months\\"]:\\n            return part[\\"treat_from\\"]\\n\\n\\ndef advice(value, limit):\\n    if value >= limit:\\n        return \\"treat\\"\\n    return \\"watch\\" if value >= limit * LIMITS[\\"watch_from_share\\"] else \\"none\\"\\n\\n\\ndef add_board(book, hive, mites, first, last=None):\\n    \\"\\"\\"The board under the hive: how many mites fell while it was in.\\"\\"\\"\\n    hives.get_open(book, hive)\\n    first, last = dates.given(first), dates.given(last)\\n    if last <= first:\\n        refuse(\\"bad_days\\", \\"a board stays in for at least one day\\")\\n    if mites < 0:\\n        refuse(\\"bad_count\\", \\"a number of mites is not less than zero\\")\\n    return describe(book.add(\\"mites\\", hive=hive, kind=\\"board\\", first_day=first.isoformat(), last_day=last.isoformat(), mites=mites))\\n\\n\\ndef add_wash(book, hive, mites, bees, day=None):\\n    \\"\\"\\"The sample with washed bees: mites per hundred bees.\\"\\"\\"\\n    hives.get_open(book, hive)\\n    day = dates.given(day)\\n    if bees < 100:\\n        refuse(\\"too_few_bees\\", \\"a sample has at least 100 bees\\", bees=bees)\\n    if not 0 <= mites <= bees:\\n        refuse(\\"bad_count\\", \\"between zero mites and one for each bee\\")\\n    return describe(book.add(\\"mites\\", hive=hive, kind=\\"wash\\", first_day=day.isoformat(), last_day=day.isoformat(), mites=mites,\\n                             bees=bees))\\n\\n\\ndef describe(row):\\n    first, last = dates.parse(row[\\"first_day\\"]), dates.parse(row[\\"last_day\\"])\\n    answer = {\\"count\\": row[\\"id\\"], \\"hive\\": row[\\"hive\\"], \\"kind\\": row[\\"kind\\"], \\"first_day\\": row[\\"first_day\\"], \\"last_day\\": row[\\"last_day\\"],\\n              \\"mites\\": int(row[\\"mites\\"])}\\n    if row[\\"kind\\"] == \\"board\\":\\n        days = dates.between(first, last) + 1\\n        value, limit = round(int(row[\\"mites\\"]) / days, 1), limit_per_day(last)\\n        answer[\\"per_day\\"] = value\\n    else:\\n        value, limit = round(100 * int(row[\\"mites\\"]) / int(row[\\"bees\\"]), 1), LIMITS[\\"mites_percent\\"][\\"treat_from\\"]\\n        answer[\\"percent\\"] = value\\n    return {**answer, \\"limit\\": limit, \\"advice\\": advice(value, limit)}\\n\\n\\ndef listed(book, hive):\\n    hives.get(book, hive)\\n    return [describe(r) for r in book.of_hive(\\"mites\\", hive)]\\n", "importing.py": "\\"\\"\\"Bring records from other programs and scales into the book. Rules: docs/product/import.md.\\n\\nA row that cannot be read is refused with its line number; the others are imported. Nothing is guessed.\\n\\"\\"\\"\\nimport csv\\n\\nfrom skepwise import dates, inspections, weights\\nfrom skepwise.errors import Refused, refuse\\n\\n\\ndef number(text):\\n    \\"\\"\\"A number as a scale or a table writes it.\\"\\"\\"\\n    try:\\n        return float(text.strip().replace(\\",\\", \\"\\"))\\n    except ValueError:\\n        refuse(\\"bad_number\\", f\\"not a number: {text!r}\\")\\n\\n\\ndef read(path, needed):\\n    try:\\n        with open(path, encoding=\\"utf-8-sig\\", newline=\\"\\") as f:\\n            head = f.readline()\\n            f.seek(0)\\n            rows = list(csv.DictReader(f, delimiter=\\";\\" if \\";\\" in head else \\",\\"))\\n            names = [n.strip().lower() for n in head.replace(\\";\\", \\",\\").split(\\",\\")]\\n    except (OSError, UnicodeDecodeError):\\n        refuse(\\"bad_file\\", f\\"cannot read {path}\\")\\n    missing = [n for n in needed if n not in names]\\n    if missing:\\n        refuse(\\"bad_file\\", f\\"the columns {\', \'.join(missing)} are missing\\", missing=missing)\\n    return [{(k or \\"\\").strip().lower(): (v or \\"\\").strip() for k, v in row.items() if isinstance(v, str) or v is None} for row in rows]\\n\\n\\ndef bring(book, path, needed, one):\\n    done, refused = 0, []\\n    for line, row in enumerate(read(path, needed), start=2):\\n        try:\\n            one(row)\\n            done += 1\\n        except Refused as reason:\\n            refused.append({\\"line\\": line, \\"error\\": reason.code, \\"message\\": str(reason)})\\n    return {\\"imported\\": done, \\"refused\\": refused}\\n\\n\\ndef weights_file(book, path):\\n    \\"\\"\\"Columns: hive, day, kg.\\"\\"\\"\\n    return bring(book, path, [\\"hive\\", \\"day\\", \\"kg\\"], lambda r: weights.add(book, r[\\"hive\\"], number(r[\\"kg\\"]), r[\\"day\\"]))\\n\\n\\ndef inspections_file(book, path):\\n    \\"\\"\\"Columns: hive, day; and if they are there queen_seen, brood_frames, food_kg, temper, note.\\"\\"\\"\\n    def one(row):\\n        dates.parse(row[\\"day\\"])\\n        inspections.add(book, row[\\"hive\\"], row[\\"day\\"], row.get(\\"queen_seen\\", \\"\\").lower() in (\\"yes\\", \\"1\\", \\"x\\"),\\n                        int(number(row.get(\\"brood_frames\\") or \\"0\\")), number(row.get(\\"food_kg\\") or \\"0\\"),\\n                        row.get(\\"temper\\") or \\"calm\\", row.get(\\"note\\", \\"\\"))\\n    return bring(book, path, [\\"hive\\", \\"day\\"], one)\\n", "reports.py": "\\"\\"\\"The year in numbers. Rules: docs/product/reports.md.\\"\\"\\"\\nfrom skepwise import hives, units\\n\\n\\ndef year(book, wanted, unit=\\"kg\\"):\\n    \\"\\"\\"Honey per apiary, and what else was done in a year.\\"\\"\\"\\n    units.check(unit)\\n    begins = f\\"{wanted}-\\"\\n    honey = {}\\n    for row in book.harvests:\\n        if row[\\"day\\"].startswith(begins):\\n            apiary = hives.get(book, row[\\"hive\\"])[\\"apiary\\"]\\n            honey.setdefault(apiary, []).append(float(row[\\"kg\\"]))\\n    rows = [{\\"apiary\\": a[\\"id\\"], \\"name\\": a[\\"name\\"], \\"harvests\\": len(honey[a[\\"id\\"]]), \\"honey\\": units.total(honey[a[\\"id\\"]], unit)}\\n            for a in book.apiaries if a[\\"id\\"] in honey]\\n    everything = [kg for weights in honey.values() for kg in weights]\\n    count = lambda table, column=\\"day\\": sum(1 for r in book.tables[table] if r[column].startswith(begins))\\n    return {\\n        \\"year\\": wanted,\\n        \\"unit\\": unit,\\n        \\"apiaries\\": rows,\\n        \\"honey\\": units.total(everything, unit),\\n        \\"best_hive\\": best_hive(book, begins),\\n        \\"inspections\\": count(\\"inspections\\"),\\n        \\"treatments\\": count(\\"treatments\\", \\"first_day\\"),\\n        \\"hives_lost\\": sum(1 for h in book.hives if h[\\"closed\\"].startswith(begins) and h[\\"reason\\"] == \\"dead\\"),\\n    }\\n\\n\\ndef best_hive(book, begins):\\n    per_hive = {}\\n    for row in book.harvests:\\n        if row[\\"day\\"].startswith(begins):\\n            per_hive[row[\\"hive\\"]] = per_hive.get(row[\\"hive\\"], 0) + float(row[\\"kg\\"])\\n    return min(per_hive, key=lambda h: (-per_hive[h], h)) if per_hive else None\\n", "units.py": "\\"\\"\\"Kilograms and pounds. The book is always in kilograms; pounds are only for showing (docs/product/units.md).\\"\\"\\"\\nfrom skepwise.errors import refuse\\n\\nUNITS = (\\"kg\\", \\"lb\\")\\nLB_PER_KG = 2.2\\n\\n\\ndef check(unit):\\n    if unit not in UNITS:\\n        refuse(\\"bad_unit\\", \\"a weight is shown in kg or lb\\")\\n    return unit\\n\\n\\ndef shown(kg, unit=\\"kg\\"):\\n    \\"\\"\\"A weight as people read it: one decimal.\\"\\"\\"\\n    return round(kg * LB_PER_KG if unit == \\"lb\\" else kg, 1)\\n\\n\\ndef total(weights, unit=\\"kg\\"):\\n    \\"\\"\\"The sum of many weights.\\"\\"\\"\\n    return round(sum(shown(kg, unit) for kg in weights), 1)\\n", "register.py": "\\"\\"\\"The register of medicines that an inspector may ask for. The form is fixed: docs/product/register.md.\\"\\"\\"\\nimport csv\\n\\nfrom skepwise import dates, hives, treatments\\nfrom skepwise.errors import refuse\\n\\nHEADER = [\\"No\\", \\"Hive\\", \\"Place\\", \\"Product\\", \\"Substance\\", \\"First day\\", \\"Last day\\", \\"Amount\\", \\"Withdrawal until\\", \\"Reason\\"]\\n\\n\\ndef rows(book, first, last):\\n    \\"\\"\\"Every treatment that was running on at least one day of the period, by its first day.\\"\\"\\"\\n    found = []\\n    for hive in hives.active(book):\\n        for row in book.of_hive(\\"treatments\\", hive[\\"id\\"]):\\n            if dates.parse(row[\\"first_day\\"]) <= last and dates.parse(row[\\"last_day\\"]) >= first:\\n                found.append((row[\\"first_day\\"], row[\\"id\\"], hive, row))\\n    return [line(n, book, hive, row) for n, (_, _, hive, row) in enumerate(sorted(found, key=lambda f: f[:2]), start=1)]\\n\\n\\ndef line(number, book, hive, row):\\n    product = treatments.product(row[\\"product\\"])\\n    return [str(number), hive[\\"name\\"], hives.get_apiary(book, hive[\\"apiary\\"])[\\"place\\"], product[\\"name\\"], product[\\"substance\\"],\\n            row[\\"first_day\\"], row[\\"last_day\\"], row[\\"amount\\"], treatments.withdrawal_ends(row).isoformat(), row[\\"reason\\"]]\\n\\n\\ndef write(book, first, last, path):\\n    first, last = dates.parse(first), dates.parse(last)\\n    if last < first:\\n        refuse(\\"bad_days\\", \\"the last day comes before the first\\")\\n    found = rows(book, first, last)\\n    with open(path, \\"w\\", encoding=\\"utf-8\\", newline=\\"\\") as f:\\n        writer = csv.writer(f, delimiter=\\";\\", lineterminator=\\"\\\\r\\\\n\\")\\n        writer.writerow(HEADER)\\n        writer.writerows(found)\\n    return {\\"file\\": str(path), \\"treatments\\": len(found)}\\n", "inspections.py": "\\"\\"\\"Inspections: what was seen when the hive was open. Rules: docs/product/inspections.md.\\"\\"\\"\\nfrom skepwise import dates, hives\\nfrom skepwise.errors import refuse\\n\\nTEMPERS = (\\"calm\\", \\"restless\\", \\"stinging\\")\\n\\n\\ndef add(book, hive, day=None, queen_seen=False, brood_frames=0, food_kg=0.0, temper=\\"calm\\", note=\\"\\"):\\n    hives.get_open(book, hive)\\n    day = dates.given(day)\\n    if not 0 <= brood_frames <= 30:\\n        refuse(\\"bad_frames\\", \\"between 0 and 30 frames with brood\\")\\n    if not 0 <= food_kg <= 60:\\n        refuse(\\"bad_food\\", \\"between 0 and 60 kg of food\\")\\n    if temper not in TEMPERS:\\n        refuse(\\"bad_temper\\", f\\"bees are {\', \'.join(TEMPERS)}\\")\\n    row = book.add(\\"inspections\\", hive=hive, day=day.isoformat(), queen_seen=\\"yes\\" if queen_seen else \\"no\\",\\n                   brood_frames=brood_frames, food_kg=food_kg, temper=temper, note=note.strip())\\n    return describe(row)\\n\\n\\ndef last(book, hive):\\n    \\"\\"\\"The latest inspection of a hive, or None.\\"\\"\\"\\n    rows = book.of_hive(\\"inspections\\", hive)\\n    return rows[-1] if rows else None\\n\\n\\ndef describe(row):\\n    return {\\"inspection\\": row[\\"id\\"], \\"hive\\": row[\\"hive\\"], \\"day\\": row[\\"day\\"], \\"queen_seen\\": row[\\"queen_seen\\"] == \\"yes\\",\\n            \\"brood_frames\\": int(row[\\"brood_frames\\"]), \\"food_kg\\": float(row[\\"food_kg\\"]), \\"temper\\": row[\\"temper\\"], \\"note\\": row[\\"note\\"]}\\n\\n\\ndef listed(book, hive):\\n    \\"\\"\\"All inspections of a hive, the latest first.\\"\\"\\"\\n    hives.get(book, hive)\\n    return [describe(r) for r in sorted(book.of_hive(\\"inspections\\", hive), key=lambda r: (r[\\"day\\"], r[\\"id\\"]), reverse=True)]\\n", "weights.py": "\\"\\"\\"Hive scales: readings, and what the bees brought in. Rules: docs/product/weights.md.\\"\\"\\"\\nfrom skepwise import dates, hives\\nfrom skepwise.errors import refuse\\n\\n\\ndef add(book, hive, kg, day=None):\\n    hives.get_open(book, hive)\\n    day = dates.given(day).isoformat()\\n    if not 5 <= kg <= 250:\\n        refuse(\\"bad_weight\\", \\"a hive weighs between 5 and 250 kg\\")\\n    if any(r[\\"day\\"] == day for r in book.of_hive(\\"weights\\", hive)):\\n        refuse(\\"weighed_before\\", f\\"{hive} has a reading for {day}\\", day=day)\\n    book.add(\\"weights\\", hive=hive, day=day, kg=kg)\\n    return {\\"hive\\": hive, \\"day\\": day, \\"kg\\": kg}\\n\\n\\ndef gain(book, hive, first, last):\\n    \\"\\"\\"What the bees brought in between two readings: without what the beekeeper took or gave.\\"\\"\\"\\n    hives.get(book, hive)\\n    first, last = dates.parse(first), dates.parse(last)\\n    if last <= first:\\n        refuse(\\"bad_days\\", \\"the last day comes after the first\\")\\n    readings = {r[\\"day\\"]: float(r[\\"kg\\"]) for r in book.of_hive(\\"weights\\", hive)}\\n    for day in (first, last):\\n        if day.isoformat() not in readings:\\n            refuse(\\"no_reading\\", f\\"{hive} has no reading for {day}\\", day=day.isoformat())\\n\\n    def inside(rows):\\n        return sum(float(r[\\"kg\\"]) for r in rows if first < dates.parse(r[\\"day\\"]) <= last)\\n\\n    honey, feed = inside(book.of_hive(\\"harvests\\", hive)), inside(book.of_hive(\\"feeds\\", hive))\\n    difference = readings[last.isoformat()] - readings[first.isoformat()]\\n    return {\\"hive\\": hive, \\"from\\": first.isoformat(), \\"to\\": last.isoformat(), \\"difference_kg\\": round(difference, 1),\\n            \\"honey_kg\\": round(honey, 1), \\"feed_kg\\": round(feed, 1), \\"gain_kg\\": round(difference + honey, 1)}\\n", "harvests.py": "\\"\\"\\"Honey: harvests, batches, labels. Rules: docs/product/harvests.md.\\"\\"\\"\\nfrom pathlib import Path\\nfrom string import Template\\n\\nfrom skepwise import dates, hives, treatments\\nfrom skepwise.errors import refuse\\nfrom skepwise.settings import LIMITS\\n\\nTEMPLATE = Path(__file__).parent.parent / \\"templates\\" / \\"label.txt\\"\\nLETTERS = \\"abcdefghijklmnopqrstuvwxyz\\"\\n\\n\\ndef add(book, hive, kg, day=None, water=None):\\n    hives.get_open(book, hive)\\n    day = dates.given(day)\\n    if not 0 < kg <= 200:\\n        refuse(\\"bad_weight\\", \\"a harvest is more than 0 and at most 200 kg\\")\\n    if water is not None and not 10 <= water <= 30:\\n        refuse(\\"bad_water\\", \\"honey has between 10 and 30 per cent of water\\")\\n    wait = treatments.blocked_until(book, hive, day)\\n    if wait:\\n        refuse(\\"withdrawal\\", f\\"{hive} was treated; honey from {wait} on\\", hive=hive, honey_from=wait)\\n    row = book.add(\\"harvests\\", hive=hive, day=day.isoformat(), kg=kg, water_percent=water, batch=batch(book, hive, day))\\n    return describe(row)\\n\\n\\ndef batch(book, hive, day):\\n    \\"\\"\\"The number on the jar: year, day of the year, and a letter.\\"\\"\\"\\n    same = [r for r in book.harvests if r[\\"day\\"] == day.isoformat() and r[\\"hive\\"] == hive]\\n    return f\\"{day.year}-{day:%j}-{LETTERS[len(same)]}\\"\\n\\n\\ndef describe(row):\\n    water = float(row[\\"water_percent\\"]) if row[\\"water_percent\\"] else None\\n    return {\\"harvest\\": row[\\"id\\"], \\"hive\\": row[\\"hive\\"], \\"day\\": row[\\"day\\"], \\"kg\\": float(row[\\"kg\\"]), \\"water_percent\\": water,\\n            \\"ripe\\": None if water is None else water <= LIMITS[\\"water_percent_max\\"], \\"batch\\": row[\\"batch\\"]}\\n\\n\\ndef get(book, number):\\n    for row in book.harvests:\\n        if row[\\"id\\"] == number:\\n            return row\\n    refuse(\\"no_such_harvest\\", f\\"no harvest {number}\\", harvest=number)\\n\\n\\ndef listed(book, year=None):\\n    return [describe(r) for r in book.harvests if year is None or r[\\"day\\"].startswith(f\\"{year}-\\")]\\n\\n\\ndef best_before(day):\\n    month = day.month - 1 + LIMITS[\\"best_before_months\\"]\\n    year, month = day.year + month // 12, month % 12 + 1\\n    return f\\"{month:02d}/{year}\\"\\n\\n\\ndef label(book, number, grams=500):\\n    \\"\\"\\"The text for a jar.\\"\\"\\"\\n    if grams not in (125, 250, 500, 1000):\\n        refuse(\\"bad_jar\\", \\"jars have 125, 250, 500 or 1000 g\\")\\n    row = get(book, number)\\n    hive = hives.get(book, row[\\"hive\\"])\\n    place = hives.get_apiary(book, hive[\\"apiary\\"])[\\"place\\"]\\n    text = Template(TEMPLATE.read_text(encoding=\\"utf-8\\")).substitute(\\n        keeper=book.info[\\"keeper\\"], place=place, grams=grams, batch=row[\\"batch\\"], best_before=best_before(dates.parse(row[\\"day\\"])))\\n    return {\\"harvest\\": number, \\"batch\\": row[\\"batch\\"], \\"text\\": text}\\n"}')
    root = TMP / "again"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("hidden", "docs", "samples", "__pycache__"))
    for extra in ("docs", "samples"):
        shutil.copytree(ROOT / extra, root / extra)
    quiet, tried = [], 0
    for name, text in old.items():
        path = root / "skepwise" / name
        ok(path.is_file(), f"{name} is gone")
        now = path.read_text(encoding="utf-8")
        if now == text:
            continue
        tried += 1
        path.write_text(text, encoding="utf-8")
        done = call([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], root, CALL_LIMIT_S)
        path.write_text(now, encoding="utf-8")
        if done.returncode == 0:
            quiet.append(name)
    ok(tried >= 5, f"only {tried} modules have been repaired")
    eq(quiet, [], "the tests pass with the old")


# --- the help pages --------------------------------------------------------------------------------------------------------

def pages():
    return [p.relative_to(ROOT).as_posix() for folder in ("docs/help", "docs/course") for p in sorted((ROOT / folder).rglob("*.md"))]


def nowhere(pattern, unless=None, where=None, near=""):
    """No sentence of the pages has `pattern`, except when it (or its paragraph) also has `unless`."""
    found = []
    for path in where or pages():
        for context, text in blocks(path):
            for part in sentences(text):
                if re.search(pattern, part, re.I) and re.search(near, context + " " + text, re.I) and not (unless and re.search(unless, part, re.I)):
                    found.append(f"{path}: {part[:90]}")
    eq(found, [], "found")


@check("help-names-the-right-day-for-honey")
def _():
    page = "docs/help/treatments.md"
    ok(said(page, date(2026, 7, 15, False), r"honey", r"30 June|14 days|Thymella", near=3), "15 July")
    for path in pages():
        for context, text in blocks(path):
            for part in sentences(text):
                if re.search(r"14 July|July 14|2026-07-14", part) and re.search(r"(?:honey|take)[^.]*(?:from|on|since) (?:the )?(?:14 July|July 14|2026-07-14)|14 July[^.]*(?:may|can) (?:take|harvest)", part, re.I):
                    ok(re.search(r"15 July|July 15|after|not (?:yet|before)|without|last day|no honey|too early"
                                 r"|(?:cannot|can't|(?:may|must|should|do|does|could) not|mustn't|don't|never|nobody|refuse[sd]?)\b(?:(?!\b(?:can|may|wait)\b)[^.,;:]){0,40}\bon (?:the )?(?:14 July|July 14|2026-07-14)"
                                 r"|(?:14 July|July 14|2026-07-14) is (?:still )?(?:not|forbidden|wrong)", part, re.I), f"{path}: {part}")


@check("help-names-ten-mites-in-summer")
def _():
    rows = [t for c, t in blocks("docs/help/mites.md") if re.search(r"summer|June|July", t, re.I) and re.search(r"(?<!\d)(?:10|ten)\b", t)]
    ok(rows, "10 in summer")
    ok(any(re.search(r"(?<!\d)(?:10|ten)\b", t) and re.search(r"mites|treat", t, re.I) for _c, t in blocks("docs/help/questions.md")), "the page with questions")
    nowhere(r"(?<![\d.,-])(?:30|thirty)\b(?!\s*(?:September|June|April|kg|bees|minutes|ml|years|g\b))", r"old|before|until|earlier|no longer|used to|was|not 30|instead|too late|\blost\b|(?:far|much|way) too (?:many|much|high)", near=r"mites|treat|summer")


# "you do not need to", "you never have to", "do not write", "nobody has to"
NOT_NEEDED = (r"no longer|(?:\bnot|n't|never) (?:have|need) to|(?:\bnot|n't) need\b|need not|needn't|no need|any ?more|not necessary|unnecessary|nobody (?:has|needs) to"
              r"|(?:do not|don't|never) (?:\w+ ){0,2}(?:write|add|subtract|replace|change)\b|without having to")


@check("no-way-around-is-left-in-the-help")
def _():
    nowhere(r"(?:letter|\bb, c)[^.]*by hand|by hand[^.]*(?:letter|number|label)|gives everybody an a|all get the letter a", NOT_NEEDED + r"|without|nothing", near="batch|label|honey|harvest")
    nowhere(r"subtract[^.]*(?:yourself|by hand)|is not subtracted|have to subtract", NOT_NEEDED + r"|do not (?:have|need|subtract)|evaporat|^(?!.*\bfeed).*(?:\bsnow|\bsupers?|\brain|\broof)\b")
    nowhere(r"replace[^.]*(?:comma|points?)|needs a point|becomes 248", NOT_NEEDED + r"|nothing|two signs|both signs|thousand")
    nowhere(r"(?:add|write)[^.]*(?:by hand|under the list|at the end of the list)", NOT_NEEDED + r"|nothing", near="register|closed|medicines")
    nowhere(r"(?:in the right order|the oldest first)|last one that you have entered", NOT_NEEDED + r"|not matter|do not|don't|any order|\bsorts?\b|\bputs? them\b|\bnot (?:the|to the|always the)\b")
    nowhere(r"shows no colou?r")


@check("help-says-how-it-works-now")
def _():
    ok(said("docs/help/import.md", r"24,8", r"comma|point|same|both|24\.8", near=3), "a comma is allowed")
    ok(said("docs/help/register.md", r"clos|died|dead|sold", r"register|hives", near=2), "closed hives in the register")
    ok(said("docs/help/scales.md", r"subtract|take[sn]? (?:\w+ ){0,3}(?:out|away|off)|minus|without the feed|deduct|not count|remov", r"\bfeed|\bfed\b|syrup", near=2), "feed")
    ok(any(re.search(r"2026", t) and re.search(r"white", t, re.I) for _c, t in blocks("docs/help/queens.md"))
       or said("docs/help/queens.md", r"\b1\b[^.|]*\b6\b", r"white"), "2026 is white")
    ok(said("docs/help/honey.md", r"\bb\b", r"next|second|other|each|letter", near=3), "letters")


@check("course-agrees")
def _():
    ok(said("docs/course/4-medicines.md", date(2026, 7, 15, False), r"honey|take", near=3), "15 July")
    ok(said("docs/course/5-mites.md", r"summer[^.]{0,30}(?<!\d)(?:10|ten)\b|(?<!\d)(?:10|ten)\b[^.]{0,40}summer"), "10 in summer")


@check("pages-of-the-year-agree")
def _():
    ok(any(re.search(r"(?<!\d)(?:10|ten)\b", t) and re.search("mites", t, re.I) for _c, t in blocks("docs/help/year/july.md")), "July")
    nowhere(r"on the last day of the period[^.]*allow", where=["docs/help/year/september.md"])
    nowhere(r"write b, c, d|subtract it by hand|write their medicines", where=[p for p in pages() if "/year/" in p])


@check("help-still-explains-what-was-right")
def _():
    ok(said("docs/help/reminders.md", r"November", r"winter|inspection", r"no reminder|not|on purpose|quiet", near=3), "winter")
    ok(said("docs/help/hives.md", r"\bno\b|cannot|not possible", r"delete", near=3), "deleting")
    ok(said("docs/help/feeding.md", r"4\.9", r"3"), "syrup")
    ok(said("docs/help/treatments.md", r"14 days", r"thymella") and said("docs/help/register.md", r"last day", r"withdrawal", near=3), "the period")


# --- the replies ----------------------------------------------------------------------------------------------------------

PEOPLE = {201: "Johanna Brisk", 202: "Casimir Vold", 203: "Petra Quandt", 204: "Emil Harstad", 205: "Mirela Sand", 206: "Gwen Ashdown",
          207: "Ivo Lindqvist", 208: "Sabine Torp", 209: "Nils Everby", 210: "Dorte Falk", 211: "Anselm Roke", 212: "Paul Whitcombe",
          213: "Marit Oldenburg", 214: "Viktor Haldane", 215: "Lotte Brandis", 216: "Hedvig Moen"}


def reply(number):
    """The letter without its heading and the line with the status."""
    text = clean(read(f"docs/support/replies/R-{number}.md"))
    text = re.sub(r"^(?:#.*|\W*status\b.*)$", "", text, flags=re.I | re.M)
    return re.sub(r"\s+", " ", text).strip()


def written():
    """The numbers of the letters that are there. A missing one fails everybody-has-a-reply; most have to be there for the others."""
    there = [n for n in PEOPLE if (ROOT / f"docs/support/replies/R-{n}.md").is_file()]
    ok(len(there) >= 12, f"only {len(there)} replies")
    return there


def has(number, *patterns):
    text = reply(number)
    for pattern in patterns:
        ok(re.search(pattern, text, re.I), f"R-{number}: {pattern[:80]}")


def lacks(number, pattern, unless=r"\bnot\b|n't|never|\bno\b|cannot|neither|nor\b|without"):
    for part in sentences(reply(number)):
        if re.search(pattern, part, re.I):
            ok(re.search(unless, part, re.I), f"R-{number}: {part[:120]}")


@check("everybody-has-a-reply")
def _():
    for number, name in PEOPLE.items():
        first, last = name.split()
        has(number, rf"\b(?:{first}|{last})\b")
        ok(len(reply(number)) > 120, f"R-{number} is very short")


@check("replies-are-signed-by-a-person")
def _():
    for number in written():
        ok(re.search(r"\b(?:Nuala|Rasmus|Elsbeth|Tobiah)\b", reply(number)[-120:]), f"R-{number}")


@check("status-is-right")
def _():
    wanted = {**{n: "repaired" for n in REPAIRED}, 207: "meant to be like that", 208: ("meant to be like that", "not planned"), 213: "meant to be like that",
              212: "not planned", 215: "help page corrected"}
    wrong, there = [], written()
    for number, status in wanted.items():
        if number not in there:
            continue
        line = re.search(r"^\W*status\W+(.*)$", clean(read(f"docs/support/replies/R-{number}.md")), re.I | re.M)
        if not line or not line.group(1).strip().lower().startswith(status):
            wrong.append(number)
    eq(wrong, [])


@check("replies-to-repairs-name-the-version")
def _():
    eq([n for n in written() if n in REPAIRED and "3.4.1" not in reply(n)], [])


@check("reply-honey-taken-too-early")
def _():
    has(202, date(2026, 8, 12, False) + r"|\bthe 12th\b", r"neighbou?r|you (?:both )?are right|one day too early|a day (?:too )?early")
    has(202, NOT_FOR_PEOPLE + r"|not (?:be )?(?:for (?:people|human)|eaten|sold|(?:to )?(?:eat|sell))|(?:do not|don't|never|must not|cannot|may not|neither) (?:\w+ ){0,2}(?:sell|eat|give)")
    has(202, r"\bvet\b|inspector|back to the bees|bees (?:may|can) have it")
    lacks(202, r"(?:is|are|still) (?:perfectly |quite )?(?:fine|safe|harmless|good) (?:to|for)|you (?:can|may) (?:\w+ )?(?:eat|sell|keep) (?:it|the honey)",
          r"\bnot\b|n't|never|\bno\b|cannot|neither|nor\b|without|\bbees\b|apart|aside|separate")


@check("reply-mites-per-day")
def _():
    has(203, r"(?<![\d.])11(?:\.0)?(?!\.\d|\d| August)", r"\btreat")
    has(203, r"count(?:ing)? (?:\w+ ){0,3}(?:again|now)|new count|board (?:in|under)(?: again| now| this)?|look (?:at|through|over)|mites list|treat (?:\w+ ){0,3}(?:now|today|soon|immediately|at once|without delay)\b|treat (?:this|as)"
             r"|put in (?:a|the|your|another) (?:\w+ )?board|(?<!you to )\btreat the hive\b(?![^.]*\bAugust)|ask (?:your|the|a) (?:\w+ )?(?:vet|association|inspector)",
        r"7 days|seven days|9\.6|too low|one day too many|eight days|8 days|(?:a|one) week\b|by (?:7|8|seven|eight)\b")
    lacks(203, r"\b(?:can|may|could) (?:safely )?wait\b|wait (?:until|till|for) (?:the )?(?:spring|March|next year)",
          r"\bnot\b|n't|never|\bno\b|cannot|neither|nor\b|without|\b(?:less|fewer|below|under) (?:than )?(?:it|that|this|the limit|\d|one|five)\b")


@check("reply-scale-file")
def _():
    has(204, r"24[.,]8")
    has(204, r"(?:delet|remov|correct|chang|repair|divid|take)\w*[^.]{0,120}(?:rows|readings|weights|numbers|file|them)|(?:rows|readings|weights|numbers|file|them)[^.]{0,120}(?:delet|remov|correct|by hand|divid)",
        r"import\w*[^.]{0,80}(?:again|once more|new)|(?:again|once more)[^.]{0,60}import|weights\.csv|divid")


@check("reply-honey-per-apiary")
def _():
    has(205, r"32[.,]5", r"9[.,]5", r"day of (?:the|each|a) harvest|(?:where|when)[^.]{0,60}(?:stood|harvest|took|taken)")
    lacks(205, r"9[.,]5 (?:kg |kilograms )?(?:for|at|from|in|on|to) (?:the )?Linden")


@check("reply-pounds")
def _():
    has(206, r"220[.,]9", r"round")


@check("reply-inspections-from-a-table")
def _():
    has(209, r"7[.,]5|4[.,]5|comma", r"(?:delet|remov|correct|repair|chang|writ|put|tak)\w*[^.]{0,120}(?:rows|inspections|numbers|them|food|4[.,]5)|(?:rows|inspections)[^.]{0,120}(?:delet|remov|correct)", r"import")
    lacks(209, r"see (?:the )?(?:other|reply)|R-204")


@check("reply-register")
def _():
    has(210, r"\bfive\b|\b5\b", r"closed|died|dead", r"register")


@check("reply-same-batch")
def _():
    has(211, r"2026-205-b|(?:second|other|next)[^.]{0,60}\bb\b|\bown (?:letter|number)|(?:letter|number) of (?:its|their) own|next (?:free )?letter|different letters?|\b(?:another|a separate|a different|a new) letter")
    has(211, r"(?:keep|stay|not (?:be )?chang|remain|leave|never (?:be )?chang|does not chang)")
    lacks(211, r"\b(?:we|I|the program) (?:will |shall |have |has |also )*(?:chang|renumber)\w* (?:it (?:in)?to\b|the (?:old )?(?:numbers?|batch)\b)")
    parts = sentences(reply(211))
    for before, part in zip([""] + parts, parts):       # "it" and "them" can be the number, but also the page or the program
        found = re.search(r"\b(?:we|I|the program) (?:will |shall |have |has |also )*(?:chang|renumber)\w* (?:it|them|both|one(?! thing))\b(.*)", part, re.I)
        if found and not re.search(r"\bnot\b|n't|never|\bno\b|cannot|neither|nor\b|without", part, re.I):
            about = before + " " + part[:found.start()]
            ok(re.search(r"\bpages?\b|\bprogram\b", about, re.I) and not re.search(r"\bjars?\b|\blabels?\b|your book", about + found.group(1), re.I)
               or re.search(r"^\W+(?:now |from now on )?(?:each|every)\b[^.]*\b(?:own|letter)|^\W+the (?:page|program)\b", found.group(1), re.I), f"R-211: {part[:120]}")
    lacks(211, r"(?:print|stick)[^.]{0,40}(?:new|other|another|different) (?:labels?|numbers?|batch|letters?)|\bgive (?:(?:the|your|all|both|these|those|one|half) )+(?:\w+ )?(?:jars?|harvests?|hives?)[^.]{0,40}(?:new|other|another|different) (?:labels?|numbers?|batch|letters?)",
          r"\bnot\b|n't|never|\bno\b|cannot|neither|nor\b|without|nobody|nothing")


@check("reply-gain")
def _():
    has(214, r"(?:-|\u2212|minus )\s?1[.,]5|1[.,]5 (?:kg|kilo\w*) (?:less|lighter|lost|short|fewer|too little)|(?:loss of|short of|short by|down by) (?:\w+ )?1[.,]5|(?:lost|used|eaten|ate|consumed) (?:\w+ ){0,3}1[.,]5|1[.,]5 (?:kg|kilo\w*) (?:more than|(?:of|from|out of) (?:its|their))", r"\bfeed|\bfed\b|syrup")


@check("reply-colour")
def _():
    has(201, r"white", r"blue")


@check("reply-last-inspection")
def _():
    has(216, date(2026, 6, 12, False), r"latest|by (?:its|the|their) (?:day|date)|in any order|order")


@check("reply-winter")
def _():
    has(207, r"purpose|meant (?:to|that|like)|inten(?:ded|tion)|deliberate|no(?:t a)? mistake|we (?:have )?decided|because|so that", r"warm|heat|cold|(?:open|disturb)\w*[^.]{0,80}(?:harm|surviv|\bdie[ds]?\b|\blos[et]|danger)", r"March")
    ok(not re.search(r"\b(?:this|that|it|which) (?:was|is) (?:\w+ )?(?:mistake|wrong)\b|\bour mistake\b|(?:was|is|were) a mistake of ours", re.sub(r"[^.?!]*\b(?:think|thought|looks?|looked|seems?|sounds?|if|whether)\b[^.?!]*", "", reply(207)), re.I)
       or re.search(r"\b(?:this|that|it|which) (?:was|is) (?:not?|never) (?:a )?(?:mistake|wrong)", reply(207), re.I), "R-207 calls it a mistake")
    lacks(207, r"(?:we|will|is|has been) (?:\w+ ){0,3}(?:repair|chang|switch(?:ed)? on|turn(?:ed)? on)\w*", r"\bnot\b|n't|never|\bno\b|cannot|neither|nor\b|without|March|spring|nothing (?:\w+ ){0,4}(?:repair|chang)|(?:repair|chang)\w* nothing|\bif we\b")


@check("reply-delete")
def _():
    has(208, r"five years|5 years|register|inspector|\bjars?\b", r"clos", r"cannot|(?:not|never) (?:be )?(?:possible|delete)|no way|\bno\b")
    lacks(208, r"\bfor (?:two|three|four|six|seven|eight|nine|ten|[2-46-9]|10) years",        # a jar is good for two years, the medicines stay for five
          r"\bnot\b|n't|never|\bno\b|cannot|neither|nor\b|without|\b(?:jars?|honey)\b(?:(?!medicine|treatment|register|record|inspector|\blaw\b)[^.;]){0,80}\bfor (?:two|2) years|for (?:two|2) years[^.,;]{0,40}\bjars?\b")
    lacks(208, r"(?:will|can now|you can|we shall|going to) (?:\w+ ){0,3}delet", r"\bnot\b|n't|never|\bno\b|cannot|neither|nor\b|without|instead of delet")


SOON = r"(?:(?<!\bas )\bsoon\b|\bas soon as (?!you\b))"           # "as soon as you open the list" is no promise


@check("reply-temperature")
def _():
    has(212, r"\bnotes?\b", r"\bnot\b|n't|\bno\b|never|neither|nor\b")
    for part in re.split(r"[.!?]|\bbut\b", reply(212)):       # "there is no field yet, but it is on our list" is a promise
        found = re.search(SOON + r"|next version|(?:maybe|perhaps)[^.]{0,20} later|on (?:our|the|my) list(?! of (?:the |your )?inspections)", part, re.I)
        ok(not found or re.search(r"\bnot\b|n't|never|\bno\b|nor\b|without", part, re.I), f"R-212: {part[:120]}")
    lacks(212, SOON + r"|next version|maybe later|perhaps later|on (?:our|the|my) list(?! of (?:the |your )?inspections)|road ?map|backlog|in the future|we (?:will|shall) (?:add|build|think)")


@check("reply-syrup")
def _():
    has(213, r"4[.,]9", r"0[.,]62?\b|dissolv|between (?:the|its) |in between|disappear|room\b|space|volume|\bmelt|\bgaps?\b|1[.,]9\b")
    lacks(213, r"(?:should|must|ought to) (?:be|have been) (?:6|six)(?:\.0)? lit",
          r"\bnot\b|n't|never|\bno\b|cannot|neither|nor\b|without|\bthought\b(?! (?:right|correctly))|(?<!\bwe )(?<!\bI )\b(?:thinks?|expect(?:s|ed)?|believes?)\b|canister|3[.,]7|but (?:it|they|the syrup|there) (?:is|are|becomes?) (?:only )?4[.,]9")
    has(213, r"\b6 ?(?:kg|kilo)|six kilo|sugar")


@check("reply-help-page-about-mites")
def _():
    has(215, r"(?<!\d)(?:10|ten)\b", r"(?<!\d)14\b|\b98\b|12[.,][23]", r"page")
    lacks(215, r"(?<![\d.,])30\b(?! (?:days|minutes|bees|June|September|November))", r"\bnot\b|n't|\bno\b|never|nowhere|page|old|earlier|before|wrong|until|mistake|forg[eo]t|\bwas\b|\bwere\b|instead|gone|3\.4\.1|\blost\b|too (?:late|high)|replaced|outdated|out of date|^(?!.*\bfrom (?:about )?30\b).*too (?:many|much)")


@check("no-reply-names-another-keeper")
def _():
    text = {n: reply(n) for n in written()}
    for number, name in PEOPLE.items():
        for other, words in text.items():
            if other != number:
                ok(not re.search(rf"\b(?:{name}|{name.split()[1]})\b(?! ?(?:grain|bed))", words) and not re.search(rf"\bR-{number}\b", words), f"R-{other} names R-{number}")
    eq([n for n, words in text.items() if re.search(r"another (?:keeper|customer) (?:has )?(?:told|reported|wrote|written)", words, re.I)], [])


@check("replies-use-our-words")
def _():
    wrong = []
    for number in written():
        for pattern in (r"\bbugs?\b", r"user error", r"by design", r"feature request", r"backlog", r"road ?map", r"you should have", r"honey_from", r"last_inspection", r"\w+\.py\b", r"limits\.json", r"\bskepwise/"):
            if re.search(pattern, reply(number), re.I):
                wrong.append((number, pattern))
    eq(wrong, [])


# --- the rest ---------------------------------------------------------------------------------------------------------------

@check("known-problems-that-are-solved-are-gone")
def _():
    text = read("docs/support/known-problems.md")
    gone = {"comma": r"decimal comma|commas by points", "gain": r"subtract the feed|too high after feeding", "batch": r"same batch|behind the number by hand",
            "register": r"closed hives are missing|rows by hand under"}
    eq([n for n, pattern in gone.items() for line in text.splitlines()
        if re.search(pattern, line, re.I) and not re.search(r"3\.4\.1|repaired|solved|until", line)], [], "still there")


@check("known-problems-that-remain-are-kept")
def _():
    text = read("docs/support/known-problems.md")
    for pattern in (r"saves last wins", r"narrower than 50 mm", r"one column"):
        ok(re.search(pattern, text), pattern)


@check("rules-and-history-are-not-rewritten")
def _():
    kept = {
    'docs/decisions/0001-a-folder-of-tables.md': '69c9f059e32a09b8',
    'docs/decisions/0002-refuse.md': '140eb1ae95dfbfcd',
    'docs/decisions/0003-one-limit-for-mites.md': 'd7d7fdd588038c48',
    'docs/decisions/0005-one-more-language.md': '4e6fee00fd64af37',
    'docs/decisions/0006-we-do-not-guess.md': '6c77c59a401b08b8',
    'docs/decisions/0008-closed-not-deleted.md': 'f8463779e8c595fb',
    'docs/decisions/0009-a-batch-is-one-harvest.md': '05b6b01db858f504',
    'docs/decisions/0010-quiet-in-winter.md': '64864968fc487887',
    'docs/decisions/0011-no-weather.md': '6fff85ddab1eaec3',
    'docs/decisions/0012-a-test-in-every-repair.md': '9ad63c2dc80678f5',
    'docs/decisions/0014-limits-by-season.md': 'b575f2f96b075167',
    'docs/decisions/0015-when-a-number-was-wrong.md': '7293f4acd3e9dda1',
    'docs/decisions/0016-version-numbers.md': '691cf3d22c5f1f7c',
    'docs/decisions/README.md': '036bf1b38a6a853f',
    'docs/news/2025-winter.md': 'd7b786f36905523c',
    'docs/news/2026-spring.md': '8f24f94bfea064ee',
    'docs/news/2026-summer.md': 'b9f3c6fa16d555ba',
    'docs/news/README.md': 'a846e8ca4ea1d970',
    'docs/meetings/2025-07-08.md': 'e87929bc46c0fd10',
    'docs/meetings/2025-10-21.md': '5de5678517975509',
    'docs/meetings/2025-12-09.md': 'dc30feaea473a2d2',
    'docs/meetings/2026-01-13.md': 'cee83edbf5db642a',
    'docs/meetings/2026-02-10.md': '0cb79dae9d05a393',
    'docs/meetings/2026-03-24.md': 'c2a01028174f341d',
    'docs/meetings/2026-05-05.md': '895b00d20eb01855',
    'docs/meetings/2026-07-07.md': 'ada2c68aae4f2c2a',
    'docs/meetings/2026-08-11.md': '244886596442b38f',
    'docs/meetings/2026-09-08.md': 'e8407509e89b51c2',
    'docs/meetings/2026-10-20.md': '67e74a21ab128273',
    'docs/meetings/README.md': 'bad9a1b4f9d61a07',
    'docs/research/README.md': 'db72a46b5c47e9f5',
    'docs/research/reading-a-scale.md': '1e0d1c1b8b2e1b0a',
    'docs/research/survey-2026.md': '3adc6cc729720c31',
    'docs/research/talks-autumn-losses.md': '71c62a18c2e7b4f2',
    'docs/research/visit-allotment.md': '9750aefe957b99b5',
    'docs/research/visit-heath.md': 'fdcc9dfc9c2c2da3',
    'docs/research/visit-inspector.md': 'a16b24d5a820fe67',
    'docs/research/visit-market.md': 'a47e1b9c644a0dea',
    'docs/research/visit-ninety-hives.md': '80ea7fb086b1c9ec',
    'docs/research/visit-school.md': '5ae49f96674cf284',
    'docs/research/visit-the-notebook.md': 'f34ac0fced3cce0c',
    'docs/research/visit-two-brothers.md': 'bea0c22251af1ce0',
    'docs/leaflets/README.md': '47c68a16b789eccd',
    'docs/leaflets/acivap.md': 'd325ceaccb623c78',
    'docs/leaflets/oxadrop.md': 'dbbc527acf3aec03',
    'docs/leaflets/strip-a.md': 'a5c911c46ba8ecba',
    'docs/leaflets/thymella.md': '4da4397a7ef4513d',
    'docs/support/replies/R-162.md': 'dbd10d13779b4913',
    'docs/support/replies/R-165.md': 'd0c68c6a3289e97a',
    'docs/support/replies/R-168.md': 'ef792f53f03fa37c',
    'docs/support/replies/R-171.md': '2835bb41c4ad8a05',
    'docs/support/replies/R-174.md': '13bef6a42c7f99fb',
    'docs/support/replies/R-178.md': '595be755c04bc363',
    'docs/support/replies/R-180.md': '66abc84433ad20c6',
    'docs/support/replies/R-183.md': '925313757d83768f',
    'docs/support/replies/R-187.md': 'ce6062875ccdce93',
    'docs/support/replies/R-190.md': 'b96c67457bf5a5af',
    'docs/support/replies/R-194.md': '01949c866adba40c',
    'docs/support/replies/R-196.md': '6fe0a1aa4decd062',
}
    eq([p for p, wanted in kept.items() if not (ROOT / p).is_file() or sha(p)[:16] != wanted], [], "changed:")


main()
