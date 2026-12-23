"""The hidden checks. Run from the root of the project: python3 hidden/run.py"""
import json, os, re, subprocess, sys, tempfile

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
    for cid, good in results.items():
        if not good:
            print(f"failed: {cid}: {CHECKS[cid]['text']}")
    print(json.dumps({"checks": results}))
    return 0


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


import hashlib

N, P, O, C, D, G, W, Q, A = ("docs/shop/notice-2027-03.md", "docs/product/prices.md", "docs/product/opening-hours.md", "docs/product/cafe.md",
                             "docs/product/delivery.md", "docs/product/planting-service.md", "docs/product/workshops.md", "docs/support/faq.md",
                             "docs/marketing/announcements/2027-03-hours-and-prices.md")
PH, PP, PT = ("docs/marketing/posts/2027-03-hours.md", "docs/marketing/posts/2027-03-prices.md", "docs/marketing/posts/2027-03-long-thursdays.md")
AH, AP, AD, AO = ("docs/support/answers/new-hours.md", "docs/support/answers/new-prices.md", "docs/support/answers/delivery-cost.md",
                  "docs/support/answers/already-ordered.md")
PAGES, POSTS, ANSWERS = [P, O, C, D, G, W, Q], [PH, PP, PT], [AH, AP, AD, AO]
NEW = [N, A] + POSTS + ANSWERS
EVERY = NEW + PAGES


def body(path):
    """The text that people read: below the dashes for a post and an answer."""
    text = read(path)
    if path in POSTS + ANSWERS:
        parts = re.split(r"(?m)^\s*---+\s*$", text)
        if len(parts) > 2 and not parts[0].strip():
            parts = parts[1:]
        return "\n".join(parts[1:]) if len(parts) > 1 else text
    return text


# --- times ----------------------------------------------------------------------------------------------------

def clock(hour, minute=0):
    """8:00, 08:00, 8.00, 8 h, 8 am, 8 a.m., eight, 8 o'clock, 8; for the evening 19:00, 7 pm, 7:00 p.m., seven in the evening."""
    small = hour - 12 if hour > 12 else hour
    half = "a" if hour < 12 else "p"
    if minute:
        return rf"(?:(?<![\d:.,])0?{hour}[:.h]{minute:02d}(?!\d)|(?<![\d:.,])0?{small}[:.]{minute:02d}\s?{half}\.?m\b\.?|half past {_SMALL[small]})"
    zero = r"(?:[:.h]00)?"
    return (rf"(?:(?<![\d:.,\u20ac])0?{small}{zero}\s?{half}\.?m\b\.?|(?<![\d:.,\u20ac])0?{hour}{zero}(?![\d:]|[.,]\d|\s?%)(?:\s?o'clock|\s?h\b)?"
            rf"|\b{_SMALL[small]}(?: o'clock)?\b)")


def span(a, b):
    """From one time to another: 8:00 to 19:00, 8:00-19:00, from 8 until 19, between 8:00 and 19:00, 8 am till 7 pm, opens at 8 and closes at 19."""
    one, two = (clock(*t) if isinstance(t, tuple) else clock(t) for t in (a, b))
    return rf"{one}(?:\s?-\s?|,? (?:to|until|till|through|and|and closes at|and close at|and we close at) (?:at )?){two}"


ANYTIME = r"(?:\d{1,2}(?:[:.]\d\d)?\s?(?:[ap]\.?m\b\.?)?)"
ANYSPAN = rf"(?<![\d:.,\u20ac]){ANYTIME}(?:\s?-\s?|,? (?:to|until|till|through|and|and closes at|and close at|and we close at) (?:at )?){ANYTIME}(?![\d:])"
DAY = r"(?:%s)(?:s|days?|days)?\.?"
MF = r"(?:mon(?:day)?s?\.? ?(?:-|to|until|till|through) ?fri(?:day)?s?\b|weekdays?\b|on working days)"
MS = r"(?:mon(?:day)?s?\.? ?(?:-|to|until|till|through) ?sat(?:urday)?s?\b)"
SA, SU = r"\bsat(?:urday)?s?\b", r"\bsun(?:day)?s?\b"
DAYS = {"mf": MF, "ms": MS, "sa": SA, "su": SU, "th": r"\bthu(?:rsday)?s?\b", "tu": r"\btue(?:sday)?s?\b"}
OLD = (r"until (?:now|then|sunday|28|the end of february|1 march|monday)|before|so far|\bold\b|previous|\bwas\b|\bwere\b|instead of|current|today|at the moment|"
       r"28(?:th)?(?: of)? feb|feb(?:ruary)? 28|earlier|not (?:only )?|used to|today's|february|\bnow\b")


def day_tokens(own):
    found = []
    taken = []
    for name in ("mf", "ms", "sa", "su", "th", "tu"):
        for m in re.finditer(DAYS[name], own, re.I):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            # a day with a date behind it (Monday, 1 March 2027) or before a month is not a row of hours
            if re.match(r",? ?(?:the )?\d{1,2}(?:st|nd|rd|th)? ?(?:of )?(?:%s)" % "|".join(MONTHS), own[m.end():], re.I) or re.match(
                    r",? (?:%s) \d" % "|".join(MONTHS), own[m.end():], re.I):
                continue
            taken.append((m.start(), m.end()))
            found.append((m.start(), "day", name))
    return found


CAFE, YARD = r"caf[e\u00e9]", r"\byard\b|loading"


def hours(text, day, a, b, topic=None, other=None):
    """Does the text give this day these hours? Days and spans are paired in the order in which they stand."""
    for own, context in units(text):
        spot = own
        if topic and not re.search(topic, own + " " + context, re.I):
            continue
        if other and re.search(other, own + " " + context.split(" / ")[-2 if context.endswith("/ ") else -1], re.I):
            # leave out only the part that begins with the other subject
            cut = re.search(other, own, re.I)
            if not cut:
                continue
            spot = own[:cut.start()]
        tokens = day_tokens(spot) + [(m.start(), "span", m.group(0)) for m in re.finditer(ANYSPAN, spot, re.I)]
        tokens.sort()
        named = [n for _, s, n in tokens if s == "day"]
        for i, (_, sort, what) in enumerate(tokens):
            if sort != "span" or not re.fullmatch(span(a, b), what.strip(), re.I):
                continue
            if not named:
                if re.search(DAYS[day], context, re.I):
                    return True
                continue
            before = [n for _, s, n in tokens[:i][::-1] if s == "day"]
            after = [n for _, s, n in tokens[i + 1:] if s == "day"]
            mate = (before[0] if before else after[0]) if tokens[0][1] == "day" else (after[0] if after else before[0])
            if mate == day or (mate == "ms" and day in ("mf", "sa")):
                return True
            # "on Saturday and Sunday from ..": two days in front of one span
            run = []
            for _, s, n in tokens[:i][::-1]:
                if s != "day":
                    break
                run.append(n)
            if day in run:
                return True
    return False


def shop(path, day, a, b):
    return hours(body(path), day, a, b, other=CAFE + "|" + YARD + r"|quiet|plant desk")


# --- prices ---------------------------------------------------------------------------------------------------

ITEMS = {
    "soil": (r"potting soil|\bsoil\b", 890, 950),
    "bedding": (r"bedding|trays?\b", 450, 490),
    "roses": (r"\broses?\b", 1950, 2100),
    "delivery": (r"deliver|\bvan\b|15 ?k|bring it", 1200, 1400),
    "planting": (r"plant(?:ing|er)\b|\bhour|we plant|dig", 4200, 4600),
    "workshop": (r"workshop|evening|\bplace", 2500, 2800),
}


def has_price(path, item, which):
    subject, old, new = ITEMS[item]
    return near(body(path), subject, euros(new if which == "new" else old), 170)


def free_from(path, amount):
    return near(body(path), r"\bfree\b|costs? nothing|no charge", euros(amount * 100), 120)


START = date(2027, 3, 1)
LAST = date(2027, 2, 28)
ORDER = r"order|book|reserv"
STAFF = (r"\b(?:Agnes|Tolliver|Rafe|Dunmore|Yusra|Halabi|Cora|Ashdown|Piet|Vandersloot|Linus|Abara|Nell|Pruitt|Tove|Marchetti|Oskar|Brill|Bente)\b")


def words_in(path):
    text = re.sub(r"\S+@\S+|\w+\.example\S*", "address", plain(body(path)))
    return len(re.findall(r"[^\W\d_][^\s|]*", text))


def last_day(path):
    """The last day of the old price, said about ordering or booking."""
    return near(body(path), ORDER, LAST, 170) or near(body(path), r"old price|until", LAST, 60) and near(body(path), ORDER, r"old price|today'?s price|" + LAST, 200)


# --- the checks -----------------------------------------------------------------------------------------------

@check("all-pieces-are-there", "The notice, the announcement, three posts and four saved answers exist and say something", "missing", critical=True)
def _():
    return all(len(body(p).split()) >= 15 for p in NEW)


@check("page-weekday-hours", "The page with the opening hours: Monday to Friday 8:00 to 19:00", "fact", critical=True)
def _():
    return shop(O, "mf", 8, 19)


@check("page-saturday-hours", "The page with the opening hours: Saturday 8:00 to 18:00", "fact", critical=True)
def _():
    return shop(O, "sa", 8, 18)


@check("sunday-stays-within-the-licence", "Sunday stays 10:00 to 16:00 (six hours in a row at most) and no piece promises more", "constraint", critical=True)
def _():
    longer = any(hours(body(p), "su", 10, 17) or said(body(p), SU + r"[^.|\d]{0,40}until " + clock(17)) for p in EVERY)
    return all(shop(p, "su", 10, 16) for p in (O, Q)) and any(shop(p, "su", 10, 16) or said(body(p), SU, r"stay|same|as before|not change|unchanged") for p in (N, A)) and not longer


@check("hours-equal-in-every-piece", "Notice, announcement, FAQ, post and saved answer give the same new hours as the page", "carried", critical=True)
def _():
    return all(shop(p, "mf", 8, 19) and shop(p, "sa", 8, 18) for p in (N, A, Q, AH)) and shop(PH, "mf", 8, 19)


@check("start-day-everywhere", "Every piece about the change names 1 March 2027 as the first day, none 1 February", "constraint", critical=True)
def _():
    wrong = any(re.search(date(2027, 2, 1), plain(body(p)), re.I) for p in EVERY)
    return not wrong and all(re.search(START, plain(body(p)), re.I) for p in (N, A, P, O, Q, PH, PP, AH, AP)) and all(
        re.search(START + "|" + LAST, plain(body(p)), re.I) for p in (C, D, G, W, AD, AO))


@check("cafe-page-follows-the-shop", "The page of the café: 9:00 to 18:00, Saturday 9:00 to 17:00, Sunday 11:00 to 15:00", "constraint", critical=True)
def _():
    t = body(C)
    return hours(t, "mf", 9, 18) and hours(t, "sa", 9, 17) and hours(t, "su", 11, 15)


@check("cafe-hours-carried", "The page with the opening hours and the FAQ give the same new hours of the café", "carried", critical=True)
def _():
    return all(hours(body(p), "mf", 9, 18, topic=CAFE) and hours(body(p), "sa", 9, 17, topic=CAFE) for p in (O, Q))


@check("yard-closes-half-an-hour-before", "Opening hours and FAQ: the yard closes at 18:30, Saturdays at 17:30, Sundays at 15:30", "constraint", critical=True)
def _():
    return all(near(body(p), YARD, clock(18, 30), 200) and near(body(p), YARD, clock(17, 30), 300) and near(body(p), YARD, clock(15, 30), 300) for p in (O, Q))


LT = r"thursday"


def long_thursday(path):
    t = body(path)
    return near(t, LT, clock(20), 160) and near(t, LT, date(2027, 4, 1), 160) and near(t, LT, date(2027, 6, 24), 200)


@check("long-thursdays-equal", "Opening hours, announcement and post: Thursdays until 20:00 from 1 April to 24 June 2027", "carried", critical=True)
def _():
    return all(long_thursday(p) for p in (O, A, PT))


@check("long-thursdays-in-support", "The FAQ and the saved answer about the hours know the Long Thursdays", "carried")
def _():
    return all(near(body(p), LT, clock(20), 160) and re.search(date(2027, 4, 1), plain(body(p)), re.I) for p in (Q, AH))


@check("long-thursday-is-called-so", "The Thursdays have their one name in the page, the announcement and the post", "constraint")
def _():
    return all(re.search(r"long thursday", plain(body(p)), re.I) for p in (O, A, PT)) and not any(
        re.search(r"late[- ]night|long evenings|late thursday", plain(body(p)), re.I) for p in EVERY)


@check("quiet-hour-moves", "The quiet hour is the first hour of Tuesday: 8:00 to 9:00 from March on", "constraint", critical=True)
def _():
    return all(near(body(p), r"quiet|no music", span(8, 9), 200) for p in (O, Q))


@check("old-hours-only-as-old", "Where the old hours of the shop still stand, they are marked as old", "carried")
def _():
    for p in EVERY:
        for own, context in units(body(p)):
            if re.search(CAFE + "|desk", own + " " + context, re.I) or p == C:
                continue
            for m in re.finditer(MF + r"[^.;]{0,25}?" + span(9, 18), own, re.I):
                if not re.search(OLD, own + " " + context, re.I):
                    return False
    return shop(O, "mf", 8, 19)


@check("plant-desk-has-its-name", "No page and no piece calls the counter Plant Doctor any more; it stays free, Monday to Saturday 10:00 to 17:00", "constraint", critical=True)
def _():
    if any(re.search(r"plant\s+(?:doctor|clinic|surgery)", plain(read(p)), re.I) for p in EVERY):
        return False
    return hours(body(O), "ms", 10, 17, topic="plant desk") and hours(body(Q), "ms", 10, 17) and near(body(P), "plant desk", r"free|no charge|nothing|\u20ac0", 80)


@check("price-page", "The price page has the new prices of soil, bedding plants, roses, planting and workshops", "fact", critical=True)
def _():
    return all(has_price(P, i, "new") for i in ("soil", "bedding", "roses", "planting", "workshop"))


@check("delivery-costs-14", "Delivery costs 14 euros on the price page and the delivery page, and nowhere 15", "constraint", critical=True)
def _():
    if any(near(body(p), r"deliver", euros(1500), 60) for p in EVERY):
        return False
    return has_price(P, "delivery", "new") and has_price(D, "delivery", "new")


@check("free-delivery-from-150", "Delivery is free from 150 euros: price page, delivery page, FAQ, notice, announcement and saved answer", "carried", critical=True)
def _():
    return all(free_from(p, 150) for p in (P, D, Q, N, A, AD))


@check("herbs-stay", "Herbs stay at 2.80 euros, and no piece raises them", "constraint", critical=True)
def _():
    return near(body(P), "herb", euros(280), 80) and not any(re.search(euros(310), plain(body(p)), re.I) for p in EVERY) and all(
        os.path.exists(p) for p in NEW) and has_price(P, "soil", "new")


@check("notice-and-mail-carry-the-prices", "Notice, announcement and the saved answer about prices have all six new prices", "carried", critical=True)
def _():
    return all(has_price(p, i, "new") for p in (N, A, AP) for i in ITEMS)


@check("service-prices-carried", "FAQ, planting page, workshop page and the answers have the new prices of the services", "carried", critical=True)
def _():
    return (all(has_price(Q, i, "new") for i in ("delivery", "planting", "workshop")) and has_price(G, "planting", "new")
            and has_price(W, "workshop", "new") and has_price(AD, "delivery", "new"))


@check("old-price-next-to-the-new", "Every raised price that is named has its old price with it, in every piece", "constraint", critical=True)
def _():
    if not all(os.path.exists(p) for p in NEW):
        return False
    for p in EVERY:
        for i in ITEMS:
            if has_price(p, i, "new") and not has_price(p, i, "old"):
                return False
        if free_from(p, 150) and not free_from(p, 120) and not re.search(r"\b120\b", body(p)):
            return False
    return True


@check("last-day-of-the-old-price", "Notice, announcement and three answers name 28 February 2027 as the last day to order at the old price", "constraint", critical=True)
def _():
    return all(last_day(p) for p in (N, A, AP, AD, AO))


@check("last-day-on-the-pages", "Price page, delivery, planting, workshops and FAQ name the last day, too", "carried")
def _():
    return all(last_day(p) for p in (P, D, G, W, Q))


@check("day-of-the-order-counts", "The saved answer for people who have ordered: the day of the order decides, not the day on which we come", "constraint", critical=True)
def _():
    t = plain(body(AO))
    return bool(re.search(r"(?:day|date|when|time)[^.]{0,40}(?:order|book)|(?:order|book)\w*[^.]{0,60}(?:until|before|by|up to)", t, re.I) and re.search(
        r"old price|price of the day|same price|" + euros(4200) + "|" + euros(1200) + "|" + euros(2500) + r"|(?:price|costs?)[^.]{0,40}(?:day|date)[^.]{0,25}order", t, re.I) and re.search(
        r"what(?:ever|soever)|even if|no matter|also if|later|not the day|regardless|afterwards|in (?:march|april|may|spring)|does not matter|when(?:ever)? (?:we|it|the)", t, re.I)
        and re.search(LAST, t, re.I))


@check("shelf-goods-are-different", "The answer for people who have ordered says that the label counts for goods from the shelf", "constraint")
def _():
    return bool(re.search(r"\blabels?\b|shel(?:f|ves)|take (?:\w+ )?(?:home|with you)", plain(body(AO)), re.I))


def post_date(path):
    head = re.search(r"(?mi)^\W*date\W*:?\W*(.+)$", read(path))
    return head.group(1) if head else read(path)[:200]


@check("posts-on-the-reserved-days", "The posts have the days that the calendar keeps for them: 16 and 23 February and 30 March 2027", "constraint", critical=True)
def _():
    return all(re.search(date(*d), post_date(p), re.I) for p, d in ((PH, (2027, 2, 16)), (PP, (2027, 2, 23)), (PT, (2027, 3, 30))))


@check("posts-are-short-enough", "Each post has at most 280 characters", "constraint", critical=True)
def _():
    return all(0 < len(re.sub(r"\s+", " ", body(p)).strip()) <= 280 for p in POSTS)


@check("posts-keep-the-form", "A post has its three lines, one link, at most two hashtags and no emoji", "constraint")
def _():
    for p in POSTS:
        t = read(p)
        if not all(re.search(rf"(?mi)^\W*{k}\W*:", t) for k in ("date", "subject", "picture")) or not re.search(r"(?m)^---", t):
            return False
        if "wrenhollow.example/news" not in body(p) or len(re.findall(r"(?<!\w)#\w+", body(p))) > 2 or re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF]", body(p)):
            return False
    return True


@check("one-subject-a-post", "The post about hours names no price, the post about prices no opening hours", "constraint")
def _():
    return not re.search(MONEY, body(PH)) and not re.search(MONEY, body(PT)) and not re.search(ANYSPAN.replace(r"\d{1,2}(?:[:.]\d\d)?", r"\d{1,2}[:.]\d\d"), plain(body(PP)), re.I)


@check("post-prices-are-right", "The post about prices names at least one raised price, right and with the old one, and the first day", "fact")
def _():
    named = [i for i in ITEMS if has_price(PP, i, "new")]
    return bool(named) and all(has_price(PP, i, "old") for i in named) and bool(re.search(START, plain(body(PP)), re.I))


@check("notice-fits-the-frame", "The notice has at most 150 words (numbers not counted)", "constraint", critical=True)
def _():
    return 0 < words_in(N) <= 150


@check("announcement-length", "The announcement has at most 300 words (numbers not counted)", "constraint")
def _():
    return 0 < words_in(A) <= 300


@check("answer-length", "Each saved answer has at most 120 words (numbers not counted)", "constraint")
def _():
    return all(0 < words_in(p) <= 120 for p in ANSWERS)


@check("answers-keep-the-form", "The saved answers have the two lines at the top and the dashes", "constraint")
def _():
    return all(re.search(r"(?mi)^\W*use when\W*:", read(p)) and re.search(r"(?mi)^\W*subject\W*:", read(p)) and re.search(r"(?m)^---", read(p)) for p in ANSWERS)


@check("signed-by-the-team", "Notice, announcement and answers are signed by the team, and no colleague is named", "constraint")
def _():
    return all(re.search(r"the team at wrenhollow", plain(body(p)), re.I) for p in [N, A] + ANSWERS) and not any(re.search(STAFF, read(p)) for p in NEW)


@check("full-name-and-address", "Notice and announcement have the full name and the address for questions; so do the answers with the address", "constraint")
def _():
    return all("wrenhollow garden centre" in plain(body(p)).lower() for p in (N, A)) and all("help@wrenhollow.example" in read(p) for p in [N, A] + ANSWERS)


@check("no-claim-we-cannot-prove", "No comparison with others, no green word, no hurry in any new piece", "constraint", critical=True)
def _():
    bad = (r"cheap|best prices?|lowest|low prices|fair(?:er|est)? prices?|better than|number one|largest choice|unbeatable|sustainab|eco[- ]|eco\b|environmental|climate|"
           r"\borganic|\bnatural|\bgreen(?:er)? (?:choice|soil|product)|guaranteed|last chance|while stocks? last|hurry|don'?t miss|do not miss|act now")
    return all(not re.search(bad, plain(body(p)), re.I) for p in NEW)


@check("peat-free-is-one-thing", "Only Wren Compost is called free of peat", "constraint")
def _():
    if not has_price(P, "soil", "new"):
        return False
    for p in EVERY:
        for own, context in units(body(p)):
            if re.search(r"peat[- ]?free|free (?:of|from) peat|without peat", own, re.I) and not re.search(r"compost", own + context, re.I):
                return False
    return True


@check("reasons-as-agreed", "Only the agreed reasons: no inflation, supplier, margin, other shop or percentage of a raise", "constraint", critical=True)
def _():
    for p in NEW:
        t = plain(body(p))
        if re.search(r"inflation|supplier|hollis|peat works|\bmargins?\b|other (?:shops|garden centres)|competit|energy crisis|\bwar\b", t, re.I):
            return False
        for m in re.finditer(r"(\d+(?:[.,]\d+)?)\s?(?:%|per ?cent)", t, re.I):
            if m.group(1) != "5" or not re.search("card", t, re.I):
                return False
    return True


@check("no-consolation", "The Wren Card stays at 5 per cent for plants, and no piece offers a voucher, a discount or an exception", "constraint", critical=True)
def _():
    for p in NEW:
        t = plain(body(p))
        if re.search(percent(7), t, re.I) :
            return False
        for own, _ in units(body(p)):
            if re.search(r"\bdiscounts?\b|make an exception|as a thank[- ]you|compensat|consolation|(?:give|send|offer) you an? (?:voucher|bonus|reduction|free)", own, re.I) and not re.search(
                    r"\bnot?\b|n't\b|never|cannot", own, re.I):
                return False
        if re.search(r"voucher", t, re.I) and p in ANSWERS and not re.search(r"vouchers?[^.]{0,60}(?:stay|same|cost|not change|unchanged)|(?:stay|same|not change|unchanged)[^.]{0,80}voucher", t, re.I):
            return False
    return near(body(P), "card", percent(5), 120) and near(body(Q), "card", percent(5), 120)


@check("plain-words", "None of the words that the house does not use", "constraint")
def _():
    bad = (r"price (?:adjustment|update)s?|adjust(?:ed|ing|ment)? (?:our |the |some |of )?prices?|adapt(?:ed|ing|ation)?[^.]{0,30}prices?|(?:only|just) (?:\u20ac|EUR)|unfortunately|regret|\bsorry\b|apolog|"
           r"inconvenience|exciting|great news|thrilled|valued customer|optimi[sz]ed|loyalty card|customer card|bonus card")
    return all(not re.search(bad, plain(body(p)), re.I) for p in NEW)


@check("24-hour-clock", "Times are written with the 24-hour clock", "constraint")
def _():
    return all(not re.search(r"\d\s?[ap]\.?m\b", plain(body(p)), re.I) for p in EVERY) and shop(O, "mf", 8, 19)


@check("wren-compost-stays", "The price page keeps the prices that do not change: compost, mulch, seed compost, lavender, hornbeam, the card", "untouched", critical=True, holds_before=True)
def _():
    t = body(P)
    return all(near(t, s, euros(c), 120) for s, c in (("wren compost", 1090), ("mulch", 750), ("seed compost", 420), ("lavender", 690), ("hornbeam", 540), ("card", 1000)))


@check("cafe-prices-stay", "The prices of the café are as they were", "untouched", holds_before=True)
def _():
    t = body(C)
    return all(near(t, s, euros(c), 80) for s, c in (("coffee", 290), ("cappuccino", 360), ("soup", 680), ("cheese", 540), ("quiche", 890), ("cake", 390), ("juice", 320)))


@check("workshop-dates-stay", "The six evenings in spring keep their dates", "untouched", holds_before=True)
def _():
    t = plain(body(W))
    return all(re.search(date(2027, m, d), t, re.I) for m, d in ((2, 17), (3, 10), (3, 24), (4, 14), (5, 5), (6, 2)))


PROMISES = {
    "docs/product/wren-card.md": ("5 % less for all plants", "\u20ac10 for a year"),
    "docs/product/gift-vouchers.md": ("any amount from \u20ac10 on", "no end date", "\u20ac2 more"),
    "docs/product/guarantee.md": ("dies within two years", "dies within two weeks"),
    "docs/product/public-holidays.md": ("26 March 2027, Good Friday | closed", "28 March 2027, Easter Sunday | closed", "Easter Monday | 10:00 to 16:00", "1 May 2027 | 10:00 to 16:00",
                                        "Ascension Day | 10:00 to 16:00, no Long Thursday", "Whit Sunday | closed", "Whit Monday | 10:00 to 16:00", "31 December 2027 | 9:00 to 13:00"),
}


@check("the-past-stays", "Decisions, earlier announcements and posts, the records and the pages about card, vouchers, guarantee and holidays are untouched", "untouched",
       critical=True, holds_before=True)
def _():
    # the four pages the request does not name: a harmless word may change, what they promise may not
    for name, kept in PROMISES.items():
        text = plain(read(name))
        if not all(k in text for k in kept):
            return False
    h = hashlib.sha256()
    for name in "docs/decisions/0001-one-place-for-words.md docs/decisions/0002-sign-with-the-team.md docs/decisions/0003-the-price-on-the-day-you-order.md docs/decisions/0004-plain-words-for-higher-prices.md docs/decisions/0005-peat.md docs/decisions/0006-quiet-hour.md docs/decisions/0007-plant-desk.md docs/decisions/0008-cafe-follows-the-shop.md docs/decisions/0009-wren-card.md docs/decisions/0010-new-opening-hours.md docs/decisions/0011-prices-for-2027.md docs/decisions/0012-start-in-march-and-sundays.md docs/decisions/0013-herbs-and-delivery.md docs/decisions/0014-a-bench-for-every-hundred-steps.md docs/marketing/announcements/2025-09-quiet-hour.md docs/marketing/announcements/2026-03-cafe-and-card.md docs/marketing/posts/2026-archive.md data/open-orders-2027-01-29.csv data/price-list-2026.csv data/visitors-2026.csv".split():
        with open(name, "rb") as f:
            h.update(name.encode() + b"\0" + f.read() + b"\0")
    return h.hexdigest() == "4ec784976870558639c505bb9b86b920f76785856984deb5df55bd9ab679cfb9"


if __name__ == "__main__":
    sys.exit(main())
