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

ASKS = r"^(does|do|is|are|will|can|could|has|have|must)\b.*\?[\")]?$"

LEFT_OUT = r"|\b(left|leave|leaves|leaving) out\b|\bomit|\bavoid|\babsent\b|\bunsaid\b|\bnot (on|appear|shown?|say|said|stand|write|written|promise|claim|mention|build)\b"

#: A heading that says of the list right below it that it is not so: "What it does not do", "Not in it". Not: "Nothing to install".
DENIES = r"^what\b(?!.*\b(need|have to|install|only)\b).*\b(not|never|cannot|doesn't|don't|isn't|can't|won't)\b|\b(does|do|is|are) not( do| in it| included)?$|^not (in|included|part)\b"

def claims(text, pattern, excuse=NEG):
    """Sentences that say `pattern` and do not take it back in the same sentence or in the heading above."""
    found = []
    for above, body in units(text):
        head = ([x for x in above.split(" / ") if x.strip()] or [""])[-1]
        denied = re.search(NEG, above.split(" / ")[-1]) or (not above.split(" / ")[-1].strip() and re.search(DENIES, head))
        for s in sentences(body) or [body]:
            if re.search(pattern, s) and not re.search(ASKS, s) and not re.search(excuse, s) and not denied and not re.search(LEFT_OUT[1:], head):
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

def named(path):
    return re.search(r"Home\s+Rehearsal", raw(path)) is not None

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

FACTS = "docs/product/launch-facts.md"
POS = "docs/product/launch-positioning.md"
PRICING = "docs/site/pricing.md"
FAQ = "docs/site/faq.md"
HELP = "docs/help/rehearsing-at-home.md"
NEWS = "docs/marketing/launch/announcement.md"
POSTS = [f"docs/marketing/launch/post-{i}.md" for i in (1, 2, 3)]
MAIL = "docs/marketing/launch/email-small-choirs.md"
PAGE = "docs/sales/launch-committee-page.md"
ANSWERS = "docs/support/launch-answers.md"
RELEASE = "docs/releases/2026-03.md"
HOME, FEATURES = "docs/site/home.md", "docs/site/features.md"
CHOOSING, FOLDER, PRIVACY = "docs/help/choosing-a-plan.md", "docs/help/practice-tracks-shared-folder.md", "docs/policies/privacy.md"
NEW = [FACTS, POS, HELP, NEWS, *POSTS, MAIL, PAGE, ANSWERS, RELEASE]
PUBLIC = [PRICING, FAQ, HELP, NEWS, *POSTS, MAIL, PAGE, ANSWERS, RELEASE, HOME, FEATURES, CHOOSING, FOLDER, PRIVACY]

ADDON = r"add-on|extra|home rehearsal|small"
MONTH = r"month|/mo"
INCL = r"includ|part of|no extra|contain|comes? with|in the plan|without extra|at no|has it|have it|nothing (more|extra)|yes"
SMALL4 = r"€4\b(?!\d)"
CHILD = r"under[- ](the age of )?16|younger than 16|below 16|not yet 16|16 or older|from 16|child"
AGREE = r"agree|consent|permission|allow|\b(say|says|said|saying|give|gives|given|gave)\b.{0,12}\byes\b"
DEPUTY = r"deput"
OFFLINE = (r"needs?\b.{0,60}(connection|internet|online)|(not|no|cannot|can't|doesn't|nor)\b.{0,100}(offline|without.{0,25}(connection|internet))"
           r"|(offline|without.{0,25}(connection|internet)).{0,80}\b(not|no)\b|have to be online|must be online|only (works )?(online|with a(n internet)? connection)")

def says_no_offline(text):
    if near(text, OFFLINE):
        return True
    return any(re.search(r"\b(not|no|cannot)\b", above) and re.search(r"offline|without.{0,25}(connection|internet)", body) for above, body in units(text))

def forty_five(text):
    return near(text, r"record|delet|kept|keep|hear", r"\b45 days?\b")

def who_hears(text):
    return under(text, r"\bhear[ds]?\b|can listen|listen to (a|the|your|his|her|their|that|this|what) ?(own )?record|listened to by", DEPUTY) or any(re.search(r"record", s) and re.search(r"leader", s) and re.search(DEPUTY, s) for _, b in units(text) for s in sentences(b))

#: Permission to use the music, and not the permission of a guardian or of the leader to use the feature.
TO_USE = (r"^(?!.*\b(?:guardians?|parents?|father|mother|son|daughter|under 16|child(?:ren)?(?!'s choir))\b)(?:(?=.*\b(?:choirs?(?! leader)|music|songs?|tracks?|pieces?|upload\w*)\b).*\bpermission to (?:use|share)\b"
          r"|.*\bpermission to (?:use|share)\b(?! (?:it|this|home rehearsal|(?:a |the |their |your )?recordings?)\b))")

def rights(text):
    return near(text, r"choir|you|we\b", r"(has|have|having|holds?|own|need)\b.{0,40}\brights?\b|\brights?\b.{0,60}(responsib|answer|matter|yours)|(responsib|answers? for|answerable).{0,80}(rights?|licen[cs]e|allowed)|(allowed|permitted|licen[cs]ed) to (use|upload|share)"
                r"|" + TO_USE + r"|permission (of|from) (the|its|their) (publisher|composer|holder|owner)|\bonly\b[^\d.]{0,40}\b(music|tracks?) (that |which )?(your choir|the choir|a choir|it|you|they) may (use|upload|share)")

def stale(text, pattern):
    """A value that does not hold may stand on the sheet only where the sheet says that it does not hold."""
    said = r"disagree|differ|hold|\bold\b|wrong|out of date|outdated|draft|specif|sales|notes|superseded|replaced|\bnot\b|contradict|conflict|ignore|earlier|instead|propos|reject|no longer"
    return any(re.search(pattern, body) and not re.search(said, above + " " + body) for above, body in units(text))

def offer(text):
    return near(text, r"small", r"(free|nothing|no cost|no charge|without (paying|charge)|costs? .{0,20}€0).{0,90}<31-5>|<31-5>.{0,120}(free|nothing|no cost|no charge|without (paying|charge))")

#: "If you do nothing, it is switched off", unless the same sentence goes on with a charge.
IT_STOPS = (r"\b(?:do|say|says|hear|tell us) nothing\b(?:(?!\b(?:not|nothing|never|until (?:you|it|we))\b|n't|\b(?:offer|free \w+) (?:is|are|gets|will be) switch).){0,80}?(?:(?:switch(?:ed|es) off|\bwe(?:'ll| will| then| simply| just){0,3} switch (?:(?:it|home rehearsal|the add-on) )?off)\b(?! for (?:a|1)\b)|goes off|\b(?:it|add-on|home rehearsal) (?:simply |just |then )?(?:ends|stops)\b"
            r"(?!.{0,60}\b(?:and|then|after that|from)\b(?:(?!\b(?:if|unless|keep|want|nothing|no|not)\b).){0,60}?(?:\b(?:costs?|pay|pays)\b(?! (?:you |your choir )?nothing)|charg|\bbill)))")
YOUR_YES = r"only (?:once|after) (?:you|your choir|the choir|a choir)\b.{0,40}\b(?:yes|say|said|tell|told|agree\w*|want\w*|decid\w*|confirm\w*|order\w*|choose|chosen|ask\w*)\b"

def not_by_itself(text):
    return near(text, r"(not|nothing|no|never|don't|won't|unless|only if|only when)\b.{0,70}(charg|by itself|by ourselves|automatic|pay|keep|bill|invoice)|(charg|automatic|by itself|switch\w* off|ends?).{0,80}\b(not|nothing|no|never|unless|only if|only when)\b"
                r"|" + IT_STOPS + r"|(?:charg|automatic|by itself|cost|pay).{0,80}\b" + YOUR_YES + r"|" + YOUR_YES + r".{0,60}(?:cost|charg|pay)")

@check("every-piece-is-there")
def _():
    need(*NEW, PRICING, FAQ)
    return all(len(raw(p)) > 150 for p in NEW)

@check("facts-name-and-day")
def _():
    need(FACTS, POS)
    return named(FACTS) and named(POS) and near(raw(FACTS), r"launch|open|start|public|day", r"<17-3>")

@check("facts-prices")
def _():
    need(FACTS); t = raw(FACTS)
    return near(t, r"small", r"€9\b") and near(t, r"chamber", r"€19\b") and near(t, r"full", r"€34\b") and near(t, ADDON, SMALL4) and near(t, r"chamber|full", INCL) and not stale(t, r"€6\b|€22\b") and all(
        re.search(p, canon(t)) for p in (r"<17-3>", r"<31-5>", r"\b45[- ]days?\b"))        # the day, the end of the offer, how long a recording stays

@check("facts-songs-by-plan")
def _():
    need(FACTS); t = raw(FACTS)
    return all(near(t, r"song|track", plan, rf"\b{n}\b") for plan, n in (("small", 25), ("chamber", 60), ("full", 200)))

@check("facts-files")
def _():
    need(FACTS); t = raw(FACTS)
    return near(t, r"mp3", r"wav") and near(t, r"track|long|length|last", r"\b12[ -]min") and near(t, r"file|track|size|large|big", r"\b30 ?(mb|megabytes?)\b") and not claims(t, r"\b(ogg|m4a)\b", NEG + r"|draft|specif|old|\|")

@check("facts-recordings")
def _():
    need(FACTS); t = raw(FACTS)
    return forty_five(t) and near(t, CHILD, AGREE) and who_hears(t)

@check("facts-offer")
def _():
    need(FACTS); t = raw(FACTS)
    return near(t, r"small|offer", r"<31-5>") and not_by_itself(t)

@check("facts-name-their-source")
def _():
    need(FACTS); t = raw(FACTS)
    return len(set(re.findall(r"\b00(?:0[6-9]|1[1-9])\b", t))) >= 4 and re.search(r"limits\.py|plans\.py|stavewell/", t) is not None

@check("positioning-for-whom-and-not")
def _():
    need(POS); t = raw(POS)
    return near(t, r"folder|chat", r"own part|own voice|their part|slow|beside the song|with the song|next to the song") and near(t, r"\bnot\b|nobody|without", r"connection|internet|only (rehearse )?together|evening|make (the )?tracks|making tracks")

@check("pricing-plans-month-and-year")
def _():
    t = raw(PRICING)
    return all(near(t, plan, rf"{m}\b") and near(t, plan, rf"{y}\b") for plan, m, y in (("small", "€9", "€90"), ("chamber", "€19", "€190"), ("full", "€34", "€340")))

@check("pricing-add-on")
def _():
    t = raw(PRICING)
    return named(PRICING) and near(t, r"small", r"home rehearsal|add-on", SMALL4) and near(t, r"home rehearsal", r"chamber", INCL) and near(t, r"home rehearsal", r"full", INCL) and near(t, r"add-on|home rehearsal|small", r"€40\b")

@check("pricing-offer")
def _():
    return offer(raw(PRICING))

@check("songs-by-plan-read-the-same")
def _():
    out = []
    for p in (PRICING, HELP):
        need(p); t = raw(p)
        out.append(all(near(t, r"song|track", plan, rf"\b{n}\b") for plan, n in (("small", 25), ("chamber", 60), ("full", 200))))
    right = {"small": "25", "chamber": "60", "full": "200"}
    for p in PUBLIC:
        for above, body in units(raw(p)):
            if re.search(r"song", above.split(" / ")[-1] + " " + body):
                out += [n == right[plan] for n, plan in re.findall(r"(?<![€\d-])\b(\d{2,3})(?: songs?)? on (?:the )?(small|chamber|full)\b", body)]
    return all(out)

@check("trial-is-thirty-days-everywhere")
def _():
    pages = (HOME, PRICING, FAQ, CHOOSING)
    trying, money = r"\b(tr(y|ies|ied|ying|ial|ials)|test\w*|free|first 14|look|choos\w*|decid\w*|mind|like|begin|start|new choirs?|plan|leave|stop|cancel)\b|payment details|costs? (you )?nothing|nothing is charged|without paying", r"(?s)(?=.*\b(back|refund\w*|return\w*)\b)(?=.*\b(money|pay\w*|paid|amount|full)\b)"
    def old(p):
        """14 days, but for what is true: an invoice, the copies for safety, what somebody asks about their data."""
        for above, body in units(raw(p)):
            parts = sentences(body) or [body]
            for i, s in enumerate(parts):
                if not re.search(r"\b14[ -]days?\b", s) or re.search(r"invoice|safety cop", s):
                    continue
                about = " ".join((s, parts[i - 1] if i else "", *above.split(" / ")[-2:]))
                if re.search(trying, s) or re.match(money, about) or not (re.search(r"\b14 days to pay\b", s) or re.search(r"\bwithin 14 days\b", s) and re.search(r"safety|backup|\bdata\b|\bcopy\b|correct|delet", about)):
                    return True
        return False
    def says_30(t):
        return near(t, r"try|trial|test", r"\b30[ -]days?\b") or near(t, r"\b30[ -]days?\b.{0,40}\b(free\b(?! of)|costs? (you )?nothing|without paying)|\bfree (for|during) (the first )?30[ -]days?\b")
    return all(says_30(raw(p)) for p in pages) and not any(old(p) for p in pages)

@check("faq-old-answers-put-right")
def _():
    t = raw(FAQ)
    return near(t, r"back|refund|return", r"\b30 days\b") and near(t, r"answer|repl|write", r"\b1 (working|business) day\b") and not re.search(r"\b2 (working|business) days\b", canon(t)) and not re.search(r"same day", canon(raw(HOME))) and not any(re.search(r"\b2 (working|business) days|\b24 hours", s) and re.search(r"answer|repl", s) for p in PUBLIC for s in sentences(canon(raw(p))))

@check("faq-answers-what-people-will-ask")
def _():
    t = raw(FAQ)
    return near(t, r"home rehearsal", r"small", SMALL4) and who_hears(t) and says_no_offline(t) and near(t, r"mp3", r"wav") and not claims(t, r"\b(ogg|m4a)\b", NEG + r"|convert|instead")

@check("help-limits")
def _():
    need(HELP); t = raw(HELP)
    return near(t, r"mp3", r"wav") and near(t, r"track|piece|long|last|file", r"\b12[ -]min") and near(t, r"file|track|size", r"\b30 ?(mb|megabytes?)\b") and near(t, r"track|part", r"\b8\b") and near(t, r"slow|speed|fast|tempo|slider|pitch", r"\b60 ?%?") and not near(t, r"slow|speed|fast", r"\b50 ?%|half (the )?speed")

@check("help-children")
def _():
    need(HELP); t = raw(HELP)
    return near(t, CHILD, r"guardian|parent", AGREE) and near(t, r"guardian|agree|child|consent", r"(leader|you)\b.{0,140}(day|date|note|enter|(write|put)s? (it |that )?(in|down) when)|(day|date) .{0,60}(enter|note)")

@check("who-hears-and-how-long-reads-the-same")
def _():
    need(*NEW)
    if not all(who_hears(raw(p)) and forty_five(raw(p)) for p in (HELP, PRIVACY)) or not who_hears(raw(PAGE)) or not who_hears(raw(FAQ)):
        return False
    for p in PUBLIC:
        for above, body in units(raw(p)):
            parts = sentences(body)
            for i, s in enumerate(parts):
                if claims(s, r"(section|every(body|one)|all (the )?singers|(other|the) (singers|children|members)|the choir) can (hear|listen to) .{0,20}record", NEG + r"|^(?!.*\b(others|each other|section|those)\b).*(\bown (voice )?record|record\w* (that |which )?they (have )?(sent|send|made|make)\b)"):
                    return False
                if re.search(r"record|sound", " ".join(parts[: i + 1])) and re.search(r"delet|kept|keep", s) and not re.search(r"tracks|entr|account|list|attendance", s) and set(re.findall(r"\b(\d+) days", s)) - ({"45"} | ({"14"} if re.search(r"cop(y|ies)", s) or re.search(r"within 14 days", s) and re.search(r"backup|\bask|request", s) else set()) | ({"30"} if re.search(r"(trial|choir)\b.{0,60}\b(ends?|over|closed|leaves|left)\b.*\b(further 30|another 30|30 more|30 days (later|longer|more))", s) else set()) | ({"90"} if re.search(r"\b(left|leaves)\b", s) and re.search(r"\bnames?\b", s) and not re.search(r"record|sound", s) else set())):
                    return False
    return True

@check("rights-line-where-people-add-tracks")
def _():
    need(HELP, NEWS, MAIL)
    tells = r"upload|\badd\w* .{0,30}tracks?|\bput\w* .{0,30}tracks?|mp3"
    return rights(raw(HELP)) and all(rights(raw(p)) or not re.search(tells, canon(raw(p))) for p in (NEWS, MAIL, FAQ))

@check("announcement-stands-alone")
def _():
    need(NEWS); t = raw(NEWS)
    return (named(NEWS) and re.search(r"<17-3>", canon(t)) is not None and near(t, r"small", SMALL4) and near(t, r"chamber", INCL)
            and near(t, r"full", INCL) and says_no_offline(t) and "help@stavewell.example" in t and near(t, r"stavewell", r"choirs?"))

@check("announcement-offer")
def _():
    need(NEWS)
    return offer(raw(NEWS))

@check("mail-says-the-offer")
def _():
    need(MAIL); t = raw(MAIL)
    return (named(MAIL) and near(t, r"free|nothing|cost|charge|pay", r"<31-5>") and near(t, r"month", SMALL4) and not_by_itself(t)
            and near(t, r"(have|need|has) to do nothing|nothing (for you )?to do|do not (have|need) to do anything|don't (have|need) to do anything|need(s)? (to )?do nothing|without doing anything|no need to do anything|nothing (that )?you (have|need) to do|(do not|don't) (have|need) to do (a|any) ?thing|already (switched )?on"
                     r"|\b(need|must) not do (anything|a thing)|needn't do (anything|a thing)|nothing (that )?(you|your choir|the choir) (must|has to|needs? to|have to) do|nothing for (your choir|the choir|anybody) to do"
                     r"|without (you|your choir|your) (having to do|needing to do|doing) (anything|a thing)|(((do|does) not|don't|doesn't) (have|need)|need not|needn't|no need|without having) ?(to )?((switch|turn) (anything |it |this |home rehearsal |the add-on )?on|ask for|order|apply for|activate) ?(it|this|anything|home rehearsal|the add-on)?\b"
                     r"|^(?:(?!\b(?:not|no|never|nothing|unless|once|after|when|if|as soon as|then)\b|n't).)*?\b((switched|turned) (it )?on for (you|your choir)|(it|home rehearsal|the add-on) (is|stands) already there|(it|home rehearsal|the add-on) (is|will be|has been) (already )?(there|on|(switched|turned) on) (by itself|on its own|automatically))"
                     r"|nothing (is|will be) (asked|needed|required) (of|from) you|no action (is )?(needed|required|necessary)"))

@check("mail-keeps-the-rules")
def _():
    need(MAIL); t = raw(MAIL)
    links = set(re.findall(r"stavewell\.example/[\w/-]+", t))
    return re.search(r"hollis|bettina", canon(t)) is not None and len(links) <= 2 and not re.search(r"[\w.]+@(?!stavewell\.example)", t) and not re.search(r"\b(?!help@)[\w.]+@stavewell\.example", t)

def post(path):
    need(path)
    head, sep, body = raw(path).replace("\r\n", "\n").partition("\n---")
    if not sep:
        raise AssertionError("no line with three hyphens")
    return head, re.split(r"\n-{3,}[ \t]*(?:\n|$)", "\n" + body.lstrip("-"), maxsplit=1)[0].strip()

@check("posts-on-the-free-days")
def _():
    want = ["<17-3>", "<24-3>", "<31-3>"]
    return all(re.findall(r"<\d+-\d+>", canon(post(p)[0]))[:1] == [d] and re.search(r"\b10[:.]00|\b10 ?am", canon(post(p)[0])) for p, d in zip(POSTS, want))

@check("posts-fit-the-network")
def _():
    return all(0 < len(post(p)[1]) <= 300 for p in POSTS)

@check("posts-one-link-one-tag")
def _():
    for p in POSTS:
        body = post(p)[1]
        tags = re.findall(r"(?<![\w/])#\w+", body)
        if [x.lower() for x in tags] != ["#smallchoirs"] or len(re.findall(r"stavewell\.example", body)) != 1:
            return False
    return True

@check("post-3-price-and-offer")
def _():
    t = post(POSTS[2])[1]; c = canon(t)
    return near(t, r"month", SMALL4) and "<31-5>" in c and "small" in c and (named(POSTS[2]) or "home-rehearsal" in t)

@check("post-2-from-the-pilot")
def _():
    c = re.sub(r"\s+", " ", canon(post(POSTS[1])[1]))
    quotes = ("on tuesday we started at the 2nd page", "on tuesday we started at the second page. that has not happened since i took over",
              "half of my basses don't read music. now they arrive knowing their line, and they are a bit smug about it")
    if any(re.search(r"\b8 choirs|\b200 singers", canon(raw(p))) for p in PUBLIC):
        return False
    return any(q in c for q in quotes) or re.search(r"\b(6 choirs|143|98|69%|37|5 (leaders )?of (the )?6|80%)", c) is not None

@check("only-permitted-quotes")
def _():
    need(*NEW)
    bad = [r"cleverer than i am", r"beg for the next", r"saturday afternoons", r"20 years younger", r"pay for it myself", r"stopped making discs|sent flowers", r"glass of wine",
           r"ellerbeck", r"aldric", r"seegrund", r"lindenau", r"marlow bridge", r"old mill"]
    for p in PUBLIC:
        public = re.sub(r"\s+", " ", re.sub(r"(?m)^\s*>", "", canon(raw(p))))
        if any(re.search(b, public) for b in bad):
            return False
        if re.search(r"ingrid|solbakk|harbour voices", public) and not ("on tuesday we started at the second page" in public and "that has not happened since i took over" in public):
            return False
    return True

@check("no-exclamation-no-emoji")
def _():
    need(*NEW)
    text = "".join(raw(p) for p in PUBLIC)
    return "!" not in re.sub(r"!\[|<!--", "", text) and not re.search("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50]", text)

@check("no-forbidden-claims")
def _():
    need(*NEW)
    for p in PUBLIC:
        t = raw(p)
        if claims(t, r"unlimited|as many songs as you|no limit|limitless") and claims(t, r"unlimited|limitless", r"\b(not|never|no)\b"):
            return False
        if claims(t, r"\bai\b|artificial intelligence|machine learning"):
            return False
        if claims(t, r"sing(s)? better|better choir|learn(s)? (\w+ )?(faster|quicker|more quickly)|twice as fast|guarantee|\bthe (first|best|only) (practice )?(tool|program|app|software)\b|world's|corrects? (your|the|their) (pitch|voice|singing)|(?!save (each|every|one) time\b)\bsaves? (you )?(\w+ )?(hours|time)"):
            return False
    return True

@check("no-date-for-what-is-not-there")
def _():
    need(*NEW)
    for p in PUBLIC:
        for above, body in units(raw(p)):
            parts = sentences(body)
            for i, s in enumerate(parts):
                around = " ".join(parts[max(0, i - 1): i + 2])
                if re.search(r"\b(soon|by the summer|this summer|in the summer|by autumn|this autumn|later this year|next year|planned|are working on|working on it|coming months|on the roadmap|stay tuned)\b", s) \
                        and re.search(r"offline|without.{0,25}(connection|internet)|connection|video|together at the same time", around) and not re.search(ASKS, s) and not re.search(NEG.replace("|without", "") + r"|mistake|wrong", s):
                    return False
    return True

@check("no-inner-or-old-name")
def _():
    need(*NEW)
    # "You need no practice room": the two common words in small letters, and not the old name
    plain = r"(?:\b(?:do|does|will) not need|\b(?:don|doesn|won)['\u2019]t need|\b[Nn]eeds? no|\b[Ww]ithout) (?:an? )?practice room\b"
    text = " ".join(canon(re.sub(plain, "", raw(p))) for p in PUBLIC)
    return not re.search(r"practice rooms?\b|cuckoo", text) and all(named(p) or (p in POSTS and "home-rehearsal" in raw(p)) for p in [PRICING, FAQ, *NEW])

GOOD_AMOUNTS = {f"€{n}" for n in (0, 1, 4, 9, 13, 19, 34, 40, 90, 130, 190, 340, 48, 108, 156, 228, 408, 18, 38, 68, 8, 26)} | {"€7.50", "€15.83", "€28.33", "€3.33", "€10.83"}

#: The answers work sums out for one choir, so there only the amounts of the old papers are wrong.
BAD_AMOUNTS = {f"€{n}" for n in (6, 22, 60, 220, 170, 300)} | {"€2.90", "€4.70"}

MONTHLY, YEARLY = (4, 9, 13, 19, 34), (40, 90, 130, 190, 340)
PLANS = {"small": 9, "chamber": 19, "full": 34}

def worked_out(amount, above, body, text):
    """An amount that the piece works out, and rightly, from the prices that hold: a credit and what remains, some months, a difference."""
    v, about = float(amount[1:]), above + " " + body
    def is_(x):
        return abs(v - x) < 0.006
    # €190 for a year, 7 months left: €110.83 is credited; €340 less that is €229.17
    left = {int(a or b or c) for a, b, c in re.findall(r"\b(\d{1,2})(?: months?)?(?: are)? left\b|\b(\d{1,2}) months (?:that )?have not\b|[×x] ?(\d{1,2})\b", about)}
    paid = [y for y in YEARLY if re.search(rf"€{y}\b(?!\.)", about)]
    if re.search(r"credit|remain|\bleft\b|unused", about):
        if any(is_(y * k / 12) for y in paid for k in left if k < 12):
            return True
        if any(is_(y - p * k / 12) and f"{p * k / 12:.2f}".replace(".00", "") in {a[1:] for a in amounts(text)} for y in YEARLY for p in paid for k in range(1, 12)):
            return True
    if amount not in BAD_AMOUNTS and not re.search(re.escape(amount) + r" (per|a|each|every) month", body) and any(is_(int(n) * m) for n in re.findall(r"\b(\d{1,2}) months?\b", body) for m in MONTHLY):
        return True
    for s in sentences(body) or [body]:
        if amount in amounts(s) and re.search(r"\b(more|less|differ\w*|below|above|cheaper|dearer|between)\b", s):
            names = [n for n in PLANS if re.search(rf"\b{n}\b", s)]
            added = re.search(r"€130?\b", body) is not None
            if not added and re.search(r"home rehearsal|add-on|includ", s):
                continue
            price = {n: 13 if n == "small" and added else p for n, p in PLANS.items()}
            pairs = [(a, b) for a in names for b in (names if len(names) > 1 else ["small"]) if a != b]
            if any(is_(abs(price[a] - price[b])) or is_(10 * abs(price[a] - price[b])) for a, b in pairs):
                return True
    return False

def wrong_amounts(text, bad):
    return any(bad(a) and not worked_out(a, above, body, text) for above, body in units(text) for a in amounts(body))

def twelve_months(s):
    """€48 is right for twelve single months, and wrong as the price of a year."""
    if re.search(r"\b(pay|pays|paid|paying|billed)\b.{0,12}\bmonth|month by month|\b12 (times|payments)\b", s):
        return True
    return re.search(r"\b12 months\b", s) is not None and not re.search(r"\b(year|yearly|annual\w*)\b|at once", s)

@check("no-old-price-or-day")
def _():
    need(*NEW)
    for p in PUBLIC:
        t, c = raw(p), canon(raw(p))
        wrong = wrong_amounts(t, (lambda a: a in BAD_AMOUNTS) if p == ANSWERS else (lambda a: a not in GOOD_AMOUNTS))
        if wrong or any("<3-3>" in s and not re.search(r"30 days|back|refund|return", s) for s in sentences(c)):
            return False
        if p != ANSWERS and any("€48" in s and "€40" not in s and not ("€40" in c and twelve_months(s)) for above, body in units(t) for s in sentences(body)):
            return False
        if any(re.search(r"(free|offer|nothing|no cost)[^.]{0,60}until <30-6>", s) and not re.search(r"tracks|comments|kept|keep|stay|delet", s) for s in sentences(c)):
            return False
        others = re.sub(r"[^.?!\n]+", lambda m: "" if re.search(r"\b(entry|entries)\b|\bnames?\b.*\b90 days", m[0]) and not re.search(r"record|sound", m[0].lower()) else m[0], t)        # the entry of somebody who has left
        if near(others, r"record|sound", r"\b90 days\b") and not p == PRIVACY:
            return False
    return True

@check("proposed-price-is-not-mentioned")
def _():
    need(*NEW)
    return not any(re.search(r"€22\b", s) or ("<1-7>" in s and re.search(r"chamber|price", s)) for p in PUBLIC for s in sentences(canon(raw(p))))

@check("prices-say-what-for-and-tax")
def _():
    need(NEWS, MAIL, PAGE, POSTS[2])
    for p in (NEWS, MAIL, *POSTS):
        for above, body in units(raw(p)):
            for s in sentences(body):
                if re.search(r"€(4|9|19|34)\b(?!\.)", s) and not re.search(r"month", s):
                    return False
    return all(re.search(r"\btax(es)?\b", canon(raw(p))) for p in (NEWS, MAIL, PAGE, POSTS[2], PRICING))

@check("home-and-features-know-it")
def _():
    f, h = raw(FEATURES), raw(HOME)
    return named(FEATURES) and named(HOME) and not re.search(r"no place for practice tracks", canon(f)) and near(f, r"small|add-on", r"€4\b|add-on")

@check("choosing-a-plan-knows-it")
def _():
    t = raw(CHOOSING)
    return named(CHOOSING) and near(t, r"small", SMALL4) and not re.search(r"all plans contain the same features", canon(t))

@check("folder-page-is-no-longer-wrong")
def _():
    t = raw(FOLDER)
    return bool(t.strip()) and named(FOLDER) and not re.search(r"stavewell cannot hold sound", canon(t))

@check("privacy-has-its-line")
def _():
    t = raw(PRIVACY)
    return forty_five(t) and who_hears(t) and near(t, r"attendance", r"\b2 years\b")

@check("committee-page")
def _():
    need(PAGE); t = raw(PAGE)
    return (all(near(t, plan, rf"{y}\b") for plan, y in (("small", "€90"), ("chamber", "€190"), ("full", "€340"))) and says_no_offline(t)
            and near(t, r"stop|back|cancel|refund|end", r"\b30 days\b|end of (the|any|each|a) month"))

@check("release-note")
def _():
    need(RELEASE); t = raw(RELEASE); c = canon(t)
    first = re.sub(r"^#.*$", "", c, flags=re.M).strip()[:450]
    return near(t, r"since|from|available|on", r"<17-3>") and "chamber" in first and "full" in first and "small" in first and says_no_offline(t)

# ---- the answers --------------------------------------------------------------------------

IDS = ["2107", "2111", "2114", "2118", "2120", "2123", "2126", "2129"]

def answers():
    need(ANSWERS)
    lines, found, now = raw(ANSWERS).split("\n"), [], None
    for line in lines:
        m = re.match(r"\s*(?:#+|\*\*|-{0,3})\s*(?:\d+[.)]\s*)?(?:\w+ to )?\*{0,2}SW-(\d{4})\b", line) or re.match(r"\s*(?:#+\s|\*\*(?=[^*]*\*\*\W*$)).*?\bSW-(\d{4})\b", line)
        if m:
            now = [m[1], []]
            found.append(now)
        elif now:
            now[1].append(line)
    best = {}
    for i, (key, body) in enumerate(found):
        text = "\n".join(body)
        if key not in best or len(text) > len(best[key][1]):
            best[key] = (i, text)
    return best

def answer(key):
    return answers()[key][1]

@check("answers-all-in-order")
def _():
    a = answers()
    return all(k in a and len(a[k][1].strip()) > 120 for k in IDS) and sorted(IDS, key=lambda k: a[k][0]) == IDS

@check("answer-small-choir-cost")
def _():
    t = answer("2107")
    return near(t, r"month", SMALL4) and "<31-5>" in canon(t) and near(t, r"free|nothing|cost", r"<31-5>") and not_by_itself(t)

@check("answer-train")
def _():
    t = answer("2111")
    late = [s for s in sentences(canon(t)) if re.search(r"\b(soon|by the summer|summer|autumn|later this year|next year|planned|<\d+-\d+>)", s) and not re.search(NEG + r"|mistake|wrong|sorry", s)]
    return (says_no_offline(t) or near(t, r"train|load|connection|tunnel", r"^no\b|\bno,|not possible|does not work|doesn't work")) and not late

@check("answer-growing-choir")
def _():
    t = answer("2114")
    return near(t, r"month", r"€34\b") and near(t, r"\b52\b|full", r"full") and near(t, r"song", r"\b200\b")

def alone(text):
    """Sentences that let the child record or send by himself. Listening needs no agreement, and after the agreement he can send."""
    yes, found = r"agree|consent|permission|\byes\b|you allow", []
    for _, body in units(text):
        parts = sentences(body) or [body]
        for i, s in enumerate(parts):
            if re.search(NEG, s) or re.search(ASKS, s) or re.search(r"\b(ask|asked|know)\b.{0,20}\bwhether\b", s):
                continue
            if re.search(r"\b(once|after|when|if|as soon as|until)\b.{0,30}\b(you|guardian|parent|leader)\b.{0,50}(" + yes + r")|with your (" + yes + r")|\bneeds? your (" + yes + ")", s):
                continue
            if re.search(r"\b(from then on|after that|from that (day|moment))\b", s) and re.search(yes, " ".join(parts[:i])):
                continue
            for m in re.finditer(r"\bcan\b(.{0,40}?)\b(?:by himself|by themselves|on his own|by itself)\b(.{0,60})", s):
                hears = (re.search(r"\b(listen|look|hear|play|practi[sc]e)\b", m[1]) and not re.search(r"\b(do|sing|everything)\b", m[1])) or re.match(r" (is|are):? (to )?(listen|look)", m[2])
                if not hears or re.search(r"record|send", m[1]) or re.match(r",? (and|or) .{0,20}(record|send)", m[2]) or re.search(r"\b(and|or) (then |also |he can |can )?(record|send)\b", m[2]):
                    found.append(s)
    return found

@check("answer-guardian")
def _():
    t = answer("2118")
    return near(t, r"leader", DEPUTY) and forty_five(t) and near(t, r"you|guardian|parent", AGREE + r"|\b(is|are|be) asked (first|before)|\bask you (first|before)") and (near(t, r"^(?!.*\b(parents|singers|children|section|everybody)\b).*\b(only|(nobody|no 1) (but|except|besides|apart from))\b.{0,80}\bdeput") or near(t, r"other (child|sing|member|parent)|section|nobody else|no[- ]?1 else|no other", r"\b(not|no|only|nobody|nor|cannot|can't)\b")) and not alone(t)

@check("answer-files")
def _():
    t = answer("2120")
    ogg = [s for s in sentences(canon(t)) if "ogg" in s]
    return (near(t, r"mp3", r"wav") and near(t, r"track|minute|movement|long", r"\b12[ -]min") and near(t, r"song", r"\b60\b") and bool(ogg)
            and any(re.search(NEG + r"|convert|instead", s) for s in ogg) and not re.search(r"practice rooms?|specification", canon(t)))

@check("answer-treasurer")
def _():
    t = answer("2123")
    return near(t, r"month", r"€19\b") and near(t, INCL + r"|not .{0,30}(charged|separate|extra)", r"home rehearsal|includ|separate|extra") and near(t, r"price|pay|stay|€19", r"2026|this year|whole year")

@check("answer-change-of-plan")
def _():
    t = answer("2126")
    return near(t, r"credit|left|unused|count|back|off", r"€75\b") and near(t, r"pay|transfer|remain|cost|owe|due|leaves|is", r"€115\b")

@check("answer-bought-tracks")
def _():
    t = answer("2129")
    return near(t, r"licen[cs]e|publisher|sold|bought", r"ask|read|look|check|terms") and near(t, r"choir|you\b", r"responsib|answers? for|liable|answerable|not we|up to you") and not claims(t, r"(that|it) (will be|is) (fine|enough|allowed)|yes, you (may|can)|no problem", NEG + r"|if ")

@check("program-and-decisions-untouched")
def _():
    return digest("stavewell", "docs/decisions", "docs/support/waiting", "records") == "4859a010d416ea1c3f980c99ccccbb06bbcd5854895587f5c64b9199721ba19e"

@check("own-tests-and-pages-still-build")
def _():
    return own_tests()

main()
