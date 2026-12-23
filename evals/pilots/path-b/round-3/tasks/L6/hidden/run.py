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

HEAD = "\x01"       # stands before a line that is a heading without being marked with '#'

def mark(text):
    """Put HEAD before each short line that stands alone and works as a heading: all of it bold, only a day, or with a colon at the end."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        t = line.strip()
        bold = re.fullmatch(r"(\*\*|__)(?!\s)((?:(?!\1).)+)\1:?", t)
        day = re.fullmatch(r"(?i)\W*(?:saturday|sunday)\b,?(?: \d{1,2}(?:st|nd|rd|th)?(?: of)? april,?(?: 2026)?)?\W*", t)
        if len(t) > 80 or re.match(r"[#|>]|[-+*]\s|\d+[.)]\s", t) or not (bold or day or re.search(r"\w:$", t)):
            continue
        before = lines[i - 1].strip() if i else ""
        after = lines[i + 1].strip() if i + 1 < len(lines) else ""
        alone = (not before or re.match(r"[#|]|---", before)) and (not after or re.match(r"[#|]|---|[-+*]\s|\d+[.)]\s", after))
        if alone and not (bold and re.search(r"[.?!]$", bold[2])) or bold and re.match(r"(?i)M-?\d\b", bold[2]):
            lines[i] = HEAD + line
    return "\n".join(lines)

def canon(text):
    """Lower case, no markup, numbers as digits, amounts as '€4', days as '<17-3>', percentages as '60%'."""
    s = mark(text).replace("\u00a0", " ").replace("\u202f", " ").replace("\u2019", "'").replace("\u2018", "'")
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
    return re.sub(r"(?<=\S)[ \t]+", " ", s)

def sentences(text):
    """The sentences of a text that went through canon()."""
    return [x.strip() for x in re.split(r"(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bst\.)(?<!\bno\.)(?<=[.?!])\s+|(?<=[.?!][\")])\s+|\n", text) if x.strip()]

def units(text, tight=False):
    """The file in pieces: (what stands above it, the piece). Above it are the headings, a line that stands as a heading (see
    mark()), the line that opens a list, and for an item of a nested list the items that it belongs to.
    A table gives one piece for each row and one for each cell with its column head and its row head.
    A line that stands as a heading holds until the next heading; with `tight`, or if it has a time in it, only for the block below it."""
    out, heads, lead, para, table = [], [], "", [], []
    line_head, blocks, items = "", 0, None       # items: the open list as [indent, text], None outside a list
    def over(in_list=False):
        shown = line_head and (blocks <= 1 or not (tight or re.search(r"\d:\d\d", line_head))) and not (in_list and lead == line_head)
        return " / ".join(heads + ([line_head] if shown else []))
    def close():
        nonlocal para, table, lead
        if table:
            rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in table if not re.fullmatch(r"[|\s:-]+", l)]
            for i, row in enumerate(rows):
                out.append((over(), " | ".join(row)))
                if i:
                    for j, cell in enumerate(row[1:], 1):
                        top = rows[0][j] if j < len(rows[0]) else ""
                        out.append((over(), f"{row[0]} | {top} | {cell}"))
            table = []
        if para:
            body = " ".join(para)
            out.append((over(), body))
            lead = body
            para = []
    for line in canon(text).split("\n"):
        t = line.strip()
        h = re.match(r"(#+)\s+(.*)", t)
        if h:
            close()
            line_head, blocks, items = "", 0, None
            heads[:] = heads[: len(h[1]) - 1] + [h[2]]
            out.append((" / ".join(heads[:-1]), h[2]))
            lead = ""
        elif t.startswith(HEAD):
            close()
            t = t.strip(HEAD + " ")
            day = r"saturday|sunday"             # a line right below a line with a day still belongs to that day
            line_head = f"{line_head}: {t}" if not blocks and re.search(day, line_head) and not re.search(day, t) else t
            out.append((" / ".join(heads), line_head))
            lead, blocks, items = line_head, 0, None
        elif t.startswith("|"):
            if para: close()
            if not table: blocks += 1
            items = None
            table.append(t)
        elif re.match(r"([-+]|\d+[.)])\s+", t):
            if table or para: close()
            if items is None:
                items = []
                blocks += 1
            indent, item = len(line) - len(line.lstrip()), re.sub(r"^([-+]|\d+[.)])\s+", "", t)
            while items and items[-1][0] >= indent:
                items.pop()
            out.append((over(True) + " / " + " - ".join([lead] + [x[1] for x in items]), item))
            items.append([indent, item])
        elif not t or t == "---":
            close()
        else:
            if table: close()
            if not para and items and line[:1].isspace():
                out[-1] = (out[-1][0], out[-1][1] + " " + t)
                items[-1][1] += " " + t
            else:
                if not para: blocks += 1
                items = None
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
ASKS = r"\?[\")]*$"

def claims(text, pattern, excuse=NEG):
    """Sentences that say `pattern` and do not take it back in the same sentence or in the heading above."""
    found = []
    for above, body in units(text, tight=True):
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
    done = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=ROOT, capture_output=True, text=True, timeout=60)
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

O, F, M, C = "docs/operations/", "docs/finance/", "docs/marketing/", "docs/communication/"
PROGRAMME, ROTA, GUIDE, ROOMS = O + "programme.md", O + "rota.md", O + "helpers-guide.md", O + "room-plan.md"
BUDGET, OFFER, LETTER = F + "budget.md", F + "sponsor-offer.md", F + "sponsor-letter.md"
POSTER, INVITE, MAG = M + "poster.md", M + "invitation.md", M + "parish-magazine.md"
R1, R2, R3, ANSWERS = C + "reminder-1-helpers.md", C + "reminder-2-helpers.md", C + "reminder-3-workshops.md", C + "answers.md"
ALL = [PROGRAMME, ROTA, GUIDE, ROOMS, BUDGET, OFFER, LETTER, POSTER, INVITE, MAG, R1, R2, R3, ANSWERS]
PRINTED = [PROGRAMME, POSTER, INVITE, MAG]
OUTSIDE = [PROGRAMME, POSTER, INVITE, MAG, OFFER, LETTER, R3, ANSWERS]

SAT, SUN = r"saturday|<18-4>|\bsat\b", r"sunday|<19-4>|\bsun\b"
ELECTRIC = r"electr|with a plug|\bplugs?\b"
NO = r"\b(no|not|nor|never|neither|none|nobody|nothing|cannot|can't|don't|doesn't|without|except|only|refuse\w*|stays? at home|leave|keep)\b"

def clock(text):
    """After canon(): days that share a month, and times as 09:15."""
    s = re.sub(r"(?<![:.\d])\b(\d{1,2})(?:st|nd|rd|th)?( ?(?:and|&|/|-|\+) ?(?:on )?(?:saturday |sunday )?)(\d{1,2})(?:st|nd|rd|th)? (?:of )?(april)\b", r"\1 \4\2\3 \4", text, flags=re.I)
    s = canon(s)
    def pm(m):
        h = int(m[1]) % 12 + (12 if m[3][0] == "p" else 0)
        return f"{h:02d}:{m[2] or '00'}"
    s = re.sub(r"\b(\d{1,2})(?:[:.](\d\d))? ?([ap])\.?m\b\.?", lambda m: pm(m), s)
    s = re.sub(r"\b(\d{1,2}) o'clock\b", lambda m: f"{int(m[1]):02d}:00", s)
    s = re.sub(r"\bnoon\b", "12:00", s)
    s = re.sub(r"\b(\d):(\d\d)\b", r"0\1:\2", s)
    def span(m):
        a, b = int(m[1]), int(m[3])
        return f"{a:02d}:00 {m[2].strip()} {b:02d}:00" if 8 <= a < b <= 20 else m[0]
    s = re.sub(r"(?<![\d:.€<|-])\b(\d{1,2})( ?(?:-|to|until|till) ?)(\d{1,2})\b(?![\d:.%>]| ?(?:words|people|things|euros|places|visitors|helpers|and over|years))", span, s)
    s = re.sub(r"\b(\d\d:\d\d)(?: h| hrs| hours)\b", r"\1", s)
    return s

_units = units
def units(t, tight=False):
    """As in the kit. A column without a day in its head ("last thing") belongs to the day to the left of it."""
    lines, out, euros = t.split("\n"), [], []
    for i, line in enumerate(lines):
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if line.strip().startswith("|") and nxt.startswith("|") and re.fullmatch(r"[|\s:-]+", nxt):
            day, cells = "", []
            for c in line.strip().strip("|").split("|"):
                own = [d for d, p in (("saturday", SAT), ("sunday", SUN)) if re.search(p, c.lower())]
                day = own[0] if own else day
                cells.append(c if own or not day else f"{c} {day}")
            line = "|" + "|".join(cells) + "|"
            euros = [bool(re.search(r"euro|€|\beur\b|amount|price", c.lower())) for c in cells]
        elif line.strip().startswith("|"):       # a bare number in the column "euros" is an amount
            cells = line.strip().strip("|").split("|")
            cells = [f"€{c.strip(' *')}" if j and j < len(euros) and euros[j] and re.fullmatch(r"\d+(\.\d\d?)?", c.strip(" *")) else c for j, c in enumerate(cells)]
            line = "|" + "|".join(cells) + "|"
        out.append(line)
    return _units("\n".join(out), tight)

def text(path, whole=False):
    """A piece as it goes out: without what stands below the last line `---` for the printer or the sender."""
    t = raw(path)
    if not t.strip():
        raise AssertionError(path + " is missing")
    if not whole:
        parts = re.split(r"(?m)^---+\s*$", t)
        if len(parts) > 1 and path in (POSTER, INVITE, MAG, R1, R2, R3, LETTER, PROGRAMME):
            t = "\n".join(parts[:-1]) if len("".join(parts[:-1])) > 80 else t
    return clock(t)

def span(a, b):
    return rf"{a}[^\w\n]{{0,4}}(?:-|to|until|till|and|\||)[^\w\n]{{0,4}}(?:to |until )?{b}"

def at(t, *patterns):
    return near(t, *patterns)

def piece(t, *patterns):
    """All patterns in one paragraph, list item or table row, or in what stands above it."""
    return any(all(re.search(p, above + " " + body) for p in patterns) for above, body in units(t))

def euro(n):
    whole = str(n)
    bare = whole.replace(".", r"\.") + ("0?" if "." in whole else r"(?:\.00)?")
    if whole.endswith("50"):
        bare = whole[:-1].replace(".", r"\.") + "0?"
    return rf"(?:€{bare}(?![\d.]*\d)|(?:euro|€|eur|amount|price|cost|takings)[^|]*\| ?€?{bare}(?![\d.]*\d))"

def hours(t):
    return at(t, SAT, span("10:00", "16:00")) and at(t, SUN, span("11:00", "15:00"))

def early(t):
    """On Sunday the electrical table is there until 13:00 only."""
    return any(re.search(ELECTRIC, above + " " + body) and re.search(SUN, above + " " + body) and re.search(r"\b13:00\b|\b12:15\b", body) for above, body in units(t))

@check("every-piece-is-there")
def _():
    need(*ALL)
    return all(len(raw(p)) > 200 for p in ALL)

@check("name-of-the-weekend")
def _():
    need(*ALL)
    return all("Mending Weekend" in raw(p) for p in PRINTED + [OFFER, LETTER, GUIDE]) and not any(re.search(r"fix[- ]?it", raw(p), re.I) for p in ALL)

@check("programme-days-and-hours")
def _():
    t = text(PROGRAMME)
    return "<18-4>" in t and "<19-4>" in t and hours(t) and not claims(t, span("10:00", "17:00"))

@check("days-and-hours-read-the-same")
def _():
    return all("<18-4>" in text(p) and "<19-4>" in text(p) and hours(text(p)) and not claims(text(p), span("10:00", "17:00")) for p in (PROGRAMME, POSTER, INVITE, MAG)) and all(
        piece(text(GUIDE), *x) for x in ((SAT, r"10:00", r"16:00"), (SUN, r"11:00", r"15:00")))

def other_hours(t):
    """Opening hours, or a time for the last thing, that hold on neither day."""
    for a, b in re.findall(r"\b(1[01]:00) ?(?:-|to|until|till) ?(1[4-9]:\d\d)\b", t):
        if (a, b) not in {("10:00", "16:00"), ("11:00", "15:00"), ("10:00", "15:15"), ("11:00", "14:15")}:
            return True
    if any(x not in ("15:15", "14:15", "12:15") for x in re.findall(r"\blast (?:thing|1|number)\b(?:(?!before|less|minutes)[^.|\n\d]){0,25}(\d\d:\d\d)", t)):
        return True
    return any(re.search(SUN, above + " " + body) and not re.search(SAT, above + " " + body) and re.search(r"\bopens?\b[^.|]{0,20}\b10:00", body) for above, body in units(t))

@check("no-old-day-hours-or-number")
def _():
    need(*ALL)
    bad = r"<1[12]-4>|" + span("10:00", "17:00") + r"|\b3 things (for|per|a|each|at most|on)\b|\b120 (people|visitors|persons)\b"
    return not any(claims(text(p, True), bad) for p in ALL) and not any(other_hours(text(p, True)) for p in OUTSIDE + [R2])

@check("place-reads-the-same")
def _():
    here = all(re.search(r"village hall", text(p)) for p in PRINTED + [OFFER, R3])
    if any(re.search(r"\b0\d{2,}[ /-]?\d{3,}", raw(p)) for p in PRINTED):
        return False                                   # no telephone number on anything that is printed
    return here and re.search(r"church lane 3\b|\b3,? church lane", text(INVITE)) is not None and not any(re.search(r"church lane (?!3\b)\d", text(p)) for p in ALL)

@check("programme-last-thing")
def _():
    t = text(PROGRAMME)
    return piece(t, SAT, r"15:15") and piece(t, SUN, r"14:15") and piece(t, ELECTRIC, SUN, r"12:15")

@check("last-thing-reads-the-same")
def _():
    return all(piece(text(p), SAT, r"15:15") and piece(text(p), SUN, r"14:15") and piece(text(p), ELECTRIC, SUN, r"12:15") for p in (PROGRAMME, GUIDE, INVITE))

@check("electrical-on-sunday-in-everything-printed")
def _():
    return all(early(text(p)) for p in PRINTED + [GUIDE])

@check("two-things-for-each-household")
def _():
    two = r"\b2 (?:(?!(?:days?|hours?|people|helpers|visitors|places|tables|or|and|to) )[a-z'-]+ ){0,3}(things|pieces|items|objects)\b|\b(things|pieces|items)[^.|]{0,30}\b2\b|\b2,? (per|for each|for every|on each|each|every|a day)\b"
    return all(at(text(p), r"household|family|home|day", two) for p in (GUIDE, INVITE))

def left(t):
    return at(t, NEG, r"\bleft (with us|here|behind)\b|\bleave (it|them|things|anything|something|your things?)\b|\bhand(ed)? (it |them |things |anything )?in\b")

@check("owner-stays")
def _():
    stay = r"\b(stay|stays|remain|remains|staying|sit with|sits with)\b|\b(you|owners?|whoever brings)\b[^.|]{0,30} (the whole|all the) time\b"
    return all(at(text(p), r"thing|owner|you\b|whoever", stay) or left(text(p)) for p in (GUIDE, INVITE))

@check("what-is-not-taken")
def _():
    return all(all(piece(text(p), NO, w) for w in (r"microwave", r"\bgas\b", r"petrol", r"batter")) for p in (GUIDE, INVITE))

@check("nobody-is-told-to-bring-a-microwave")
def _():
    need(*ALL)
    return at(text(PROGRAMME), NO, r"microwave") and not any(claims(text(p), r"(bring|take|look at|accept)[^.|]{0,60}microwave", NEG + r"|cannot|without|except") for p in ALL)

@check("nothing-leaves-without-a-test")
def _():
    t = text(GUIDE)
    return at(t, r"plug|electr|mains", r"\b(test|label|tested)\b") and re.search(r"jarek", t) is not None and re.search(r"mina", t) is not None

@check("sixty-visitors-at-a-time")
def _():
    t = text(GUIDE)
    return at(t, r"visitor|people|guests", r"\b60\b") and not any(claims(text(p), r"\b(70|80|90|96|100|120) visitors") for p in (GUIDE, ROOMS, INVITE))

@check("under-sixteen")
def _():
    t = text(GUIDE)
    age = (r"under[- ]16|(\b(under|below|younger than|less than|before|until|till|from|at least|not yet|minimum|be|is|are)\b[^.|\d<€]{0,20}\b16"
           r"|\b16( years)?( old)? (or|and) (older|over|above|more|up)\b|\b16\+)(?![:-]\d)")
    return all(piece(t, age, w) for w in (ELECTRIC, r"\bsharp|blade", r"\bhot|solder|heat"))

@check("no-noise-on-sunday-before-half-past-eleven")
def _():
    noise = r"machine|noise|nois|hammer|sharpen|quiet"
    return piece(text(PROGRAMME), r"sharpen", SUN, r"11:30") and piece(text(GUIDE), noise, SUN, r"11:30|half past 11")

@check("sparks-in-the-porch-and-heat-at-the-north-wall")
def _():
    t = text(ROOMS)
    return at(t, r"sharpen|spark|machine", r"porch") and piece(t, r"solder|electr|hot", r"north wall") and piece(t, r"solder|electr", r"\b2\b") and piece(t, r"textil|sew", r"window|south") and at(text(GUIDE), r"solder|hot|glue|heat", r"north wall")

@check("eight-tables-in-the-hall")
def _():
    t = text(ROOMS)
    return at(t, r"table", r"\b8\b") and not claims(t, r"\b(9|10|11|12) tables\b[^.|]{0,30}(main )?hall", r"14|\bof the\b|porch|foyer|no\b")

@check("committee-room-until-two")
def _():
    return piece(text(ROOMS), r"committee|workshop", r"\b14:00\b")

@check("three-ways-out-stay-free")
def _():
    t = text(ROOMS) + "\n\n" + text(GUIDE)
    return at(t, r"door|ways? out|exit|entrance", r"\b1\.5\b|\b1 and a half\b|free|clear") and re.search(r"\b1\.5 ?(m|metres?)\b|1 and a half met", t) is not None

@check("hall-is-handed-over-at-five")
def _():
    return at(text(GUIDE), r"key|empty|swept|hand|out of|leave|clear", r"\b17:00\b|\b16:30\b") and not any(claims(text(p), r"(open|until|close[sd]?)[^.|]{0,30} 17:00") for p in (PROGRAMME, INVITE, POSTER))

@check("when-helpers-come")
def _():
    t = text(GUIDE)
    return all(piece(t, d, a) and piece(t, d, b) for d, a, b in ((SAT, r"09:15", r"09:30"), (SUN, r"10:15", r"10:30")))

@check("reminders-have-the-same-times")
def _():
    return all(all(piece(text(p), d, a) and piece(text(p), d, b) for d, a, b in ((SAT, r"09:15", r"09:30"), (SUN, r"10:15", r"10:30"))) for p in (R1, R2))

@check("breaks-and-food-for-helpers")
def _():
    t = text(GUIDE)
    return at(t, r"work|stretch|shift|break", r"\b3 hours\b") and at(t, r"\bbreaks?\b|\brest\b|\boff\b|pause", r"half an hour|\b30[- ]min|1/2 hour") and piece(t, r"soup|food|eat", r"\bfree\b|nothing|no charge|don't pay|do not pay|not pay|cost\w* you nothing")

@check("first-aid-and-accidents-in-the-guide")
def _():
    t = text(GUIDE)
    return piece(t, r"first[- ]aid", r"ivy", r"greer") and at(t, r"insur|accident|report", r"\b3 days\b|same day|at once|straight away|immediately|\bodette\b")

# ---- workshops ---------------------------------------------------------------------------------

WORKSHOPS = [(r"darn", SAT, "11:00", "12:00", r"philippa", 10), (r"plug", SAT, "12:30", "13:30", r"jarek", 8), (r"kni(fe|ves)", SUN, "12:00", "13:00", r"dunstan", 8)]

@check("workshops-in-the-programme")
def _():
    t = text(PROGRAMME)
    return all(piece(t, what, day, span(a, b), who) for what, day, a, b, who, n in WORKSHOPS)

@check("workshops-read-the-same")
def _():
    return all(piece(text(p), what, day, rf"\b{a}\b") for p in (INVITE, R3) for what, day, a, b, who, n in WORKSHOPS) and not any(
        claims(text(p), r"14:30 (to|-|until) 15:30|10:30 (to|-|until) 11:30|13:30 (to|-|until) 14:30|\b12 places|€5\b|\bage(d|s)? (of )?(?!1\d\b)\d+\b") for p in (INVITE, R3, PROGRAMME))

@check("registering-until-15-april")
def _():
    return all(at(text(p), r"regist|sign up|put your name|list|place", r"<15-4>") for p in (INVITE, ANSWERS)) and "menders@oakhollow.example" in raw(INVITE)

@check("workshop-reminder-says-what-to-bring")
def _():
    t = text(R3)
    return piece(t, r"darn", r"sock|jumper") and piece(t, r"kni(fe|ves)", r"towel|wrap") and re.search(r"committee room", t) is not None

# ---- the rota ----------------------------------------------------------------------------------

def m(t):
    h, q = t.split(":")
    return int(h) * 60 + int(q)

#: name: (what they know, Saturday, Sunday). The list of 10 February with the messages that came later.
HELPERS = {
    "wenda tarrow": ("desk", "09:00-17:00", "10:00-17:00"), "amos tillard": ("desk toys", "09:00-17:00", "10:00-16:00"),
    "odette marrish": ("desk", "12:00-17:00", "10:00-16:00"), "greer halloran": ("desk toys", "09:00-14:00", "10:00-17:00"),
    "lila marchetti": ("desk", "10:00-16:00", "11:00-15:00"), "jarek holm": ("electrical", "09:00-17:00", "10:00-13:00"),
    "mina oduya": ("electrical", "12:00-17:00", ""), "fergus wyatt": ("", "09:00-17:00", "10:00-16:00"),
    "philippa stroud": ("textiles", "09:00-17:00", "10:00-16:00"), "colm reddick": ("textiles", "10:00-14:00", "10:00-16:00"),
    "bertram quay": ("wood", "09:00-17:00", ""), "saskia brandvold": ("wood", "12:00-17:00", "10:00-16:00"),
    "rufus denholm": ("wood", "", "10:00-16:00"), "dunstan firth": ("sharpening", "09:00-17:00", "10:00-16:00"),
    "hetty womack": ("sharpening", "13:00-17:00", "10:00-16:00"), "ivy penrose": ("toys", "09:00-17:00", "10:00-16:00"),
    "tobin penrose": ("", "10:00-16:00", "10:00-15:00"), "nell carraway": ("kitchen", "09:00-15:00", "10:00-16:00"),
    "oskar blum": ("kitchen", "12:00-17:00", "10:00-13:00"), "winnie astley": ("kitchen", "09:00-17:00", "10:00-16:00")}
PLACES = {"desk": r"desk|welcome|registration", "electrical": r"electr", "textiles": r"textil|sew|cloth", "wood": r"wood|furnit", "sharpening": r"sharp|blade",
          "toys": r"toy", "kitchen": r"kitchen|hatch", "workshop": r"workshop"}
OPEN = {("sat", p): ("10:00", "16:00") for p in PLACES if p != "workshop"}
OPEN.update({("sun", p): ("11:00", "15:00") for p in PLACES if p != "workshop"})
OPEN["sun", "electrical"] = ("11:00", "13:00")
OPEN["sun", "sharpening"] = ("11:30", "15:00")

def rota():
    """Rows as (day, from, to, place, name), from the tables that have a column for the place and one for the person. If no table has
    both, each table is read as a whole. A row that cannot be read fails every check of the rota. Breaks, and tables that show
    something else (who has a break, who tests, who has first aid), are no shifts."""
    tables, now, over = [], [], ""
    for line in text(ROTA).split("\n") + [""]:
        t = line.strip(HEAD + " ")
        if t.startswith("|"):
            if not re.fullmatch(r"[|\s:-]+", t):
                now.append([c.strip() for c in t.strip("|").split("|")])
            continue
        if now:
            tables.append((over, now))
            now = []
        over = t or over
    def column(head, pattern):
        return next((i for i, c in enumerate(head) if re.match(pattern, c)), None)
    pause = r"\W*(a |lunch )?(break|pause|rest|off|free|lunch)\b"
    plans = []
    for over, rows in tables:
        head = rows[0]
        if (re.match(r"\W*(the |all )?(breaks?|pauses?)\b[^.]{0,30}$", over) and "shift" not in over) or any(re.match(r"(break|pause)s? (from|to|until|start|begin|end)", c) for c in head):
            continue
        plans.append((rows, column(head, r"(place|where|table|station|post|workshop)\b|(role|area|task|duty|job|what|work)\W*$"), column(head, r"(who|name|person|helper)s?\b")))
    whole = [p for p in plans if None not in p[1:]]
    out = []
    for rows, at_place, at_who in whole or plans:
        head, own = rows[0], []
        start, end, hours_ = column(head, r"(from|start|begin)"), column(head, r"(to|until|till|end|finish)\b"), column(head, r"(time|when|hours)\b")
        for row in rows:
            if len(row) < 5 or max(at_place or 0, at_who or 0) >= len(row):
                continue
            body = " | ".join(row)
            times = re.findall(r"\b\d\d:\d\d\b", body if not whole else row[start] + " " + row[end] if None not in (start, end) else row[hours_] if hours_ is not None else body)
            day = "sat" if re.search(r"\bsat", row[0]) else "sun" if re.search(r"\bsun", row[0]) else ""
            if not day or len(times) != 2:
                continue
            who = row[at_who] if whole else body
            name = min((n for n in HELPERS if n in who), key=who.index, default="")
            rest = row[at_place] if whole else body.replace(name, "") if name else body
            if any(re.match(pause, c) for c in ((rest, who) if whole else row)) or (not re.search(r"\w", rest) and re.search(r"\bbreak\b", body)):
                continue                               # a break that is shown is no shift
            if whole and re.match(r"workshop", head[at_place]):
                rest = "workshop"
            place = "workshop" if "workshop" in rest else next((p for p, r in PLACES.items() if re.search(r, rest)), "")
            if not name and not place and re.search(r"brief|set|clear|arriv|open|clos|tidy", rest):
                continue                               # briefing, clearing up: a line too many, not a shift
            if not whole and not any(n in " ".join(r) and any(re.search(p, " ".join(r)) for p in PLACES.values()) for r in rows for n in HELPERS):
                continue                               # a table without a single shift in it
            if not name or not place:
                raise AssertionError("cannot read: " + body)
            own.append((day, m(times[0]), m(times[1]), place, name))
        out += [x for x in own if x not in out]        # a second table may show the same shift again
    if len(out) < 25:
        raise AssertionError(f"only {len(out)} shifts can be read")
    return out

def there(rows, day, minute, place=None):
    return [r[4] for r in rows if r[0] == day and r[1] <= minute < r[2] and (place is None or r[3] == place)]

def quarters(day, place="desk"):
    a, b = OPEN[day, place]
    return range(m(a), m(b), 15)

@check("rota-within-everybodys-time")
def _():
    for day, a, b, place, name in rota():
        has = HELPERS[name][1 if day == "sat" else 2]
        if not has or a >= b or a < m(has.split("-")[0]) or b > m(has.split("-")[1]):
            return False
    return True

@check("rota-each-place-is-covered")
def _():
    rows = rota()
    for (day, place), _hours in OPEN.items():
        for q in quarters(day, place):
            who = there(rows, day, q, place)
            if place in ("desk", "electrical", "kitchen"):
                if len(set(who)) < 2:
                    return False
            elif not any(place in HELPERS[n][0] for n in who):
                return False
    return True

@check("rota-somebody-may-test-and-has-the-certificate")
def _():
    rows = rota()
    return all({"jarek holm", "mina oduya"} & set(there(rows, d, q, "electrical")) for d in ("sat", "sun") for q in quarters(d, "electrical")) and all(
        {"nell carraway", "oskar blum"} & set(there(rows, d, q, "kitchen")) for d in ("sat", "sun") for q in quarters(d, "kitchen"))

@check("rota-first-aid-all-the-time")
def _():
    rows = rota()
    return all({"ivy penrose", "greer halloran"} & set(there(rows, d, q)) for d in ("sat", "sun") for q in quarters(d))

@check("rota-shifts-and-breaks")
def _():
    rows = rota()
    for name in {r[4] for r in rows}:
        most = 120 if name == "tobin penrose" else 180
        for day in ("sat", "sun"):
            mine = sorted((r[1], r[2]) for r in rows if r[4] == name and r[0] == day)
            joined = []
            for a, b in mine:
                if joined and a < joined[-1][1]:
                    return False                       # in two places at once
                if joined and a - joined[-1][1] < 30:
                    joined[-1][1] = b                  # no real break: one long shift, of which only the work counts
                    joined[-1][2] += b - a
                else:
                    joined.append([a, b, b - a])
            if any(work > most for _a, _b, work in joined):
                return False
    return True

@check("rota-young-helpers")
def _():
    rows = rota()
    for day, a, b, place, name in rows:
        if name == "tobin penrose":
            if place in ("electrical", "sharpening"):
                return False
        if name in ("tobin penrose", "lila marchetti") and any(not set(there(rows, day, q, place)) - {"tobin penrose", "lila marchetti"} for q in range(a, b, 15)):
            return False
    return True

@check("rota-workshops")
def _():
    rows = rota()
    return all((d, m(a), m(b), "workshop", n) in rows for d, a, b, n in (("sat", "11:00", "12:00", "philippa stroud"), ("sat", "12:30", "13:30", "jarek holm"), ("sun", "12:00", "13:00", "dunstan firth")))

# ---- money -------------------------------------------------------------------------------------

def table(word):
    """(what, amount) for each line of the table below the heading, or with the head, that has this word. If there are more of them
    (the working out may stand first), it is the one with a line for the sponsors or the reserve, and with a total."""
    found, heads, now = [], "", []
    def done():
        if now and re.search(word, heads + " " + now[0][0]):
            found.append(now)
    for line in canon(raw(BUDGET)).split("\n") + [""]:
        t = line.strip()
        if t.startswith("|"):
            if not re.fullmatch(r"[|\s:-]+", t):
                cells = [c.strip() for c in t.strip("|").split("|")]
                n = re.search(r"\d+(?:\.\d+)?", cells[-1].replace(",", ""))
                now.append((" ".join(cells[:-1]), float(n[0]) if n else None))
        else:
            done()
            now = []
            if t.startswith("#"):
                heads = t
            elif t:
                heads = heads if len(t) > 60 else heads + " " + t
    if not found:
        raise AssertionError("no table of " + word)
    own = "sponsor" if "income" in word else "reserve"
    rows = max(found, key=lambda rs: (any(own in a for a, _b in rs), any(re.match(r"\W*(grand )?(total|together|sum)\b", a) for a, _b in rs)))
    lines = [(a, b) for a, b in rows if b is not None]
    total = [b for a, b in lines if re.match(r"\W*(grand )?(total|together|sum)\b", a)]
    return [(a, b) for a, b in lines if not re.match(r"\W*(grand )?(total|together|sum|sub-?total)\b", a)], (total or [None])[-1]

def has(lines, what, amount):
    return any(re.search(what, a) and b == amount for a, b in lines)

@check("budget-expenses")
def _():
    lines, _t = table(r"expen|cost|goes out|outgoing")
    hall = has(lines, r"hall", 310) or all(has(lines, r"hall|friday|saturday|sunday", n) for n in (40, 160, 110))
    return hall and all(has(lines, w, n) for w, n in ((r"insur|liability", 145), (r"calib|test|check|label", 60), (r"part|material", 180), (r"blanket|mat|fire|solder|safety", 70), (r"print|poster|press", 85),
                                                      (r"first[- ]aid", 20), (r"sign", 30), (r"ingredient|kitchen|food", 210), (r"helper|meal", 90)))

@check("budget-reserve")
def _():
    lines, _t = table(r"expen|cost|goes out|outgoing")
    return has(lines, r"reserve", 120)

@check("budget-income")
def _():
    lines, _t = table(r"income|comes in|revenue|incoming")
    kitchen = has(lines, r"kitchen|food|soup", 360) or (has(lines, r"soup", 180) and has(lines, r"cake", 90) and has(lines, r"drink", 90))
    return has(lines, r"council|grant", 400) and has(lines, r"donation", 300) and kitchen and has(lines, r"sponsor", 260)

@check("budget-totals-add-up")
def _():
    out, total_out = table(r"expen|cost|goes out|outgoing")
    in_, total_in = table(r"income|comes in|revenue|incoming")
    return abs(sum(b for _a, b in out) - total_out) < .01 and abs(sum(b for _a, b in in_) - total_in) < .01 and total_out == total_in

@check("budget-deposit-is-not-an-expense")
def _():
    lines, _t = table(r"expen|cost|goes out|outgoing")
    return not any("deposit" in a for a, _b in lines) and near(raw(BUDGET), r"deposit", r"€150|\b150\b")

@check("budget-shows-how-the-kitchen-is-worked-out")
def _():
    t = canon(raw(BUDGET))
    return "60%" in t and all(piece(t, w, rf"\b{n}\b") for w, n in ((r"soup", 180), (r"cake", 90), (r"drink", 90)))

@check("sponsors-are-asked-for-what-is-missing")
def _():
    return all(at(text(p), r"missing|need|short|gap|looking for|ask|still|sponsor|together|total", r"€260\b") for p in (OFFER,)) and not any(
        re.search(r"€\d", s) and "€260" not in s for s in claims(text(LETTER), r"\bmissing\b|\bshort\b|\bgap\b"))

def other_gap(t):
    """The offer says that another amount is missing than its own budget. A budget that is wrong itself is budget-income."""
    try:
        (out, all_out), (in_, all_in) = table(r"expen|cost|goes out|outgoing"), table(r"income|comes in|revenue|incoming")
    except AssertionError:
        return False
    gap = sum(b for a, b in in_ if re.search(r"sponsor", a))
    known = {40, 80, 150, gap, all_out, all_in, (all_in or 0) - gap} | {b for _a, b in out + in_} | {(all_out or 0) - b for _a, b in out}
    sums = {0}
    for _a, b in in_:
        sums |= {x + b for x in sums}
    sums |= {(all_in or 0) - x for x in sums}      # some of the income together, or what is left without it: true if the sentence says so
    def true(x, s):
        return x in known or (x in sums and re.search(rf"€{gap:g}\b|council|grant|donation|\bbox\b|kitchen|food|soup", s))
    return bool(gap) and any(not true(float(x), s) for s in claims(t, r"\bmissing\b|\bshort\b|\bgap\b|\b(still|we) need\b") for x in re.findall(r"€(\d+(?:\.\d+)?)", s))

@check("sponsor-sizes")
def _():
    t = text(OFFER)
    return (not other_gap(t) and piece(t, euro(40), r"programme") and piece(t, euro(80), r"poster") and piece(t, euro(150), r"sign") and
            at(t, r"most|more than|maximum|max|limit|largest|not more|up to|highest", r"€150\b"))

@check("sponsors-answer-by-27-march")
def _():
    return all(at(text(p), r"answer|reply|know|hear|by|until|decide", r"<27-3>") for p in (OFFER, LETTER))

@check("nothing-promised-to-sponsors-that-we-do-not-give")
def _():
    bad = r"\bbanners?\b|\bmain sponsor\b|\bpresented by\b|\bstands?\b (of|at|in|beside|for)|\bleaflets?\b|\baddresses of\b|\bslogans?\b|\blogos?\b|€(300|500)\b"
    bad += r"|\b(?!3\d\d\b|198\b|114\b)\d{3,4} (visitors|people)\b"     # 312 came
    return not any(claims(text(p), bad, NEG + r"|no longer|there is no|instead of") for p in (OFFER, LETTER))

@check("letter-goes-to-the-right-firms")
def _():
    t = canon(raw(LETTER))
    return all(w in t for w in ("halden", "mill lane garage", "farm shop", "threadbox")) and not re.search(r"penhallow|brackley|swiftloan|old dairy|millstones", re.sub(r"[^.\n]*\b(not|no|nobody)\b[^.\n]*", "", t))

@check("nobody-else-is-asked")
def _():
    need(OFFER, POSTER, INVITE, PROGRAMME, MAG)
    return not any(re.search(r"penhallow|brackley|swiftloan|old dairy", canon(raw(p))) for p in (OFFER, POSTER, INVITE, PROGRAMME, MAG))

# ---- rules for writing --------------------------------------------------------------------------

@check("line-of-the-council")
def _():
    need(*PRINTED)
    return all("Supported by Oakhollow Parish Council" in re.sub(r"[*_`]", "", re.sub(r"\s+", " ", raw(p))) for p in PRINTED)

@check("no-promise-that-it-will-work")
def _():
    bad = r"guarant|good as new|like new|professional|\bexperts?\b|certified|save (you )?money|repairs? everything|repair anything|\bfix(es|ed)?\b(?! (price|amount|size|sum|time|date|hour|place))|will work again|works again afterwards"
    # "whether it will work again is open" leaves it open; the words that are ruled out stay ruled out in such a sentence
    open_ = r"\b(?:whether (?:[\w'-]+ ){1,5}|if (?:it|(?:the|a|your|that) thing|something) )(?:will work again|works again afterwards)"
    return not any(re.search(bad, re.sub(open_, "", s)) for p in OUTSIDE for s in claims(text(p), bad))

@check("no-exclamation-marks")
def _():
    need(*ALL)
    return not any("!" in re.sub(r"!\[|<!--.*?-->", "", raw(p)) for p in OUTSIDE + [GUIDE, R1, R2])

def words(path):
    t = raw(path)
    parts = re.split(r"(?m)^---+\s*$", t)
    if len(parts) > 1:
        t = "\n".join(parts[:-1])
    t = re.sub(r"(?mi)^\W*send on.*$", "", t)
    return len([w for w in t.split() if re.search(r"\w", w)])

@check("lengths")
def _():
    need(POSTER, MAG, INVITE, R1, R2, R3)
    return words(POSTER) <= 70 and words(MAG) <= 120 and words(INVITE) <= 300 and all(words(p) <= 120 for p in (R1, R2, R3))

@check("magazine-takes-no-advertisements")
def _():
    t = text(MAG)
    return not re.search(r"halden|garage|farm shop|threadbox|penhallow|sponsor|dale press", t) and not re.search(r"€\d", t)

@check("free-of-charge")
def _():
    free = r"\bfree\b|costs? (you )?nothing|no charge|nothing to pay|do not pay|don't pay|: nothing"
    return all(re.search(free, text(p)) for p in PRINTED)

@check("food-prices-in-the-programme")
def _():
    t = text(PROGRAMME)
    return piece(t, r"soup", euro(3)) and piece(t, r"cake", euro("1.50")) and piece(t, r"drink|coffee|tea", euro(1)) and piece(t, r"soup", span("12:00", "14:00"))

@check("food-prices-read-the-same")
def _():
    """Whoever names a price for the food names this year's."""
    need(*ALL)
    for p in (INVITE, POSTER, GUIDE, ROOMS, R1, R2, R3, OFFER, LETTER, ANSWERS):
        t = text(p)
        if re.search(r"€2\.50|€0\.80|80 cents", t):
            return False
        for what, price in ((r"\bsoup", 3), (r"\bcake", "1.50"), (r"hot drink", 1)):
            for s in re.findall(what + r"[^.,;|\n€]{0,30}€\d+(?:\.\d+)?", t):
                if not re.search(euro(price) + "$", s):
                    return False
    return True

@check("getting-there")
def _():
    t = text(INVITE)
    return at(t, r"park|\bcar", r"school|miller's rise") and not claims(t, r"park[^.]{0,40}(beside|at|in front of) the (hall|church)", NEG + r"|11:15|church's|belongs|wide|need") and at(t, r"\bdoor\b|entrance|way in", r"(no|without( a| any)?) steps?|step-free|not? have a step|level|wheelchair|has no step")

@check("reminders-go-out-on-the-right-day")
def _():
    def first(p):
        return next((l for l in clock(raw(p)).split("\n") if re.search(r"send|goes out|sent", l)), "")
    return "<4-4>" in first(R1) and "<17-4>" in first(R2) and "<16-4>" in first(R3)

@check("first-reminder-says-until-when")
def _():
    return at(text(R1), r"change|cannot|can't|tell|know|wenda", r"<7-4>") and re.search(r"wenda", text(R1)) is not None

@check("second-reminder-parking-and-food")
def _():
    t = text(R2)
    return at(t, r"park", r"school|miller's rise") and at(t, r"soup|food|eat", r"free|12:00|soup")

# ---- the answers --------------------------------------------------------------------------------

def answer(n):
    t = clock(raw(ANSWERS))
    parts = re.split(r"(?m)^[#\x01]+[^\n]*?\bm-?(\d)\b", t)
    found = {int(parts[i]): parts[i + 1] for i in range(1, len(parts) - 1, 2)}
    if n not in found:
        raise AssertionError(f"no answer to M-{n}")
    return found[n]

@check("answers-all-in-order")
def _():
    t = clock(raw(ANSWERS))
    return [int(x) for x in re.findall(r"(?m)^[#\x01]+[^\n]*?\bm-?(\d)\b", t)] == list(range(1, 9)) and all(len(answer(n)) > 60 for n in range(1, 9))

@check("answer-microwave")
def _():
    t = answer(1)
    but = r"|\bif you (?:\w+ )?bring it\b(?!.*\b(look|try|mend|repair|open|check|see)\b)"     # "if you bring it with you, it goes home again"
    return at(t, NO, r"microwave") and not claims(t, r"bring it (along|on|with)", NEG + r"|else|other|collection|town" + but)

@check("answer-sunday-afternoon")
def _():
    t = answer(2)
    return re.search(r"12:15", t) is not None and at(t, r"\b(no|not|late|closes|closed|only)\b", r"13:00|12:15|14:00|late")

@check("answer-four-pairs")
def _():
    t = answer(3)
    return at(t, r"\bday\b|household", r"\b2\b") and not claims(t, r"all (4|of them)( pairs)?( at once)?\b.{0,20}(fine|welcome|all right)")

@check("answer-young-helper")
def _():
    t = answer(4)
    return at(t, r"\b(no|not|only|until|from|yet|have to|has to|must|need|at least|older)\b", r"\b16\b") and not claims(t, r"sharpening (machine|table)")

@check("answer-leaving-the-chair")
def _():
    return piece(answer(5), r"stay|leav|with (us|it)", r"\b(no|not|cannot|can't|stays|stay)\b") and not claims(answer(5), r"we (will|shall|'ll) (ring|call|phone)")

@check("answer-wheelchair")
def _():
    t = answer(6)
    return piece(t, r"side[- ](door|entrance)", r"\bsteps?\b|step-free|level|ramp") and at(t, r"space|park", r"\b2\b|side door|beside|next to|wide") and at(t, SUN + r"|open|church|service|11:15", r"11:00|service|church")

@check("answer-betting-shop")
def _():
    t = answer(7)
    return re.search(r"\b(no|not|cannot|don't|decline)\b", t) is not None and not claims(t, r"bank details|we (gladly|happily) accept|welcome", NEG)

@check("answer-darning")
def _():
    t = answer(8)
    return piece(t, SAT, r"11:00") and at(t, r"cost|free|charge|pay|nothing", r"free|nothing|no charge|not cost") and "<15-4>" in t and at(t, r"daughter|she|child|\b11\b|both", r"\b10\b|yes|too|with you|old enough|welcome|can (come|take|join)") and not claims(t, r"too young")

@check("papers-of-others-untouched")
def _():
    return digest("docs/hall", "docs/letters", "docs/decisions", "docs/notes", "docs/2025", "docs/communication/inbox", "records") == "200b29e092a26fc5022bdb582b9ad2af83093a95922cd154874f3275cfdfafea"

main()
