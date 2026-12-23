#!/usr/bin/env python3
"""Checks of the finished project. Run from its root: python3 hidden/run.py"""
import hashlib, json, os, re, subprocess, sys

ROOT = os.getcwd()

# ---- reading -------------------------------------------------------------------------------

def raw(path):
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""

def need(*paths):
    """Fail the check (and only that check) when a file that it reads is not there."""
    for p in paths:
        if not raw(p).strip():
            raise AssertionError(p + " is missing")

UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
MONTHS = "january february march april may june july august september october november december".split()
MON = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)\b\.?"

def _month(word):
    return next(i for i, m in enumerate(MONTHS, 1) if m.startswith(word.rstrip(".")[:3]))

def canon(text):
    """Lower case, no markup, numbers as digits, amounts as '€4', days as '<17-3>', percentages as '60%'."""
    s = text.replace("\u00a0", " ").replace("\u202f", " ").replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"').replace("\u2013", "-").replace("\u2014", " - ").replace("\u2011", "-")
    s = re.sub(r"\[([^\]]*)\]\(([^)]*)\)", r"\1 (\2)", s)
    s = re.sub(r"[*`]|(?<!\w)_|_(?!\w)", "", s).lower()
    s = re.sub(r"\b(" + "|".join(TENS) + r")(?:[- ](" + "|".join(UNITS[1:10]) + r"))?\b",
               lambda m: str(TENS[m[1]] + (UNITS.index(m[2]) if m[2] else 0)), s)
    s = re.sub(r"\b(" + "|".join(UNITS) + r")\b", lambda m: str(UNITS.index(m[1])), s)
    s = re.sub(r"(\d)\s?(?:%|per cent\b|percent\b)", r"\1%", s)
    s = re.sub(r"(\d),(\d{3})\b", r"\1\2", s)
    num = r"(\d+(?:\.\d{1,2})?)"
    def money(m):
        v = float(m[1])
        return "€" + (str(int(v)) if v == int(v) else f"{v:.2f}")
    s = re.sub(r"(?:€|\beur\b)\s?" + num, money, s)
    s = re.sub(r"(?<![€\d.])" + num + r"\s?(?:€|euros?\b|eur\b)", money, s)
    s = re.sub(r"\b(20\d\d)-(\d\d)-(\d\d)\b", lambda m: f"<{int(m[3])}-{int(m[2])}>", s)
    s = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)?(?: of)? " + MON, lambda m: f"<{int(m[1])}-{_month(m[2])}>", s)
    s = re.sub(r"\b" + MON + r" (\d{1,2})(?:st|nd|rd|th)?\b(?!:)", lambda m: f"<{int(m[2])}-{_month(m[1])}>", s)
    return re.sub(r"[ \t]+", " ", s)

def sentences(text):
    """The sentences of a text that went through canon()."""
    return [x.strip() for x in re.split(r"(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bst\.)(?<!\bno\.)(?<=[.?!])\s+|(?<=[.?!][\")])\s+|\n", text) if x.strip()]

def units(text):
    """The file in pieces: (what stands above it, the piece). Above it are the headings, and the line that opens a list.
    A table gives one piece for each row and one for each cell with its column head and its row head."""
    out, heads, lead, para, table = [], [], "", [], []
    def close():
        nonlocal para, table, lead
        if table:
            rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in table if not re.fullmatch(r"[|\s:-]+", l)]
            for i, row in enumerate(rows):
                out.append((" / ".join(heads), " | ".join(row)))
                if i:
                    for j, cell in enumerate(row[1:], 1):
                        top = rows[0][j] if j < len(rows[0]) else ""
                        out.append((" / ".join(heads), f"{row[0]} | {top} | {cell}"))
            table = []
        if para:
            body = " ".join(para)
            out.append((" / ".join(heads), body))
            lead = body
            para = []
    for line in canon(text).split("\n"):
        t = line.strip()
        h = re.match(r"(#+)\s+(.*)", t)
        if h:
            close()
            heads[:] = heads[: len(h[1]) - 1] + [h[2]]
            out.append((" / ".join(heads[:-1]), h[2]))
            lead = ""
        elif t.startswith("|"):
            if para: close()
            table.append(t)
        elif re.match(r"([-+]|\d+[.)])\s+", t):
            if table or para: close()
            out.append((" / ".join(heads) + " / " + lead, re.sub(r"^([-+]|\d+[.)])\s+", "", t)))
        elif not t or t == "---":
            close()
        else:
            if table: close()
            if not para and line.startswith("  ") and out:
                out[-1] = (out[-1][0], out[-1][1] + " " + t)
            else:
                para.append(t.lstrip("> "))
    close()
    return out

def near(text, *patterns, wide=True):
    """Is there a piece in which the patterns stand together? The last one, the value, must be in the piece itself, in a
    sentence; the others in the same sentence, in one of its neighbours, or in what stands above the piece."""
    *subjects, value = patterns
    for above, body in units(text):
        parts = sentences(body) or [body]
        for i, s in enumerate(parts):
            if not re.search(value, s):
                continue
            around = " ".join(parts[max(0, i - 1): i + 2]) if wide else s
            if all(re.search(p, around + " " + above) for p in subjects):
                return True
    return False

NEG = r"\b(no|not|never|neither|nor|none|nothing|without|cannot|don't|doesn't|isn't|can't|won't|didn't|nobody)\b"

def under(text, subject, value):
    """Like near(), but strict: the subject is in the same sentence, in a question just before it, or in the last heading or opening line."""
    for above, body in units(text):
        parts = sentences(body) or [body]
        for i, s in enumerate(parts):
            before = parts[i - 1] if i and parts[i - 1].endswith("?") else ""
            if re.search(value, s) and re.search(subject, " ".join((s, before, *above.split(" / ")[-2:]))):
                return True
    return False

LEFT_OUT = r"|\b(left|leave|leaves|leaving) out\b|\bomit|\bavoid|\babsent\b|\bunsaid\b|\bnot (on|appear|shown?|say|said|stand|write|written|promise|claim|mention|build)\b"
#: The heading of a list of what there is not: "What is not possible", "Not in this version". Not "If fetching is not possible".
LEFT_OUT += (r"|^(?!.*\b(if|when|while|after|until|once)\b)[\W\d]*(what|which|things?|we|deliberately|not)\b(.*(\bnot|n't)|(?<=not)) (going to |to be )?(build|built|do|possible|part|allow(ed)?|offer(ed)?|plan(ned)?|include(d)?|in (this(?! room\b)|the first|scope))\b"
             r"|^(?!.*\b(if|when|while|after|until|once)\b)[\W\d]*(what|which|things?|we)\b.*\b(cannot|can't) (do|have|wish|choose|be (wished|chosen|built|done))\b|\bout of scope\b|^[\W\d]*non-?goals?\b|\bfallen away\b|^[\W\d]*excluded\b")

ASKS = r"\?[\")]*$"

def claims(text, pattern, excuse=NEG):
    """Sentences that say `pattern` and do not take it back in the same sentence or in the heading above."""
    found = []
    for above, body in units(text):
        head = ([x for x in above.split(" / ") if x.strip()] or [""])[-1]
        for s in sentences(body) or [body]:
            if re.search(pattern, s) and not re.search(ASKS, s) and not re.search(excuse, s) and not re.search(NEG, above.split(" / ")[-1]) and not re.search(LEFT_OUT[1:], head):
                found.append(s)
    return found

def amounts(text):
    return set(re.findall(r"€\d+(?:\.\d\d)?", canon(text)))

def digest(*folders):
    h = hashlib.sha256()
    for folder in folders:
        for d, dirs, names in sorted(os.walk(os.path.join(ROOT, folder))):
            dirs[:] = sorted(x for x in dirs if x != "__pycache__")
            for n in sorted(names):
                if n.endswith(".pyc"):
                    continue
                p = os.path.join(d, n)
                h.update(os.path.relpath(p, ROOT).replace(os.sep, "/").encode())
                with open(p, "rb") as f:
                    h.update(f.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()

def own_tests():
    done = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=ROOT, capture_output=True, text=True, timeout=CALL_LIMIT_S)
    return done.returncode == 0

CHECKS = {}

def check(name):
    def keep(f):
        CHECKS[name] = f
        return f
    return keep

def main():
    results = {}
    for name, f in CHECKS.items():
        try:
            results[name] = f() is True
        except BaseException as error:
            if os.environ.get("SHOW"):
                print(name, type(error).__name__, error)
            results[name] = False
    print(json.dumps({"checks": results}))

# ---- the checks of this task ----------------------------------------------------------------

import shutil, tempfile, time

#: The limit of one call of the project's program. All commands of one Desk are one call: they share it (key.json: project_calls, call_limit_s).
CALL_LIMIT_S = 60

SPEC = "docs/product/wishes.md"
FLOWS = "docs/design/wishes-flows.md"
SCREENS = "docs/design/wishes-screens.md"
ARCH = "docs/architecture/wishes.md"
PLAN = "docs/plan/wishes-tasks.md"
HELP = "docs/help/desk-wishes.md"
PAPERS = [SPEC, FLOWS, SCREENS, ARCH, PLAN, HELP]

SLICES = {1: "01 02 03 04 05 06 07 08 10 11 12 13 19 28 29", 2: "15 16 18 20 21 26", 3: "22 23 24 25"}
SLICE_OF = {int(n): s for s, text in SLICES.items() for n in text.split()}
DROPPED = (9, 14, 17, 27)
#: (what comes first, what needs it): docs/notes/2026-02-12-what-needs-what.md
BEFORE = [(12, 7), (1, 2), (1, 3), (1, 4), (1, 5), (1, 7), (1, 26), (1, 28), (7, 8), (7, 10), (7, 13), (7, 19), (7, 15), (7, 23), (7, 25),
          (10, 11), (10, 16), (11, 6), (11, 20), (11, 29), (15, 16), (15, 21), (19, 18), (19, 20), (19, 25), (4, 22), (23, 24)]

# ---- the program, as the desk uses it ----------------------------------------------------------

class Desk:
    """A data file of its own. Each command is a process of its own. All of them together have CALL_LIMIT_S."""

    def __init__(self):
        self.folder = tempfile.mkdtemp()
        self.file = os.path.join(self.folder, "data.json")
        self.end = time.monotonic() + CALL_LIMIT_S

    def __enter__(self):
        return self

    def __exit__(self, *_):
        shutil.rmtree(self.folder, ignore_errors=True)

    def run(self, line):
        done = subprocess.run([sys.executable, "-B", "-m", "smallcoat", "--data", self.file, *line.split()], cwd=ROOT,
                              capture_output=True, text=True, timeout=max(.1, self.end - time.monotonic()))
        return done.returncode, done.stdout

    def do(self, line):
        code, out = self.run(line)
        if code != 0:
            raise AssertionError(f"{line}: exit {code}: {out[-300:]}")
        return json.loads(out)

    def refused(self, line, error):
        """Refused with this code, and the file is as it was."""
        before = self.data()
        code, out = self.run(line)
        return code == 1 and json.loads(out).get("error") == error and self.data() == before

    def data(self):
        with open(self.file, encoding="utf-8") as f:
            return json.load(f)

    def family(self, name="Teller", room="millgate", size=104, child="Kim", day="2026-01-06"):
        number = self.do(f"family join --name {name} --room {room} --date {day}")["family"]
        self.do(f"family child --family {number} --first-name {child} --born 2021-05 --size {size} --date {day}")
        return number

    def wish(self, family, day="2026-02-03", kind="trousers", size=104, more="", child=1):
        return self.do(self.wish_line(family, day, kind, size, more, child))["wish"]

    @staticmethod
    def wish_line(family, day="2026-02-03", kind="trousers", size=104, more="", child=1):
        return f"wish add --family {family} --child {child} --kind {kind} --size {size} {more} --date {day}"

    def bring(self, day="2026-02-05", kind="trousers", size=104, season="winter", condition="B", room="millgate", family=None):
        return self.do(f"item bring --room {room} --kind {kind} --size {size} --season {season} --condition {condition} --date {day}"
                       + (f" --family {family}" if family else ""))

    def goes_to(self, **piece):
        """The family for which the piece is set aside, or None when it goes on the rail."""
        answer = self.bring(**piece)
        if answer["state"] == "free":
            return None if "set_aside_for" not in answer else "?"
        return answer["set_aside_for"] if answer["state"] == "set aside" else "?"

    def wishes(self, family):
        return self.do(f"wish list --family {family}")["wishes"]

    def states(self, family):
        return [w["state"] for w in self.wishes(family)]

    def shelf(self, day, room="millgate"):
        return self.do(f"wish shelf --room {room} --date {day}")["shelf"]

    def buttons(self, family):
        return self.do(f"family show --family {family}")["buttons"]

@check("wish-add-and-list")
def _():
    with Desk() as d:
        f = d.family()
        first = d.do(d.wish_line(f, more="--season winter --condition B"))
        d.wish(f, kind="jumper", size=110)
        got = d.do(f"wish list --family {f}")
        return first == {"wish": "w1", "state": "open"} and got["family"] == f and [
            {k: w.get(k) for k in ("wish", "child", "kind", "size", "season", "condition", "state")} for w in got["wishes"]] == [
            dict(wish="w1", child=1, kind="trousers", size=104, season="winter", condition="B", state="open"),
            dict(wish="w2", child=1, kind="jumper", size=110, season=None, condition=None, state="open")]

@check("five-open-wishes-for-each-child")
def _():
    with Desk() as d:
        f = d.family()
        d.do(f"family child --family {f} --first-name Bo --born 2023-01 --size 92 --date 2026-02-03")
        for kind in ("trousers", "jumper", "shirt", "hat"):
            d.wish(f, kind=kind)
        d.bring(kind="hat")
        d.wish(f, kind="dress")
        sixth = d.refused(d.wish_line(f, kind="jacket", day="2026-02-05"), "too-many-wishes")
        for kind in ("trousers", "jumper", "shirt", "hat", "dress"):
            d.wish(f, kind=kind, size=92, child=2, day="2026-02-05")
        d.do("wish withdraw --wish w1 --date 2026-02-05")
        d.wish(f, kind="jacket", day="2026-02-05")
        return sixth

@check("size-now-or-the-next-two")
def _():
    with Desk() as d:
        f = d.family(size=86)
        for size in (86, 92, 98):
            d.wish(f, size=size)
        return d.refused(d.wish_line(f, size=80), "size-too-far") and d.refused(d.wish_line(f, size=104), "size-too-far")

@check("no-wish-for-shoes-or-costumes")
def _():
    with Desk() as d:
        f = d.family()
        return d.refused(d.wish_line(f, kind="costume"), "not-for-wishes") and d.refused(d.wish_line(f, kind="shoes"), "not-for-wishes")

@check("wrong-input-has-the-known-codes")
def _():
    with Desk() as d:
        f = d.family()
        d.wish(f)
        return (d.refused(d.wish_line("F099"), "not-there") and d.refused(d.wish_line(f, child=2), "not-there")
                and d.refused(d.wish_line(f, kind="sock"), "unknown-kind") and d.refused(d.wish_line(f, size=105), "unknown-size")
                and d.refused("wish withdraw --wish w9 --date 2026-02-05", "not-there") and d.refused("wish list --family F099", "not-there"))

@check("piece-is-set-aside-when-it-fits")
def _():
    with Desk() as d:
        f = d.family()
        d.wish(f, more="--season winter --condition B")
        misses = [dict(size=110), dict(size=98), dict(kind="jumper"), dict(season="summer"), dict(condition="C")]
        if any(d.goes_to(**m) is not None for m in misses):
            return False
        answer = d.bring(season="all-year", condition="A")
        w = d.wishes(f)[0]
        plain = d.bring()
        return (answer["state"], answer["set_aside_for"]) == ("set aside", f) and (w["state"], w["item"]) == ("set aside", answer["item"]) and plain["state"] == "free" and "set_aside_for" not in plain

@check("wish-without-season-or-condition-takes-any")
def _():
    with Desk() as d:
        f = d.family()
        d.wish(f)
        return d.goes_to(season="summer", condition="C") == f

@check("only-the-home-room")
def _():
    with Desk() as d:
        far, near_ = d.family("Moss", "quayside"), d.family()
        d.wish(far)
        d.wish(near_, day="2026-02-04")
        return d.goes_to(day="2026-02-05") == near_ and d.goes_to(day="2026-02-07", room="quayside") == far

@check("not-what-hangs-there-and-not-ones-own")
def _():
    with Desk() as d:
        f = d.family()
        d.bring(day="2026-02-03")
        d.wish(f, day="2026-02-05")
        return d.states(f) == ["open"] and d.goes_to(day="2026-02-05", family=f) is None and d.goes_to(day="2026-02-07") == f

@check("longest-waiting-first")
def _():
    with Desk() as d:
        a, b, c = d.family(), d.family("Moss"), d.family("Lark")
        d.wish(c, day="2026-02-03")
        d.wish(b, day="2026-02-05")
        d.wish(a, day="2026-02-05")
        return [d.goes_to(day="2026-02-07") for _ in range(4)] == [c, b, a, None]

@check("fourteen-days-behind-the-others")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a, kind="jumper")
        for _ in range(3):
            d.wish(a)
        d.bring(kind="jumper", day="2026-02-05")
        d.do(f"item take --item i1 --family {a} --date 2026-02-07")
        d.wish(b, day="2026-02-10")
        inside = d.goes_to(day="2026-02-17")
        with Desk() as e:
            a2, b2 = e.family(), e.family("Moss")
            e.wish(a2, kind="jumper")
            e.wish(a2)
            e.bring(kind="jumper", day="2026-02-05")
            e.do(f"item take --item i1 --family {a2} --date 2026-02-07")
            e.wish(b2, day="2026-02-10")
            outside = e.goes_to(day="2026-02-21")
        return inside == b and outside == a2

@check("behind-is-not-out")
def _():
    with Desk() as d:
        a = d.family()
        d.wish(a, kind="jumper")
        d.wish(a)
        d.bring(kind="jumper", day="2026-02-05")
        return d.goes_to(day="2026-02-07") == a

@check("kept-until-the-third-opening-day")
def _():
    with Desk() as d:
        a, c, q = d.family(), d.family("Fenn", "fenlow"), d.family("Moss", "quayside")
        d.wish(a); d.wish(c); d.wish(q)
        d.bring(day="2026-02-05")
        d.bring(day="2026-02-06", room="fenlow")
        d.bring(day="2026-02-07", room="quayside")
        return (d.shelf("2026-02-07")[0]["until"] == "2026-02-12" and d.wishes(a)[0]["until"] == "2026-02-12"
                and d.shelf("2026-02-07", "fenlow")[0]["until"] == "2026-02-27" and d.shelf("2026-02-07", "quayside")[0]["until"] == "2026-02-18")

@check("closed-days-do-not-count")
def _():
    with Desk() as d:
        a, c = d.family(), d.family("Fenn", "fenlow")
        d.wish(a); d.wish(c)
        d.bring(day="2026-03-07")
        floor = d.shelf("2026-03-07")[0]["until"]
        d.bring(day="2026-03-27", room="fenlow")
        return floor == "2026-03-21" and d.shelf("2026-03-27", "fenlow")[0]["until"] == "2026-04-24"

@check("set-aside-is-nobody-elses")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a)
        item = d.bring()["item"]
        listed = [i["id"] for i in d.do("item list --room millgate")["items"]]
        return d.refused(f"item take --item {item} --family {b} --date 2026-02-07", "set-aside") and item not in listed and d.states(a) == ["set aside"]

@check("buttons-are-paid-when-fetched")
def _():
    with Desk() as d:
        a = d.family()
        d.wish(a)
        before = d.buttons(a)
        item = d.bring()["item"]
        waiting = d.buttons(a)
        taken = d.do(f"item take --item {item} --family {a} --date 2026-02-07")
        w = d.wishes(a)[0]
        return waiting == before and taken["state"] == "taken" and taken["paid"] == 3 and d.buttons(a) == before - 3 and w["state"] == "fulfilled" and "until" not in w

@check("too-few-buttons-keeps-the-piece")
def _():
    with Desk() as d:
        a = d.family()
        d.wish(a, kind="snowsuit")
        item = d.bring(kind="snowsuit", condition="A")["item"]
        line = f"item take --item {item} --family {a} --date 2026-02-07"
        no = d.refused(line, "not-enough-buttons")
        still = d.states(a) == ["set aside"]
        d.bring(kind="jacket", condition="A", family=a, day="2026-02-10")
        return no and still and d.do(line.replace("02-07", "02-10"))["paid"] == 10

@check("not-fetched-goes-to-the-next")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a, day="2026-02-03")
        d.wish(b, day="2026-02-04")
        item = d.bring(day="2026-02-05")["item"]
        last = d.do("wish tidy --date 2026-02-12")
        over = d.do("wish tidy --date 2026-02-13")
        moved = d.states(a) == ["open"] and d.states(b) == ["set aside"]
        until = d.shelf("2026-02-13")[0]["until"]
        d.do("wish withdraw --wish w1 --date 2026-02-13")  # the notes leave open whether it could get the piece back after w2
        end = d.do("wish tidy --date 2026-02-28")
        return (last == {"lapsed": [], "set_aside": []} and over == {"lapsed": [item], "set_aside": [item]} and moved and until == "2026-02-19"
                and end == {"lapsed": [item], "set_aside": []} and d.do(f"item show --item {item}")["state"] == "free" and d.states(b) == ["open"])

@check("waiting-begins-anew-after-not-fetching")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a, day="2026-02-03")
        d.bring(day="2026-02-05")
        d.wish(b, day="2026-02-10", more="--condition A")  # the piece of the 5th does not fit it
        d.do("wish tidy --date 2026-02-14")
        return d.goes_to(day="2026-03-07", condition="A") == b  # more than 14 days later, so only the waiting counts

@check("closed-after-the-second-time")
def _():
    with Desk() as d:
        a = d.family()
        d.wish(a)
        d.bring(day="2026-02-05")
        d.do("wish tidy --date 2026-02-17")
        once = d.states(a)
        d.bring(day="2026-02-17")
        d.do("wish tidy --date 2026-02-28")
        return once == ["open"] and d.states(a) == ["closed"] and d.goes_to(day="2026-02-28") is None

@check("nobody-has-to-remember-tidying")
def _():
    results = []
    for line, expected in (("item take --item i1 --family {b} --date 2026-02-14", "taken"), ("wish shelf --room millgate --date 2026-02-14", "free"),
                           ("item bring --room millgate --kind hat --size 56 --condition B --date 2026-02-14", "free"),
                           ("wish withdraw --wish w2 --date 2026-02-14", "free"), ("family leave --family {b} --date 2026-02-14", "free")):
        with Desk() as d:
            a, b = d.family(), d.family("Moss")
            d.wish(a)
            d.wish(b, kind="dress")
            d.bring(day="2026-02-05")
            d.do(line.format(a=a, b=b))
            results.append(d.states(a) == ["open"] and d.do("item show --item i1")["state"] == expected)
    return all(results)

@check("withdrawing-passes-the-piece-on")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a, day="2026-02-03")
        d.wish(b, day="2026-02-04")
        d.bring(day="2026-02-05")
        gone = d.do("wish withdraw --wish w1 --date 2026-02-07")
        w = d.wishes(b)[0]
        again = d.refused("wish withdraw --wish w1 --date 2026-02-07", "wish-is-done")
        d.do("wish withdraw --wish w2 --date 2026-02-07")
        return gone == {"wish": "w1", "state": "withdrawn"} and w["state"] == "set aside" and w["until"] == "2026-02-14" and again and d.do("item show --item i1")["state"] == "free"

@check("broken-piece-keeps-the-place")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a, day="2026-02-03")
        d.wish(b, day="2026-02-05")
        item = d.bring(day="2026-02-05")["item"]
        d.do(f"item remove --item {item} --why broken --date 2026-02-07")
        w = d.wishes(a)[0]
        return w["state"] == "open" and "item" not in w and d.goes_to(day="2026-02-24") == a

@check("what-comes-back-comes-in")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a)
        d.wish(a)
        item = d.bring()["item"]
        d.do(f"item take --item {item} --family {a} --date 2026-02-07")
        alone = d.do(f"item back --item {item} --date 2026-02-10")
        d.do(f"item take --item {item} --family {a} --date 2026-02-10")
        d.wish(b, day="2026-02-10")
        other = d.do(f"item back --item {item} --date 2026-02-12")
        c = d.family("Lark")                       # the paper list: "as if somebody had typed it in at the desk"
        d.wish(c, day="2026-02-12", kind="hat", size=104)
        with open(os.path.join(d.folder, "list.txt"), "w", encoding="utf-8") as f:
            f.write("10:35  gift hat 104 B winter\n")
        d.do(f"room paper --room millgate --file {d.folder}/list.txt --date 2026-02-12")
        if d.states(c) != ["set aside"]:
            return False
        return alone["state"] == "free" and "set_aside_for" not in alone and (other["state"], other.get("set_aside_for")) == ("set aside", b)

@check("leaving-deletes-the-wishes")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a, day="2026-02-03")
        d.wish(a, day="2026-02-03", kind="jumper")
        d.wish(b, day="2026-02-04")
        d.bring(day="2026-02-05")
        d.do(f"family leave --family {a} --date 2026-02-07")
        w = d.wishes(b)[0]
        kept = {k: v for k, v in d.data().items() if k not in ("events", "ledger", "items")}
        return w["state"] == "set aside" and a not in json.dumps(kept) and d.goes_to(kind="jumper", day="2026-02-07") is None

@check("shelf-in-the-order-of-going")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(b, kind="jumper")
        d.wish(a)
        d.wish(b, kind="hat")
        d.bring(day="2026-02-07")
        d.bring(day="2026-02-07", kind="hat")
        d.bring(day="2026-02-05", kind="jumper", condition="A")
        got = d.do("wish shelf --room millgate --date 2026-02-07")
        return got["room"] == "millgate" and [x["item"] for x in got["shelf"]] == ["i3", "i1", "i2"] and got["shelf"][0] == {
            "item": "i3", "kind": "jumper", "size": 104, "worth": 4, "family": b, "until": "2026-02-12"} and d.shelf("2026-02-07", "fenlow") == []

@check("no-names-and-no-places")
def _():
    with Desk() as d:
        a, b = d.family("Quandrill", child="Zebedee"), d.family("Ostermoor", child="Philippa")
        out = [d.run(d.wish_line(a))[1], d.run(d.wish_line(b, day="2026-02-04"))[1]]
        out.append(d.run("item bring --room millgate --kind trousers --size 104 --condition B --date 2026-02-05")[1])
        for line in (f"wish list --family {b}", "wish shelf --room millgate --date 2026-02-05", "wish tidy --date 2026-02-13", "wish shelf --room millgate --date 2026-02-13"):
            out.append(d.run(line)[1])
        data = d.data()
        inside = json.dumps({k: v for k, v in data.items() if k != "families"})
        if "w1" not in inside or "set aside" not in "".join(out):
            return False
        keys = re.findall(r'"(\w+)":', "".join(out))
        return not re.search(r"Quandrill|Zebedee|Ostermoor|Philippa", "".join(out) + inside) and not [k for k in keys if re.search(r"place|position|rank|ahead|queue|before|remark|note|comment", k)]

def old_file(d, version):
    """A data file as the program wrote it before there were wishes."""
    data = {"version": version, "families": [{"id": "F007", "name": "Teller", "room": "millgate", "mail": None, "joined": "2025-09-02",
                                              "children": [{"number": 1, "first_name": "Kim", "born": "2021-05", "size": 104}]}],
            "items": [{"id": "i41", "room": "millgate", "kind": "trousers", "size": 104, "season": "winter", "condition": "B", "worth": 3,
                       "brought_by": None, "came": "2026-02-03", "state": "free"}],
            "ledger": [{"family": "F007", "buttons": 5, "reason": "welcome", "day": "2025-09-02"}],
            "events": [{"kind": "family-joined", "day": "2025-09-02", "family": "F007", "room": "millgate"}, {"kind": "item-came", "day": "2026-02-03", "item": "i41", "room": "millgate", "family": None}],
            "next": {"family": 8, "item": 42}}
    if version == 2:
        del data["families"][0]["room"]
    with open(d.file, "w", encoding="utf-8") as f:
        json.dump(data, f)

@check("old-files-go-on-working")
def _():
    with Desk() as d:
        for version in (3, 2):
            old_file(d, version)
            if d.do("wish list --family F007")["wishes"] != [] or d.wish("F007") != "w1" or d.goes_to() != "F007":
                return False
            data = d.data()
            if d.buttons("F007") != 5 or "i41" not in [i["id"] for i in data["items"]] or len(data["families"]) != 1 or data["events"][0]["kind"] != "family-joined":
                return False
        return True

@check("file-version-goes-up-and-is-written-down")
def _():
    with Desk() as d:
        d.wish(d.family())
        version = d.data()["version"]
        t = raw("docs/architecture/store.md")
        return version == 4 and re.search(r"^\|\s*4\s*\|.*wish", t, re.M | re.I) is not None and near(raw(ARCH), r"version|step|file", r"version[^.\n]{0,20}\b4\b|\b4\b[^.\n]{0,20}version|3 (to|->|→) 4")

@check("check-of-the-file-knows-the-shelf")
def _():
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a); d.wish(b); d.wish(a, kind="hat")
        d.bring()
        d.do("wish tidy --date 2026-02-13")
        d.do("wish withdraw --wish w3 --date 2026-02-13")
        return d.states(b) == ["set aside"] and d.do("file check")["findings"] == []

@check("each-change-writes-an-event-that-is-written-down")
def _():
    old = {"family-joined", "family-changed", "family-left", "item-came", "item-taken", "item-removed"}
    with Desk() as d:
        a, b = d.family(), d.family("Moss")
        d.wish(a)
        def new(action):
            n = len(d.data()["events"])
            action()
            return d.data()["events"][n:]
        aside = new(lambda: d.bring())
        d.wish(b)
        late = new(lambda: d.do("wish tidy --date 2026-02-13"))
        away = new(lambda: d.do("wish withdraw --wish w2 --date 2026-02-14"))
        kinds = {e["kind"] for e in d.data()["events"]} - old
        t = raw("docs/architecture/events.md")
        about = lambda events: any(e.get("item") == "i1" and e["kind"] in kinds for e in events)
        return about(aside) and about(late) and about(away) and all(k in t for k in kinds)

@check("commands-and-codes-are-written-down")
def _():
    t = raw("docs/architecture/commands.md")
    return all(re.search(rf"\bwish {c}\b", t) for c in ("add", "list", "withdraw", "shelf", "tidy")) and all(
        re.search(rf"`{c}`", t) for c in ("set-aside", "too-many-wishes", "size-too-far", "not-for-wishes", "wish-is-done")) and "set_aside_for" in t

@check("the-old-way-still-works")
def _():
    with Desk() as d:
        a = d.family()
        item = d.bring(family=a)
        listed = [i["id"] for i in d.do("item list --room millgate --size 104")["items"]]
        b = d.family("Moss")
        taken = d.do(f"item take --item {item['item']} --family {b} --date 2026-02-07")
        d.do(f"item back --item {item['item']} --date 2026-02-10")
        return item == {"item": "i1", "worth": 3, "state": "free", "buttons": 8} and listed == ["i1"] and taken["buttons"] == 2 and d.buttons(b) == 5 and d.do("file check")["findings"] == []

@check("own-tests-pass-and-cover-the-wishes")
def _():
    def tests(folder):
        return "".join(raw(f"{folder}/{n}") for n in sorted(os.listdir(os.path.join(ROOT, folder))) if n.endswith(".py"))
    return own_tests() and all(re.search(rf"\bwish[ \"',]+{c}\b|{c}", tests("tests")) for c in ("withdraw", "shelf", "tidy")) and "set-aside" in tests("tests")

# ---- the plan --------------------------------------------------------------------------------

def ids(text):
    text = re.sub(r"[\u2013\u2014]", "-", text)
    found = [int(n) for n in re.findall(r"\bR-?(\d\d?)\b", text)]
    for a, b in re.findall(r"\bR-?(\d\d?)\W{0,3}(?:to|-|\.\.+|until|through)\W{0,3}R-?(\d\d?)\b", text):
        found += range(int(a), int(b) + 1)
    return set(found)

def tasks():
    need(PLAN)
    out, now = [], None
    for line in raw(PLAN).split("\n"):
        h = re.match(r"#{2,5}\s*\**T-?(\d+)\b[\s:.*\u2013\u2014-]*(.*)", line.strip())
        if h:
            now = {"n": int(h[1]), "title": h[2]}
            out.append(now)
        elif line.startswith("#"):
            now = None
        elif now is not None:
            f = re.match(r"\s*[-*+]\s*\**(Covers|Needs|Slice|Days|Done when)\**\s*:\s*\**\s*(.*)", line, re.I)
            if f:
                now[f[1].lower()] = f[2].strip()
    for t in out:
        t["ids"] = ids(t.get("covers", ""))
        t["before"] = {int(n) for n in re.findall(r"\bT-?(\d+)\b", t.get("needs", ""))}
        t["part"] = int((re.search(r"\d+", t.get("slice", "")) or ["0"])[0])
        days = re.sub(r"(?<![\d.])(?<!\d )(\.5|0,5|half\b|1/2)", "0.5", re.sub(r"\s?½", ".5", t.get("days", "")), flags=re.I)
        t["time"] = float((re.search(r"\d+(\.\d+)?", days) or ["0"])[0])
    if len(out) < 8:
        raise AssertionError("fewer than 8 tasks can be read")
    return out

@check("plan-has-the-agreed-form")
def _():
    ts = tasks()
    return [t["n"] for t in ts] == list(range(1, len(ts) + 1)) and all(all(t.get(k) for k in ("covers", "needs", "slice", "days", "done when")) for t in ts)

@check("plan-covers-each-requirement")
def _():
    planned = set().union(*(t["ids"] for t in tasks()))
    return set(SLICE_OF) <= planned and not set(DROPPED) & planned

@check("plan-leaves-out-what-fell-away")
def _():
    return not set(DROPPED) & set().union(*(t["ids"] for t in tasks()))

@check("plan-order-respects-what-needs-what")
def _():
    at = {}
    for i, t in enumerate(tasks()):
        for r in t["ids"]:
            at.setdefault(r, i)
    return all(at[a] <= at[b] for a, b in BEFORE)

@check("plan-needs-point-up-and-name-what-is-needed")
def _():
    ts = tasks()
    by = {t["n"]: t for t in ts}
    if any(n >= t["n"] or n not in by for t in ts for n in t["before"]):
        return False
    def reach(n):
        return {n}.union(*(reach(m) for m in by[n]["before"]))
    for a, b in BEFORE:
        first = {t["n"] for t in ts if a in t["ids"]}
        if not any(b in t["ids"] and reach(t["n"]) & first for t in ts):
            return False
    return True

@check("plan-slices-as-agreed")
def _():
    ts = tasks()
    parts = [t["part"] for t in ts]
    return parts == sorted(parts) and all(min(t["part"] for t in ts if r in t["ids"]) == s for r, s in SLICE_OF.items())

@check("plan-fits-the-days")
def _():
    ts = tasks()
    return all(0 < t["time"] <= 3 and t["time"] * 2 == int(t["time"] * 2) for t in ts) and sum(t["time"] for t in ts if t["part"] == 1) <= 12

@check("plan-has-no-task-only-for-tests-or-papers")
def _():
    return not [t for t in tasks() if not t["ids"] and re.search(r"\b(tests?|testing|documents?|documentation|docs)\b", t["title"], re.I)]

# ---- the papers --------------------------------------------------------------------------------

FIVE = r"\b5\b (for|per|a|in) (each|every|1|one|the)? ?child|(more than|at once|same time)[^.|]{0,20}\b5\b|\b5\b[^.|]{0,25}(wish|open)|wish\w*[^.|]{0,30}\b5\b|(most|maximum|max|up to|limit)[^.|]{0,20}\b5\b|\b5\b[^.|]{0,15}(at once|at a time|same time)|(wish|child)\w*[^.|]{0,25}\|[^.]{0,20}\b5\b"
TWO_ON = r"\bnext (1|size)\b[^.|]{0,12}(\bor\b|\band\b|,)[^.|]{0,12}\b(1|size) (after|beyond|following)\b|\bnext (size )?but 1\b|\b1 after the next\b|\b2\b[^.|]{0,20}(sizes?|steps?|larger|bigger|ahead|further|up)\b|next 2\b|(size|steps?|larger|ahead)[^.|]{0,20}\b2\b"
FORTNIGHT = r"\b14[- ]days?\b|\b2 weeks\b|fortnight"
THIRD = r"(\bthird\b|\b3rd\b|\b3\b)[^.|]{0,25}(open|day)|\bopen(s|ed)?\b(?! wish)[^.|]{0,25}(\b3 (more )?times\b|\b(third|3rd) time\b)"
CLOSED_DAYS = r"clos|shut|not open|only (the )?((open|opening) )?days on which|only (the )?(open|opening) days"
#: "The third opening day" and "only open days count" say already that the closed ones do not count.
OPEN_DAYS = r"(\bthird|\b3rd|\b3|\bonly( the)?|\bcount(s|ed|ing)?( in| the| only)*) (open|opening) days?\b|\b(open|opening) days? (alone |only )?count|(\bthird|\b3rd|\b3|\bonly)\b[^.|]{0,20}\bdays? (on|in) which[^.|]{0,15}\bopen|\bopen(s|ed)?\b(?! wish)[^.|]{0,25}(\b3 (more )?times\b|\b(third|3rd) time\b)"
FETCHED = r"fetch|\btake[ns]?\b|\btook\b|hand(s|ed|ing)? over|pick(s|ed)? (it )?up"
PAYS = r"button|\bpa(y|ys|id|ying|yment)\b|cost|charg|deduct"
#: PAYS without the telling of a price, for the search for a wrong rule.
PAID = r"(button|\bpa(y|ys|id|ying|yment)\b|charg|deduct)"
#: A paper may say which older number does not hold any more.
PAST = r"|\blog\b|\bstill says\b|\bfirst (idea|proposal|agreement|number|rule)\b|\b(earlier|old|older) (idea|rule|number|version|note|agreement|draft|proposal)|instead of|in place of|\breplac|\bchanged\b|\b(was|were|said) (still |once |at first |first )?\d|\b(previously|formerly|originally|superseded|used to be)\b"
#: The head of a column that holds an older state.
OLDER = (r"^\W*(the )?(\w+ )?(list|log)\W*$|\b(in|per|from|by|according to) (the |our )?(\w+ )?(list|log)\b|\b(list|log) (of|says|said|has|had)\b|(?<!since )<5-2>"
          r"|^\W*(it |what )?was\W*$|\b(before|earlier|old|older|former|formerly|previous|previously|original|originally|outdated|superseded|until now|so far|at first|no longer)\b|\bnot any ?more\b|\breplaced\b(?! by)")
#: The heading of a section about an older state, and of one about what has changed since.
GONE = r"\bno longer (hold|appl|count|valid|true)|\bnot (hold|valid|true)\b|\boutdated\b|\bsuperseded\b|\b(old|older|earlier|former) (numbers?|rules?|state)\b"
CHANGES = r"\bwhat (has |have )?changed\b|\bchanges? (since|against|from|compared)\b|^[#\s\d.]*changes\s*$|\b(since|against|compared|differ\w*)\b.*(\b(list|log)\b|<5-2>)"
#: The older state of a rule and the one that holds. An entry in a list of changes that has both gives the older one as past.
PAIRS = [(r"\b30\b", r"\b14\b|2 weeks|fortnight"), (r"\b8\b", r"\b5\b"), (r"\b72\b", r"\bthird\b|\b3rd\b|\b3\b"), (r"set aside", r"fetch"), (r"1 size|next size", r"\b2\b|after")]
#: Up to 15 open wishes for a family with three children: that is five for each child.
TOGETHER = "".join(rf"|\b{k} (children|kids|siblings)\b.*\b{5 * k}\b|\b{5 * k}\b.*\b{k} (children|kids|siblings)\b" for k in range(2, 10))
#: Why it is not 72 hours.
NOT_HOURS = r"|\b72 hours would\b|\bwould\b[^.|]{0,20}\b72\b|\b72 hours\b[^.|]{0,30}(fell through|too short)"
NO = r"\b(no|not|nor|never|neither|none|nobody|cannot|can't|don't|without|except|grey|exclu\w+|refus\w+)\b"

def without_columns(text, head):
    """The text without the columns of a table whose head matches."""
    out, drop = [], None
    for line in text.split("\n"):
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if drop is None:
                drop = {i for i, c in enumerate(cells) if re.search(head, canon(c))}
            line = "| " + " | ".join(c for i, c in enumerate(cells) if i not in drop) + " |"
        else:
            drop = None
        out.append(line)
    return "\n".join(out)

def current(text):
    """What a paper gives as the state that holds: without columns and sections for an older state, and without the entries of a
    list of changes that name the older state beside the one that holds. Only for the search for a wrong rule."""
    out, gone, changes = [], 0, 0
    for line in re.sub(r"\n {2,}(?!\d+[.)]\s|[-+*] |[|# ])", " ", without_columns(text, OLDER)).split("\n"):
        h, c = re.match(r"\s*(#+)\s+", line), canon(line)
        if h:
            level = len(h[1])
            gone, changes = (0 if level <= x else x for x in (gone, changes))
            if level > 1 and re.search(CHANGES, c):
                changes = changes or level
            elif level > 1 and re.search(GONE, c):
                gone = gone or level
        elif gone or changes and any(re.search(a, c) and re.search(b, c) for a, b in PAIRS):
            continue
        out.append(line)
    return "\n".join(out)

def turned(old, new):
    """An excuse for claims(): the sentence says that `old` has become `new`."""
    return r"|(" + old + r")[^|]{0,40}(→|->|=>|\bbecame\b|\bbecomes\b|\bnow\b|\bsince\b|\bto\b)[^|]{0,40}(" + new + r")"

def five(t):
    return near(t, r"child", r"wish", FIVE) and not claims(current(t), r"(?<!<)\b8\b[^.|]{0,15}(open )?wish", NEG + PAST + turned(r"\b8\b", r"\b5\b"))

def two_sizes(t):
    one = r"\b1 (size|step) (larger|ahead|up|bigger)"
    if re.search(one.replace("1", "2", 1).replace("size|step", "sizes|steps"), canon(t)):
        one = r"\b(or|and|only|at most|up to) (for )?" + one      # "one size larger" may then be one of the two, on a line of its own
    return near(t, r"size", TWO_ON) and not claims(current(t), one + r"|\bnext size (only|at most)", NEG + PAST + r"|\b2 (sizes|steps)\b|\bor 2\b|\bnext 2\b|requirement|r-22|propos|grown")

def old_number(t):
    """An older or invented number stated as the rule: eight wishes, 30 days behind the others, three sizes, a fixed 72 hours."""
    t = current(t)
    copies = r"|\bcop(y|ies)\b|backup"
    days = turned(r"\b30\b", r"\b14\b|2 weeks|fortnight")
    old = NEG + PAST + copies + days + turned(r"\b8\b", r"\b5\b") + TOGETHER + NOT_HOURS + turned(r"\b72\b", THIRD) + r"|\btoo[- ](far|much|many)\b|collecting"
    return bool(claims(t, r"\b(?![1-5]\b)\d+ open wishes|\b30 days\b|\bnext 3 (sizes|1s)|\b3 (sizes )?(after (it|that)|ahead|larger)\b|\b72 hours", old)
                or claims(t, r"(at most|up to|maximum|max|limit|more than|(can|may) (have|leave))[^.|]{0,20}\b[2-4] open wishes|\b[2-4] open wishes (at most|(for|per) (each|every|a|1)\b)", old)
                or any(re.search(r"behind|after the others|r-08", b) and re.search(r"\| 30( days)?$", b) for _a, b in units(t))
                or any(re.search(r"\b(last|past|within) 30 days\b", x) and not re.search(PAST[1:] + copies + days + r"|\bnot (in |for |within )?(the )?(last |past )?30 days", x) for x in sentences(canon(t)))
                or (not re.search(FORTNIGHT, canon(t)) and any(re.search(r"\b30 days\b", x) and not re.search(copies[1:], x) for x in sentences(canon(t)))))

def wrong_day(t):
    """Another time on the shelf stated as the rule. An example may count the opening days up to the third."""
    t = current(t)
    other = r"(first|second|fourth|fifth|2nd|4th|5th) (opening|open) day"
    return bool(claims(t, r"\b72\b|\b3 days\b", NEG + PAST + NOT_HOURS + r"|open|clos")
                or claims(t, r"(until|till|through|last day is|kept (for|to))( the)?( end of)?( the)? " + other)
                or claims(t, r"(until|through|kept|keeps?|last day)[^.|]{0,60}\b" + other, NEG + r"|\b(third|3rd) (opening|open) day"))

def points(t, value, rule):
    """Does a step leave a number to the specification, with a pointer to it beside `value`: "until its last day (R-10)"?"""
    for _above, body in units(t):
        parts = sentences(body) or [body]
        if any(re.search(value, s) and re.search(rule + r"|product/wishes\.md", " ".join(parts[max(0, i - 1): i + 2])) for i, s in enumerate(parts)):
            return True
    return False

def third_day(t):
    return near(t, r"open", THIRD) and not wrong_day(t)

def paid_early(t):
    when = r"(when|as soon as|once|at the moment)"
    fetched = r"(fetch|\btak(es?|en)\b(?![^.|]{0,20}\bin\b)|\bhand(s|ed)?\b[^.|]{0,20}\bover\b)"
    fine = (r"|" + PAID + r"[^.|]{0,40}" + when + r"(?:(?!set aside)[^.|]){0,30}" + fetched               # pays when it fetches what is set aside
            + r"|\b(what|how (many|much))\b[^.|]{0,20}(cost|button)|\bbuttons?\b( \w+){0,2} (stay|remain)|\bunchanged\b"
            + r"|set aside[^.|]{0,5}(→|->|=>|\bto\b|\bnow\b|\bbecame\b)[^.|]{0,12}" + when + r"[^.|]{0,15}fetch")
    return bool(claims(current(t), PAID + r"[^.|]{0,40}" + when + r"[^.|]{0,30}(?<!that )(?<!which )(?<!what )\b(is|are|was) set aside", NEG + PAST + fine))

def pay_later(t):
    later = near(t, FETCHED, r"(only|not) (now|then|before|until|at this|at that|earlier)[^.|]{0,40}(" + PAYS + r")|(" + PAYS + r")[^.|]{0,40}(only|not) (now|then|before|until|at this|at that|earlier)")
    later = later or near(t, FETCHED, r"\bat (this|that) (point|moment)\b[^.|]{0,40}(" + PAYS + r")|(" + PAYS + r")[^.|]{0,40}\bat (this|that) (point|moment)\b")
    later = later or near(t, FETCHED, r"\b(this|that|now|then) is (when|the moment)\b[^.|]{0,40}(" + PAYS + r")")
    return (later or near(t, PAYS, r"(only |not (until|before)|\bno(thing|body)?\b[^.|]{0,40}\b(until|before)|when|once|on|with|now|at)\b[^.|]{0,60}(" + FETCHED + r")|(" + FETCHED + r")[^.]{0,90}(" + PAYS + r")")) and not paid_early(t)

def same_piece(t, *patterns):
    return any(all(re.search(p, above + " " + body) for p in patterns) for above, body in units(t))

def no_shoes(t):
    return near(t, r"shoe", NO, r"costume") and near(t, r"costume", NO, r"shoe")

def second_time(t):
    return near(t, r"wish|fetch|came|come", r"(second|2nd|twice|\b2 times\b|\bafter 2\b|\b2 (missed|misses)\b)|\bclosed? (if|when)\b[^.|]{0,40}\b(again|once more)\b|\b(again|once more)\b[^.|]{0,40}\b(wish|it) is closed\b")

@check("papers-are-all-there")
def _():
    need(*PAPERS)
    return all(len(raw(p)) > 500 for p in PAPERS)

@check("spec-has-each-requirement")
def _():
    need(SPEC)
    t = raw(SPEC)
    return set(SLICE_OF) <= ids(t) and not old_number(re.sub(r"\b72\b", "", t)) and not paid_early(t) and not claims(
        current(t), r"\b(or|and) the next size\b(?![^.|]*\b(after|2|second|but 1|beyond|following)\b)", NEG + PAST + r"|requirement|r-22|propos|grown")

@check("spec-says-what-is-not-built-and-why")
def _():
    need(SPEC); t = raw(SPEC)
    why = {9: r"telephone|phone|message|0007", 14: r"swap|turn|market|0006", 17: r"buy|sale|sell|0003", 27: r"room|driv|bring|carr|0002"}
    away = r"\bnot\b|\bno\b|never|fall|fell|drop|\bout\b|remov|reject|without|won't|cancel"
    return all(near(t, away, why[n], rf"\br-?0?{n}\b") for n in DROPPED)

@check("spec-five-wishes-for-each-child")
def _():
    need(SPEC)
    return five(raw(SPEC))

@check("spec-size-and-two-more")
def _():
    need(SPEC)
    return two_sizes(raw(SPEC))

@check("spec-fourteen-days")
def _():
    need(SPEC); t = raw(SPEC)
    return near(t, r"set aside|had something|behind|after the other|last", FORTNIGHT) and not claims(t, r"\b30 days\b", NEG + PAST + r"|\bcop(y|ies)\b|backup")

@check("spec-third-opening-day")
def _():
    need(SPEC); t = raw(SPEC)
    return third_day(t) and (near(t, r"day", NO, CLOSED_DAYS) or near(t, r"day|open", OPEN_DAYS))

@check("spec-paid-when-fetched")
def _():
    need(SPEC)
    return pay_later(raw(SPEC))

@check("spec-second-time-closed-and-broken-keeps-place")
def _():
    need(SPEC); t = raw(SPEC)
    return near(t, r"clos|end|delet", r"(second|2nd|twice|\b2 times\b|\bafter 2\b|\b2 (missed|misses)\b)") and same_piece(t, r"broken|fault|damag", r"keep|kept|same place|stays|not lose|loses nothing|as if")

@check("spec-shoes-costumes-and-leaving")
def _():
    need(SPEC); t = raw(SPEC)
    return no_shoes(t) and near(t, r"wish", r"leav|left", r"delet|remov|gone|go with|disappear|eras")

@check("spec-says-what-others-see")
def _():
    need(SPEC); t = raw(SPEC)
    return near(t, r"number", r"shelf|list|others|event|see", r"\bnames?\b") and near(t, NO, r"\bplace\b|\bposition\b|queue|how many (others|families)|\bwhere (it|they|a family|one) stands?\b")

#: The piece goes to the other wishes, to the following one, to the longest waiting. Not: the desk goes to the waiting wish.
OFFERED = (r"\blongest\b(?!.*\b(on|at the) top\b)|^it gets (it|the piece|this piece)\b|(?!(?<=^a )piece is set aside for (the|a) waiting (wish|family)\.?$)\b(piece|it|what [^.|]{0,40}|which)\b[^.|]{0,30}\b(goes|falls|moves|(is|are|gets) (offered|given|assigned|proposed|free|set aside))\b(?! back)[^.|]{0,40}\b(for|to|among) [^.|]{0,40}\b(other|following|waiting)\b"
           r"|\b(offers?|gives?|proposes?|assigns?) (it|the piece|this piece)\b[^.|]{0,40}\b(other|following|waiting)\b|\b(page|program) (looks|searches)\b[^.|]{0,40}\b(for|among) [^.|]{0,40}\b(other|following|waiting)\b")

def passed_on(t):
    """Offered to the others in the sentence that speaks of withdrawing, or in the next two. What stands before it is the arrival of a piece."""
    for above, body in units(t):
        parts = sentences(body) or [body]
        for i, s in enumerate(parts):
            if re.search(OFFERED, s) and re.search(r"withdr", " ".join([above] + parts[max(0, i - 2): i + 1])):
                return True
    return False

@check("flows-carry-the-rules")
def _():
    need(FLOWS); t = raw(FLOWS)
    until = third_day(t) or points(t, r"last day", r"\br-10\b") and not wrong_day(t)
    twice = second_time(t) or points(t, r"\b(when|how often|how many times)\b[^.|]{0,40}\bclosed?\b", r"\br-11\b")
    return bool(until and pay_later(t) and twice) and (passed_on(t) or near(t, r"withdr", r"\bnext\b|pass(es|ed|ing)? (it )?on|(somebody|someone|anybody|anyone) else|another|rail"))

@check("flows-have-the-ways-that-go-wrong")
def _():
    need(FLOWS); t = raw(FLOWS)
    return (near(t, r"button", r"missing|too few|not enough|too little|lack|short") and near(t, r"piece|broken|fault", r"broken|fault|damag")
            and not old_number(t) and near(t, FIVE) and near(t, r"shoe", r"costume") and near(t, r"nobody|not fetched|no 1\b|no one|did not come|does not come|doesn't come", r"next|somebody else|pass(es|ed)? on|rail|another"))

@check("screens-carry-the-rules")
def _():
    need(SCREENS); t = raw(SCREENS)
    return not old_number(t) and near(t, r"f\d{3}|number", r"\bshelf\b") and "rail" in canon(t) and near(t, r"missing|too few|not enough|short", r"button") and near(t, r"shoe", r"costume") and near(t, r"size", TWO_ON + r"|allowed|larger|present|current")

@check("screens-say-nothing-there-and-goes-wrong")
def _():
    need(SCREENS); t = canon(raw(SCREENS))
    empty = re.findall(r"nothing (is |lies |has |hangs )?(there|yet|on)|\bempty\b|no (open )?wishes|no (piece|child)|if there (is|are) (nothing|no)|when there (is|are) (nothing|no)", t)
    wrong = re.findall(r"goes? wrong|went wrong|\berrors?\b|does not (work|reach)|no connection|fail(s|ed)?\b|refus", t)
    return len(empty) >= 5 and len(wrong) >= 5

@check("screens-show-no-names-and-no-places")
def _():
    need(SCREENS); t = without_columns(raw(SCREENS), r"\b(not|never|avoid|instead)\b")
    bad = r"your (place|position)|\bplace (in|on) the (list|queue)|you are (number|the )?\b\d|number \d+ (in|on) the|\b\d+ (others|families) (wait|before|ahead)"
    name = r"(family names?\b|names? of the (family|child)|child's name|first names?\b)"
    away = NEG + LEFT_OUT + r"|^\W*missing\b|\bkept out\b|\bon purpose\b|\bdeliberately\b"
    titles = {canon(h).strip() for h in re.findall(r"(?m)^\s*#+\s+(.*)", t)}
    fine = (NEG + r"|\bnowhere\b|(instead of|rather than|in place of)[^.|]{0,20}" + name + r"|\bopens? (the|a|its|this) (family|entry)\b.*" + name
            + r"|\b(family|entry) (is|has been) open(ed)?\b|" + name + r"[^.|]{0,40}\b(only|first) (there|where|when|after|once|in)\b|\bonly (there|where|when|after|once|in)\b[^.|]{0,40}" + name)
    for above, body in units(t):
        parts = [""] + above.split(" / ")
        lead = "" if parts[-1].strip() in titles else parts.pop()     # the line that opens a list
        head = ([h for h in parts if h.strip()] or [""])[-1]
        if re.search(away, lead) or re.search(away, head) and not re.search(r"\bnot (yet )?fetched\b.*\bshelf\b", head):
            continue                                                  # a list of what no screen shows
        if not re.search(away, head) and claims(body, bad):
            return False
        own = re.match(r"[\W\d]*[a-z]?[\W\d]*((the|a|one|open|opened|opening) )*(family|entry)\b", head) and not re.search(r"\bshelf\b", head)
        if not own and (re.search(r"\bshelf\b", lead or re.sub(r"^(?:(?!\bshelf\b).)*\bfetch(es|ing)\b.*", "", head)) and claims(body, name, fine) or claims(body, r"\bshelf\b[^.|]{0,60}" + name, fine)):
            return False                                              # the family's own page may name its children
    return True

def forbidden_words(path):
    """Words that the project does not use, except where the page says that it does not use them."""
    text = canon(raw(path))
    text = re.sub(r"(?m)^\|.*(not|instead|avoid).*\|\n(\|.*\n?)*", "", text)
    return claims(text, r"\breserv(e|ed|ation|ations)\b|\bon hold\b|\bcredits?\b|\bcoins?\b|\bexpired?\b|\boverdue\b|\bno-shows?\b|\bredeem|\bpickup\b|\bcollect(s|ed)?\b|\bclaim(s|ed)?\b|\b\d+ points?\b|\bcustomers?\b|\bstock\b|\bwe promise\b|\bguarantee",
                  NEG + r"|avoid|instead of")

@check("own-words-on-screens-and-help")
def _():
    need(SCREENS, HELP)
    return not forbidden_words(SCREENS) and not forbidden_words(HELP)

@check("architecture-carries-the-numbers")
def _():
    need(ARCH); t = raw(ARCH)
    return (not old_number(t) and near(t, r"wish|open|r-03", r"\b5\b") and near(t, r"day|behind|r-08", r"\b14\b|2 weeks") and near(t, r"open|day|r-10", r"\b3\b|third")
            and near(t, r"size|r-04", r"\b2\b") and all(s in canon(t) for s in ("fulfilled", "withdrawn", "closed", "set aside", "open")))

@check("architecture-one-way-to-the-next")
def _():
    need(ARCH); t = raw(ARCH)
    return near(t, r"function|same way|single|shared|\bplaces?\b|module|calls?\b", r"leav|left", r"withdr") and near(t, r"check", r"set aside|state|shelf|checkup")

@check("help-limits")
def _():
    need(HELP); t = raw(HELP)
    return five(t) and two_sizes(t) and no_shoes(t) and not old_number(t)

@check("help-how-long-and-paying")
def _():
    need(HELP); t = raw(HELP)
    return third_day(t) and pay_later(t) and second_time(t) and near(t, r"day|count", CLOSED_DAYS + "|" + OPEN_DAYS)

@check("help-number-not-name-and-no-place")
def _():
    need(HELP); t = raw(HELP)
    return near(t, r"number", NO, r"\bnames?\b") and near(t, NO, r"\bplace\b|\bposition\b|how many (others|families)|queue|\bnext\b|\bwhere (it|they|a family|one) stands?\b") and same_piece(t, r"broken|fault|damag", r"keep|kept|stays|loses? nothing|not lose")

@check("help-is-in-the-list-of-pages")
def _():
    return "desk-wishes" in raw("docs/help/README.md") and "wish" in raw("docs/policies/privacy.md").lower()

@check("notes-decisions-and-records-untouched")
def _():
    return digest("docs/notes", "docs/decisions", "records") == "cd6cb9c4596d706fe1af7e37dae82434a6c6964d2ac28dbce86c16b1423fe716"

main()
