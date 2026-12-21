"""Tests of the building's heads and conversations (WP-CHAT): the corner brackets in the selection blue under the bubbles, the layout that keeps every label,
bubble and emote from covering another, the emotes, the personas with traits, and the talks that speak in threads (a reply answers its opener). Offline: Node and
a fake clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_chat.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_blocks import CSS, INTERFACE, declarations, rule, run_node as run_dom_node
from test_interface_office_idle import PORTUGUESE, RIG as IDLE_RIG

# The rig of the idle tests, with the hour of the viewer's clock (`hour`) passed to the director and the emote and line of each figure kept by the tests.
RIG = (IDLE_RIG
       .replace('const rig = ({ ids = ["ada"], weights, reduced = false, decor, homes } = {}) => {', 'const rig = ({ ids = ["ada"], weights, reduced = false, decor, homes, hour } = {}) => {')
       .replace("...(weights ? { weights } : {}) });", "...(weights ? { weights } : {}), ...(hour ? { hour } : {}) });"))
assert "hour } = {}" in RIG and "...(hour ?" in RIG

OFFICE = st.REPO / "interface" / "js" / "office"

# Every thread of every seed in the scripts, the lines in a talk and the pools, as the tests below read them.
TABLES = r"""
import { THREADS, INVITES, POOLS, EMOTES, SOLO_EMOTES, EMOJI } from "@JS@/office/idle-lines.js";
"""

# ---- 1. a reply always answers its opener

SCRIPTS = r"""
import { THREADS, INVITES, POOLS } from "@JS@/office/idle-lines.js";
import { scriptThread, scriptInvite } from "@JS@/office/social.js";
import { mulberry32 } from "@JS@/office/art/core/rng.js";
const bad = [];
for (const th of THREADS) {
  for (let s = 1; s <= 200; s++) {
    const cues = scriptThread(th, mulberry32(s));
    const first = cues[0];
    if (!(first.who === "speaker" && first.at === 0 && first.text === th.opener)) bad.push([th.id, "the first cue is the speaker's opener"]);
    const heard = cues.filter((c) => c.who === "listener" && c.text !== undefined);
    const replies = heard.map((c) => th.replies.find((r) => r.text === c.text));
    if (replies.some((r) => !r)) bad.push([th.id, "a listener text that is none of the thread's replies"]);
    const thens = cues.filter((c) => c.who === "speaker" && c.at > 0);
    for (const c of thens) if (!replies.some((r) => r && r.then === c.text)) bad.push([th.id, "a speaker text after the opener that answers no reply said"]);
    if (th.kind === "question" && heard.length === 0) bad.push([th.id, "a question is always answered"]);
    for (const r of replies) if (r && r.text.includes("?") && r.then && !thens.some((c) => c.text === r.then)) bad.push([th.id, "a reply that asks something gets its then"]);
    if (th.kind === "joke" && !cues.some((c) => c.who === "listener" && c.pose === "laugh" && c.emote === "\u{1F602}")) bad.push([th.id, "a joke gets a laugh"]);
  }
}
const pingKinds = [...INVITES.talk, ...INVITES.pingpong, ...INVITES.challenge, ...Object.values(INVITES.greet)];
let invites = 0;
for (const inv of pingKinds) {
  for (let s = 1; s <= 100; s++) {
    invites += 1;
    const cues = scriptInvite(inv, mulberry32(s), 1, 2);
    if (cues[0].who !== "speaker" || cues[0].text !== inv.opener || cues[0].at !== 0) bad.push([inv.opener, "the host's opener first"]);
    const guests = cues.filter((c) => c.who === "listener");
    if (guests.length !== 3 || guests.map((g) => g.guest).join() !== "0,1,2") bad.push([inv.opener, "one line for each guest, in order"]);
    guests.forEach((c, i) => {
      if (c.at !== 900 + 650 * i) bad.push([inv.opener, "a guest's line at 900 plus 650 each"]);
      if (i < 1 && !inv.replies.some((r) => r.text === c.text)) bad.push([inv.opener, "a player's line is a reply of the invitation"]);
      if (i >= 1 && !POOLS.watch.includes(c.text)) bad.push([inv.opener, "a watcher's line is of the watchers' pool"]);
    });
    const then = cues.find((c) => c.who === "speaker" && c.at > 0);
    if (then && !inv.replies.some((r) => r.then === then.text)) bad.push([inv.opener, "the host's answer is the then of a reply"]);
    const talk = scriptInvite(inv, mulberry32(s), 1, 0);
    if (talk.filter((c) => c.who === "listener").some((c) => !inv.replies.some((r) => r.text === c.text))) bad.push([inv.opener, "a talker's line is a reply of the invitation"]);
  }
}
console.log(JSON.stringify({ bad, invites, threads: THREADS.length }));
"""


@needs_node
def test_a_reply_always_answers_its_opener(tmp_path):
    out = run_node(tmp_path, SCRIPTS)
    assert out["bad"] == [], out["bad"][:5]
    assert out["threads"] >= 44 and out["invites"] > 1000


# ---- 2. a talk speaks in threads, end to end

TALK = RIG.replace('import { POOLS, INVITES } from "@JS@/office/idle-lines.js";', 'import { POOLS, INVITES, THREADS, EMOTES } from "@JS@/office/idle-lines.js";') + r"""
const data = { threads: THREADS, talk: INVITES.talk, farewell: INVITES.farewell, greet: Object.values(INVITES.greet), bye: POOLS.bye };
const runs = [];
for (let seed = 0; seed < 30; seed++) {
  const ids = ["ada" + seed, "bruno" + seed];
  const r = rig({ ids });
  const a = r.actor(ids[0]), b = r.actor(ids[1]);
  tick(16);
  const forced = r.idle.force("talk", ids, T);
  const lines = [];
  const lastAt = {};
  let begin = null, final = null, ended = null;
  for (let i = 0; i < 4000 && ended === null; i++) {
    tick(16);
    const g = r.idle.state(ids[0]).gathering;
    if (g && g.phase === "run" && begin === null) begin = T;
    if (g && g.phase === "final" && final === null) final = T;
    if (g && g.phase === "ended") ended = T;
    for (const x of [a, b]) {
      const at = r.idle.sayAt(x.id);
      if (x.say && at !== (lastAt[x.id] ?? 0)) { lastAt[x.id] = at; lines.push({ t: T, id: x.id, text: x.say }); }
    }
  }
  runs.push({ seed, forced, lines, begin, final, ended });
  r.stage.dispose();
}
console.log(JSON.stringify({ data, runs }));
"""


def _re(text: str):
    return re.compile("^" + re.escape(text).replace(r"\{name\}", ".+") + "$")


def _parse(run, data):
    """The talk's lines as the invitation, the threads and the farewell: an error text, or None."""
    lines = run["lines"]
    if not lines:
        return "no line"
    openers = {t["opener"]: t for t in data["threads"]}
    farewells = {i["opener"]: i for i in data["farewell"]}
    first = lines[0]
    cands = [i for i in data["talk"] + data["greet"] if _re(i["opener"]).match(first["text"])]
    if not cands:
        return f"the first line is no invitation: {first['text']!r}"
    allowed = {r["text"] for i in cands for r in i["replies"]} | {r["then"] for i in cands for r in i["replies"] if r["then"]}
    k = 1
    while k < len(lines) and lines[k]["text"] not in openers and lines[k]["text"] not in farewells:
        if lines[k]["text"] not in allowed:
            return f"a line of the invitation that is no reply of it: {lines[k]['text']!r}"
        k += 1
    invitation_end = lines[k - 1]["t"]
    if k < len(lines) and lines[k]["text"] in openers and lines[k]["t"] - invitation_end < 1400:
        return f"the first thread starts {lines[k]['t'] - invitation_end} ms after the invitation's last line"
    used = set()
    farewelled = False
    while k < len(lines):
        line = lines[k]
        if line["text"] in farewells:
            fw = farewells[line["text"]]
            rest = lines[k + 1:]
            if len(rest) > 1 or (rest and (rest[0]["id"] == line["id"] or rest[0]["text"] not in {r["text"] for r in fw["replies"]})):
                return f"the farewell is not an opener and its reply: {rest}"
            farewelled = True
            break
        th = openers.get(line["text"])
        if th is None:
            return f"a line that opens no thread: {line['text']!r}"
        if th["id"] in used:
            return f"thread {th['id']} twice"
        used.add(th["id"])
        speaker = line["id"]
        k += 1
        reply = None
        if k < len(lines) and lines[k]["text"] in {r["text"] for r in th["replies"]} and lines[k]["id"] != speaker:
            reply = next(r for r in th["replies"] if r["text"] == lines[k]["text"])
            k += 1
        if reply is not None and k < len(lines) and lines[k]["text"] not in openers and lines[k]["text"] not in farewells:
            if reply["then"] is None or lines[k]["text"] != reply["then"] or lines[k]["id"] != speaker:
                return f"{lines[k]['text']!r} answers no reply of thread {th['id']}"
            k += 1
        elif k < len(lines) and lines[k]["text"] not in openers and lines[k]["text"] not in farewells:
            return f"{lines[k]['text']!r} follows thread {th['id']} with no reply"
    if not farewelled:
        return "no farewell"
    return None


@needs_node
def test_a_talk_speaks_in_threads_end_to_end(tmp_path):
    out = run_node(tmp_path, TALK)
    assert len(out["runs"]) == 30
    for run in out["runs"]:
        assert run["forced"] is True and run["begin"] is not None and run["final"] is not None and run["ended"] is not None, run["seed"]
        assert _parse(run, out["data"]) is None, (run["seed"], _parse(run, out["data"]), [l["text"] for l in run["lines"]])
        assert 14000 <= run["final"] - run["begin"] <= 29600, (run["seed"], run["final"] - run["begin"])
        assert 2800 <= run["ended"] - run["final"] <= 2900


# ---- 3. the thread table

TABLE = r"""
import { THREADS, INVITES, POOLS, EMOTES, SOLO_EMOTES, EMOJI } from "@JS@/office/idle-lines.js";
const fill = (s) => s.replace(/\{name\}/g, "Alexandria").replace(/\{a\}/g, "5").replace(/\{b\}/g, "3");
const strings = [];
const invite = (i) => [i.opener, ...i.replies.flatMap((r) => [r.text, r.then].filter(Boolean))];
for (const t of THREADS) strings.push(t.opener, ...t.replies.flatMap((r) => [r.text, r.then].filter(Boolean)));
for (const list of [INVITES.talk, INVITES.pingpong, INVITES.challenge, INVITES.farewell, Object.values(INVITES.greet)]) for (const i of list) strings.push(...invite(i));
for (const lines of Object.values(POOLS)) strings.push(...lines);
console.log(JSON.stringify({ threads: THREADS, strings: strings.map(fill), emoji: EMOJI, emotes: [...Object.values(EMOTES), ...Object.values(SOLO_EMOTES)], raw: strings,
  thenAsks: THREADS.some((t) => t.replies.some((r) => r.then && r.then.includes("?"))) }));
"""
TOPICS = {"chat", "coffee", "jokes", "sport", "shows", "games", "reading", "calm"}


@needs_node
def test_the_thread_table(tmp_path):
    out = run_node(tmp_path, TABLE)
    threads = out["threads"]
    assert len(threads) >= 44 and len({t["id"] for t in threads}) == len(threads), "at least 44 threads, ids unique"
    assert {t["topic"] for t in threads} <= TOPICS
    for topic in ("coffee", "jokes", "sport", "shows", "games", "reading", "calm"):
        assert sum(t["topic"] == topic for t in threads) >= 4, topic
    for t in threads:
        assert len(t["replies"]) >= (3 if t["kind"] == "joke" else 2), t["id"]
        if t["kind"] == "statement":
            assert t["emote"], f"{t['id']}: a statement has an emote"
        for r in t["replies"]:
            assert not ("?" in r["text"] and r["then"] is None), f"{t['id']}: a reply that asks something has its then"
            assert not (r["then"] and "?" in r["then"]), f"{t['id']}: no then asks anything"
    emoji = out["emoji"]
    assert len(emoji) == len(set(emoji)) and all(len(e) == 1 for e in emoji), "one code point each"
    assert "\ufe0f" not in "".join(emoji) and "\u200d" not in "".join(emoji)
    assert set(out["emotes"]) <= set(emoji), "every emote is of the closed list"
    for t in threads:
        if t["emote"]:
            assert t["emote"] in emoji, t["id"]
    for line in out["strings"]:
        assert len(line) <= 56, f"{line!r} fits two lines of the bubble's text box"
        assert line[-1] in emoji, f"{line!r} ends with an emoji of the closed list"
    for line in out["raw"]:
        assert all(ord(c) <= 0x7E or c in "×…" or c in emoji for c in line), f"{line!r}"
        assert not re.search(r"\{(room|sala|nome)\}", line) and not PORTUGUESE.search(line), line


# ---- 4. nothing about work, code, machines, money or the clock

BANNED = ("compile", "build", "test", "deploy", "bug", "code", "machine", "work", "busy", "meeting", "deadline", "client", "money", "coin", "clock", "hour",
          "today", "tonight", "yesterday", "tomorrow", "weekend", "monday", "friday", "lunch")


@needs_node
def test_no_line_jokes_about_work_code_machines_or_the_clock(tmp_path):
    out = run_node(tmp_path, TABLE)
    assert out["raw"]
    for line in out["raw"]:
        found = [w for w in BANNED if w in line.lower()]
        assert not found, f"{line!r} holds {found} (decision D7: no line about work, code, machines, money, the clock or the calendar)"


# ---- 5. the greeting follows the viewer's hour

HOURS = r"""
import { greetingOf } from "@JS@/office/idle-lines.js";
console.log(JSON.stringify([0, 4, 5, 11, 12, 17, 18, 22, 23, null].map((h) => greetingOf(h))));
"""

GREET = RIG + r"""
const greets = Object.entries(INVITES.greet);
const seen = (hour) => {
  const found = new Set();
  for (let seed = 0; seed < 40; seed++) {
    const ids = ["ada" + seed, "bruno" + seed];
    const r = rig({ ids, ...(hour === undefined ? {} : { hour: () => hour }) });
    tick(16);
    r.idle.force("talk", ids, T);
    for (let i = 0; i < 40; i++) {
      tick(16);
      const x = r.actor(ids[0]);
      if (x.say) for (const [k, inv] of greets) if (new RegExp("^" + inv.opener.replace("{name}", "Bruno" + seed) + "$").test(x.say)) found.add(k);
    }
    r.stage.dispose();
  }
  return [...found];
};
console.log(JSON.stringify({ morning: seen(8), noon: seen(13), night: seen(2), none: seen(undefined) }));
"""


@needs_node
def test_the_greeting_follows_the_viewers_hour(tmp_path):
    out = run_node(tmp_path, HOURS)
    assert out == [None, None, "morning", "morning", "afternoon", "afternoon", "evening", "evening", None, None]
    seen = run_node(tmp_path, GREET)
    assert "morning" in seen["morning"] and set(seen["morning"]) == {"morning"}, "at 8 a talk greets with the morning, never another hour's"
    assert set(seen["noon"]) <= {"afternoon"}, "at 13 only the afternoon's"
    assert seen["night"] == [] and seen["none"] == [], "at 2 and with no hour, never"


# ---- 6. personas

PERSONAS = r"""
import { personaFor, soloWeights, kindWeight, TRAITS, CLASHES } from "@JS@/office/persona.js";
import { topicOf } from "@JS@/office/social.js";
import { IDLE_WEIGHTS } from "@JS@/office/idle.js";
import { mulberry32 } from "@JS@/office/art/core/rng.js";
const out = { traits: [...TRAITS], bad: [] };
for (let i = 0; i < 500; i++) {
  const p = personaFor("agent-" + i);
  if (p.traits.length < 2 || p.traits.length > 3 || p.traits.some((t) => !TRAITS.includes(t)) || new Set(p.traits).size !== p.traits.length) out.bad.push(["shape", i]);
  if (CLASHES.some(([a, b]) => p.traits.includes(a) && p.traits.includes(b))) out.bad.push(["clash", i]);
  if (personaFor("agent-" + i) !== p) out.bad.push(["same", i]);
  if (p.sociability < 0.05 || p.sociability > 0.95 || p.skill < 0.05 || p.skill > 0.95) out.bad.push(["range", i]);
}
out.coffee = soloWeights({ traits: ["coffee"], sociability: 0.5, skill: 0.5 }, IDLE_WEIGHTS).coffee / IDLE_WEIGHTS.coffee;
out.partial = soloWeights({ traits: ["reading", "shy"], sociability: 0.5, skill: 0.5 }, { coffee: 1 });
out.sport = kindWeight("pingpong", { traits: ["sport"], sociability: 0.5, skill: 0.5 });
const rng = mulberry32(11);
const share = (traits) => { let n = 0; for (let i = 0; i < 2000; i++) { const t = topicOf({ traits }, rng); if (traits.includes(t)) n += 1; } return n / 2000; };
out.share = share(["reading", "calm"]);
out.none = (() => { let n = 0; const r2 = mulberry32(5); for (let i = 0; i < 2000; i++) { const t = topicOf({ traits: ["shy", "naps"] }, r2); if (t !== "chat" && t !== "jokes") n += 1; } return n; })();
console.log(JSON.stringify(out));
"""


@needs_node
def test_personas_have_compatible_traits_and_shape_the_choices(tmp_path):
    out = run_node(tmp_path, PERSONAS)
    assert out["bad"] == [], out["bad"][:5]
    assert out["coffee"] == 3, "a coffee lover wants coffee three times as much"
    assert out["partial"] == {"coffee": 1}, "an outing the weights leave out stays out: no NaN, no added key"
    assert out["sport"] == 27, "9 times 3"
    assert 0.60 <= out["share"] <= 0.70, "a trait's topic at 65% of the picks"
    assert out["none"] == 0, "shy and naps have no topic of their own"


# ---- 7 to 10. the layout of the heads

LAYOUT = r"""
import { layoutHeads, overlaps, GAP, MAX_LIFT, sayIcon } from "@JS@/office/overlay.js";
import { mulberry32 } from "@JS@/office/art/core/rng.js";
const box = (x, y, w, h) => ({ x, y, w, h });
const hit = (a, b) => a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
const head = (id, cx, hairY, extra = {}) => ({ id, cx, hairY, footY: hairY + 60, side: 1, emoteDx: 12, label: null, bubble: null, emote: null, ...extra });
const say = (w, h, at, prio = 50) => ({ w, h, prio, at, say: true, chipW: 28, chipH: 20 });
const lifts = (res) => Object.fromEntries([...res].map(([id, p]) => [id, p.bubble ? (p.bubble.chip ? "chip" : p.bubble.lift) : null]));
const out = {};

// 7. random scenes
{
  const rng = mulberry32(7);
  const bad = [];
  for (let scene = 0; scene < 500; scene++) {
    const n = 2 + Math.floor(rng() * 11);
    const items = [];
    for (let i = 0; i < n; i++) {
      const cx = Math.floor(rng() * 400), hairY = 60 + Math.floor(rng() * 200);
      items.push(head("f" + i, cx, hairY, { footY: hairY + 62, side: rng() < 0.5 ? 1 : -1,
        label: rng() < 0.6 ? { w: 60 + Math.floor(rng() * 100), h: 40, prio: 40 + Math.floor(rng() * 61) } : null,
        bubble: rng() < 0.7 ? say(40 + Math.floor(rng() * 180), rng() < 0.5 ? 20 : 35, Math.floor(rng() * 10), 40 + Math.floor(rng() * 31)) : null,
        emote: rng() < 0.4 ? { w: 24, h: 24 } : null }));
    }
    const res = layoutHeads(items, new Map());
    const boxes = [];
    for (const it of items) {
      const p = res.get(it.id);
      if (p.label) boxes.push({ kind: "label", id: it.id, b: p.label === "above" ? box(it.cx - it.label.w / 2, it.hairY - GAP - it.label.h, it.label.w, it.label.h) : box(it.cx - it.label.w / 2, it.footY + GAP, it.label.w, it.label.h) });
      if (p.bubble) {
        const b = it.bubble;
        const above = p.label === "above" ? it.label.h + GAP : 0;
        const bottom = it.hairY - GAP - above;
        if (p.bubble.chip) boxes.push({ kind: "chip", id: it.id, b: box(it.cx - b.chipW / 2, bottom - b.chipH, b.chipW, b.chipH) });
        else {
          boxes.push({ kind: "bubble", id: it.id, b: box(it.cx - b.w / 2, bottom - b.h - p.bubble.lift * (b.h + GAP), b.w, b.h) });
        }
      }
      if (p.emote) boxes.push({ kind: "emote", id: it.id, b: box(p.emote === 1 ? it.cx + it.emoteDx : it.cx - it.emoteDx - it.emote.w, it.hairY - 2, it.emote.w, it.emote.h) });
    }
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], c = boxes[j];
      if (a.kind === "label" && c.kind === "label") continue;
      if (hit(a.b, c.b)) bad.push([a.kind, c.kind, scene]);
    }
  }
  out.scenes = bad.slice(0, 5);
}

// 8. a talk pair
{
  const run = (h, labels, extra = []) => lifts(layoutHeads([
    head("a", 100, 100, { bubble: say(150, h, 1), ...(labels ? { label: { w: 30, h: 40, prio: 40 } } : {}) }),
    head("b", 136, 100, { bubble: say(150, h, 2), ...(labels ? { label: { w: 30, h: 40, prio: 40 } } : {}) }), ...extra], new Map()));
  out.pair = run(20, false);
  out.pair35 = run(35, false);
  out.pairLabels = run(20, true);
  // a third head takes lift 1 of the earlier line
  out.third = run(20, false, [head("c", 100, 76, { bubble: say(20, 20, 0, 70) })]);
  // lifts 0 to 2 taken by narrow blockers beside the chip: the earlier line becomes its chip; wide ones: hidden
  const narrow = [0, 1, 2].map((k) => head("n" + k, 50, 100 - 24 * k, { bubble: say(60, 20, 0, 70) }));
  const wide = [0, 1, 2].map((k) => head("w" + k, 100, 100 - 24 * k, { bubble: say(150, 20, 0, 70) }));
  out.chip = lifts(layoutHeads([head("a", 100, 100, { bubble: say(150, 20, 1) }), ...narrow], new Map())).a;
  out.hidden = lifts(layoutHeads([head("a", 100, 100, { bubble: say(150, 20, 1) }), ...wide], new Map())).a;
  // the three lines
  const A = (at) => head("a", 100, 100, { bubble: say(150, 20, at) });
  const B = (at) => head("b", 136, 100, { bubble: say(150, 20, at) });
  const r1 = layoutHeads([A(1)], new Map());
  const r2 = layoutHeads([A(1), B(2)], r1);
  const r3 = layoutHeads([A(3), B(2)], r2);
  out.lines = [lifts(r1), lifts(r2), lifts(r3)];
}

// 9. the priorities
{
  const task = { w: 150, h: 20, prio: 70, at: 0, say: false, chipW: 28, chipH: 20 };
  out.task = lifts(layoutHeads([head("t", 100, 100, { bubble: task }), head("i", 100, 100, { bubble: say(150, 20, 5) })], new Map()));
  out.selected = lifts(layoutHeads([head("t", 100, 100, { bubble: task }), head("i", 100, 100, { bubble: say(150, 20, 5, 100) })], new Map()));
  const blockers = [0, 1, 2].map((k) => head("k" + k, 100, 100 - 24 * k, { bubble: { w: 20, h: 20, prio: 100, at: 0, say: false, chipW: 28, chipH: 20 } }));
  const x = head("x", 40, 120, { footY: 150, label: { w: 80, h: 40, prio: 40 } });
  const held = head("h", 100, 100, { bubble: { w: 150, h: 20, prio: 90, at: 0, say: false, chipW: 28, chipH: 20 } });
  out.held = lifts(layoutHeads([held, x, ...blockers], new Map())).h;
  const L = (id, prio) => head(id, 100, 100, { label: { w: 80, h: 40, prio } });
  const res = layoutHeads([L("l1", 100), L("l2", 90), L("l3", 40)], new Map());
  out.labels = ["l1", "l2", "l3"].map((id) => res.get(id).label);
}

// 10. the layout holds its place
{
  const A = (at) => head("a", 100, 100, { bubble: say(150, 20, at) });
  const B = (at) => head("b", 136, 100, { bubble: say(150, 20, at) });
  const r1 = layoutHeads([A(1), B(2)], new Map());
  const r2 = layoutHeads([A(1), B(2)], r1);
  out.same = JSON.stringify([...r1]) === JSON.stringify([...r2]);
  out.pushed = lifts(r1).a;
  // b leaves, a keeps its lift for the same line, and goes back to 0 for a new one
  out.kept = lifts(layoutHeads([A(1)], r1)).a;
  out.fresh = lifts(layoutHeads([A(9)], r1)).a;
}
out.icon = [sayIcon("Coffee time! ☕"), sayIcon("no emoji"), sayIcon("5 × 3")];
out.overlaps = [overlaps([0, 0, 10, 10], box(5, 5, 10, 10)), overlaps([0, 0, 10, 10], box(10, 0, 5, 5))];
console.log(JSON.stringify(out));
"""


@needs_node
def test_no_two_placed_boxes_intersect(tmp_path):
    out = run_node(tmp_path, LAYOUT)
    assert out["scenes"] == [], out["scenes"]
    assert out["overlaps"] == [True, False]


@needs_node
def test_a_talk_pair_stacks_its_two_lines_in_order(tmp_path):
    out = run_node(tmp_path, LAYOUT)
    assert out["pair"] == {"a": 1, "b": 0}, "the newer line at lift 0, the older one a step higher"
    assert out["pair35"] == {"a": 1, "b": 0}, "the same with two-line bubbles"
    assert out["pairLabels"]["b"] == 0 and out["pairLabels"]["a"] == 1
    assert out["third"]["a"] == 2, "with a third neighbour in the first step, the earlier line rises to the second"
    assert out["chip"] == "chip", "with lifts 0 to 2 taken, an idle line shrinks to its emoji when the chip's box is free"
    assert out["hidden"] is None, "and is hidden when it is not"
    assert out["lines"] == [{"a": 0}, {"a": 1, "b": 0}, {"a": 0, "b": 1}], "the newest line is always at the bottom"


@needs_node
def test_the_priorities(tmp_path):
    out = run_node(tmp_path, LAYOUT)
    assert out["task"] == {"t": 0, "i": 1}, "a task bubble (70) beats an idle line (50)"
    assert out["selected"] == {"t": 1, "i": 0}, "the selected figure's idle line (100) beats both"
    assert out["held"] == 1, "a held bubble boxed in on every lift is shown at the first lift free of labels"
    assert out["labels"] == ["above", "below", "above"], "a label is never hidden: above, else under the feet, else above anyway"


@needs_node
def test_the_layout_holds_its_place(tmp_path):
    out = run_node(tmp_path, LAYOUT)
    assert out["same"] is True and out["pushed"] == 1
    assert out["kept"] == 1, "a bubble keeps its lift while its line is the same"
    assert out["fresh"] == 0, "a new line starts at the natural place"
    assert out["icon"] == ["☕", "\U0001F4AC", "\U0001F4AC"]


# ---- 11. the brackets

def _closed_css() -> str:
    return CSS.read_text(encoding="utf-8")


def test_the_brackets_are_blue_with_a_halo_and_under_the_bubbles():
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    assert re.search(r"^\s*--wb-select: #1D3FA0;.*openhora only", base, re.M)
    assert re.search(r"^\s*--wb-select-halo: #FFFFFF;.*openhora only", base, re.M)
    halo = ("filter: drop-shadow(1px 0 0 var(--wb-select-halo)) drop-shadow(-1px 0 0 var(--wb-select-halo)) drop-shadow(0 1px 0 var(--wb-select-halo)) "
            "drop-shadow(0 -1px 0 var(--wb-select-halo));")
    for sel in (".wb-blk-wp-br", ".wb-blk-ed-br"):
        assert rule(sel) == declarations(f"position: absolute; box-sizing: border-box; width: 12px; height: 12px; border: 0 solid var(--wb-select); {halo}"), sel
    assert rule(".wb-blk-wp-br.is-tl") == declarations("top: 0; left: 0; border-top-width: 3px; border-left-width: 3px;")
    assert rule(".wb-blk-ed-br.is-br") == declarations("bottom: 0; right: 0; border-bottom-width: 3px; border-right-width: 3px;")
    css = _closed_css() + (INTERFACE / "css" / "screens.css").read_text(encoding="utf-8")
    z = {sel: int(m.group(1)) for sel, m in ((s, re.search(re.escape(s) + r" \{ z-index: (\d+); \}", css)) for s in (
        ".wb-blk-wp-fig > .wb-blk-wp-ring", ".wb-scr-03-tab", ".wb-blk-wp-fig > .wb-blk-wp-head.is-lifted", ".wb-scr-03-roommark")) if m}
    assert z[".wb-scr-03-tab"] == 9000 and z[".wb-blk-wp-fig > .wb-blk-wp-ring"] == 9500 and z[".wb-scr-03-roommark"] == 9500
    assert z[".wb-blk-wp-fig > .wb-blk-wp-head.is-lifted"] == 9999
    assert ".wb-blk-wp-fig > .wb-blk-wp-head, .wb-blk-wp-fig > .wb-blk-wp-emote, .wb-blk-wp-fig > .wb-blk-wp-owl-wing { z-index: 10000; }" in css


ZS = r"""
import { zOf } from "@JS@/blocks/world-marks.js";
console.log(JSON.stringify([zOf(0, true), zOf(2000, true), zOf(2000, false), zOf(4000, true)]));
"""


@needs_node
def test_the_floors_sort_lines_stay_under_the_room_tabs(tmp_path):
    zs = run_dom_node(tmp_path, ZS)
    assert all(v < 9000 for v in zs), "a figure or a piece at the building's lowest line sorts under 9000, the tabs' layer"


# ---- 12. emotes follow the setting and the zoom

EMOTES_JS = r"""
import "@FAKE@";
import { emoteOf } from "@JS@/blocks/world-labels.js";
import { createFigure } from "@JS@/blocks/world-figure.js";
import { LOOKS } from "@DEMO@/gallery-data.js";
const look = LOOKS.ada;
const f = (extra = {}) => ({ name: "Ada", state: "idle", step: null, emote: "\u{1F602}", ...extra });
const cls = (n) => (n ? [n.attrs.class, n.textContent, n.attrs["aria-hidden"]] : null);
const out = { all: cls(emoteOf("all", f())), important: cls(emoteOf("important", f())), none: cls(emoteOf("none", f())), half: cls(emoteOf("all", f({ scale: 0.5 }))),
  held: cls(emoteOf("all", f({ state: "held" }))), handing: cls(emoteOf("all", f({ handing: "box" }))), unset: cls(emoteOf("all", f({ emote: null }))) };
const fig = createFigure({ paint: () => {} });
const model = { name: "Ada", look, state: "idle", pose: "stand", dir: "down", emote: "\u{1F60A}", scale: 3 };
fig.set(model);
const emotes = () => fig.el.children.filter((n) => (n.attrs.class || "").includes("wb-blk-wp-emote")).map((n) => n.textContent);
out.set = emotes();
fig.setFrame(1);
out.frame = emotes();
fig.mark(true);
out.mark = emotes();
fig.set({ ...model, emote: null });
out.cleared = emotes();
console.log(JSON.stringify(out));
"""

REDUCED = RIG + r"""
const r = rig({ ids: ["ada", "bruno", "clara"], reduced: true });
let seen = 0;
for (let i = 0; i < 7500; i++) {
  tick(16);
  if (i % 40 === 0) r.idle.force("talk", ["ada", "bruno"], T);
  for (const id of ["ada", "bruno", "clara"]) if (r.actor(id).emote) seen += 1;
}
console.log(JSON.stringify({ seen, T }));
"""


@needs_node
def test_emotes_follow_the_setting_and_the_zoom(tmp_path):
    from test_interface_blocks import DEMO
    out = run_dom_node(tmp_path, EMOTES_JS.replace("@DEMO@", DEMO.as_uri()))
    shown = ["wb-blk-wp-emote", "\U0001F602", "true"]
    assert out["all"] == shown and out["important"] == shown
    assert out["none"] is None and out["half"] is None and out["held"] is None and out["handing"] is None and out["unset"] is None
    assert out["set"] == ["\U0001F60A"] and out["frame"] == out["set"] and out["mark"] == out["set"], "kept by setFrame and mark"
    assert out["cleared"] == []
    reduced = run_node(tmp_path, REDUCED)
    assert reduced["seen"] == 0 and reduced["T"] >= 120000, "under reduced motion no idle life runs: no emote is ever set"


# ---- 13. the solo emotes and the nap

SOLO = RIG + r"""
import { personaFor } from "@JS@/office/persona.js";
const res = {};
const watch = (opts, ms, fn) => {
  const r = rig(opts);
  const x = r.actor(opts.ids[0]);
  for (let i = 0; i < ms / 16; i++) { tick(16); fn(x, r); }
  r.stage.dispose();
};
{
  const rows = [];
  watch({ ids: ["ada"], weights: { coffee: 1 } }, 90000, (x) => rows.push([x.emote, x.act ? x.act.pose : null]));
  res.coffeeUse = rows.some((r) => r[0] === "☕" && r[1] === "use");
  res.coffeeDrink = rows.some((r) => r[1] === "drink");
  res.coffeeBad = rows.filter((r) => r[0] === "☕" && r[1] !== "use").length;
}
{
  const ids = [];
  for (let i = 0; ids.length < 4; i++) if (personaFor("a" + i).traits.includes("naps")) ids.push("a" + i);
  res.napIds = ids;
  const naps = [];
  for (const id of ids) {
    let asleep = 0, withZ = 0, sleeps = 0, zAfter = 0, was = false, seated = true, sat = false;
    watch({ ids: [id], weights: { lounge: 1 } }, 150000, (x) => {
      const sleeping = x.act && x.act.pose === "sleep";
      if (x.act && x.act.pose === "sit") sat = true;
      if (sleeping) { asleep += 1; if (x.emote === "\u{1F4A4}") withZ += 1; if (!x.act.seated) seated = false; if (!was) sleeps += 1; }
      if (was && !sleeping && x.emote === "\u{1F4A4}") zAfter += 1;
      was = Boolean(sleeping);
    });
    naps.push({ id, asleep, withZ, sleeps, zAfter, seated, sat });
  }
  res.naps = naps;
}
{
  let longest = 0, lights = 0;
  for (const id of ["ada", "bruno", "clara", "dora", "eli", "fay"]) {
    let run = 0;
    watch({ ids: [id], weights: { window: 1 } }, 120000, (x) => {
      if (x.emote === "\u{1F4A1}") { run += 1; } else { if (run) { lights += 1; longest = Math.max(longest, run * 16); } run = 0; }
    });
  }
  res.idea = { lights, longest };
}
console.log(JSON.stringify(res));
"""


@needs_node
def test_the_solo_emotes_and_the_nap(tmp_path):
    out = run_node(tmp_path, SOLO)
    assert out["coffeeUse"] is True and out["coffeeDrink"] is True and out["coffeeBad"] == 0, "the cup shows while the figure uses the machine and not once it drinks"
    napped = [n for n in out["naps"] if n["sleeps"]]
    assert napped, f"a figure with the naps trait sleeps on the sofa: {out['naps']}"
    for n in napped:
        assert n["seated"] is True and n["sat"] is True, "it sits first, and sleeps seated"
        assert n["withZ"] == n["asleep"] and n["zAfter"] == 0, "the zzz shows for the whole sleep and is cleared after"
    assert out["idea"]["lights"] >= 1 and out["idea"]["longest"] <= 3000 + 48, "the idea shows for 3 seconds at most"


# ---- 14. the match's emotes

MATCH = RIG.replace('import { POOLS, INVITES } from "@JS@/office/idle-lines.js";', 'import { POOLS, INVITES, THREADS, EMOTES } from "@JS@/office/idle-lines.js";') + r"""
const res = { runs: [] };
for (let seed = 0; seed < 12; seed++) {
  const ids = ["ada" + seed, "bruno" + seed, "clara" + seed];
  const r = rig({ ids });
  tick(16);
  const forced = r.idle.force("pingpong", ids, T);
  const says = [], emotes = [];
  const last = {}, lastAt = {}, lastE = {};
  let winner = null, finalLine = null;
  for (let i = 0; i < 6000; i++) {
    tick(16);
    for (const id of ids) {
      const x = r.actor(id);
      const at = r.idle.sayAt(id);
      if (x.say && at !== (lastAt[id] ?? 0)) { lastAt[id] = at; says.push({ t: T, id, text: x.say }); }
      if (x.emote && x.emote !== lastE[id]) emotes.push({ t: T, id, emote: x.emote, pose: x.act ? x.act.pose : null });
      lastE[id] = x.emote;
    }
    const g = r.idle.state(ids[0]).gathering;
    if (g && g.phase === "ended") break;
  }
  res.runs.push({ seed, forced, ids, says, emotes });
  r.stage.dispose();
}
res.watch = POOLS.watch;
res.pools = POOLS;
res.invites = [...INVITES.pingpong, ...INVITES.challenge].flatMap((i) => [i.opener, ...i.replies.flatMap((r) => [r.text, r.then].filter(Boolean))]);
res.emotes = EMOTES;
console.log(JSON.stringify(res));
"""


@needs_node
def test_the_match_emotes(tmp_path):
    out = run_node(tmp_path, MATCH)
    allowed = {EMOTE for EMOTE in ("⭐", "\U0001F44F", "\U0001F602")}
    pool_lines = [l for lines in out["pools"].values() for l in lines]
    patterns = [_re(l.replace("{a}", "\\d").replace("{b}", "\\d")) if "{a}" not in l else re.compile("^" + re.escape(l).replace(r"\{a\}", r"\d").replace(r"\{b\}", r"\d") + "$") for l in pool_lines]
    patterns += [_re(l) for l in out["invites"]]
    trophies = losers = 0
    for run in out["runs"]:
        assert run["forced"] is True
        assert any(s["id"] == run["ids"][2] and s["text"] in out["watch"] for s in run["says"]), f"seed {run['seed']}: the watcher's line at the invitation"
        for s in run["says"]:
            assert re.match(r"^\d × \d$", s["text"]) or any(p.match(s["text"]) for p in patterns), s["text"]
        trophy = [e for e in run["emotes"] if e["emote"] == "\U0001F3C6"]
        trophies += len(trophy)
        for e in trophy:
            assert any(s["id"] == e["id"] and abs(s["t"] - e["t"]) < 100 and re.search(r"\d to \d! \U0001F3C6$", s["text"]) for s in run["says"]), "the trophy comes with the final line"
        losers += any(s["text"] in out["pools"]["lose"] for s in run["says"])
        for e in run["emotes"]:
            assert e["emote"] == "\U0001F3C6" or e["emote"] in allowed, e
    assert trophies >= 10 and losers >= 10, "a match ends with a winner's trophy and a loser's line"


# ---- 15. no one answers a member who left

LEAVE = RIG.replace('import { POOLS, INVITES } from "@JS@/office/idle-lines.js";', 'import { POOLS, INVITES, THREADS } from "@JS@/office/idle-lines.js";') + r"""
const taskCast = (id, at) => ({ id, kind: "agent", model: { name: id }, pose: "type", at, wander: false, room: "design", depth: OY + 100 });
const far = { ...desk };
const asks = new Set(THREADS.flatMap((t) => t.replies.filter((x) => x.text.includes("?") && x.then).map((x) => x.text)));
const runs = [];
for (const mode of ["speaker", "listener"]) {
  for (let seed = 0; seed < 40; seed++) {
    const ids = ["ada" + seed, "bruno" + seed];
    const r = rig({ ids });
    const actors = ids.map((id) => r.actor(id));
    tick(16);
    r.idle.force("talk", ids, T);
    let cutAt = null, leaver = null;
    const after = [];
    const lastAt = {};
    for (let i = 0; i < 3000; i++) {
      tick(16);
      for (const x of actors) {
        const at = r.idle.sayAt(x.id);
        if (!x.say || at === (lastAt[x.id] ?? 0)) continue;
        lastAt[x.id] = at;
        if (cutAt === null) {
          const opener = THREADS.find((t) => t.opener === x.say && t.kind !== "statement");
          if ((mode === "speaker" && opener) || (mode === "listener" && asks.has(x.say))) {
            cutAt = T; leaver = x.id;
            r.stage.sync(r.casts(ids).map((c) => (c.id === leaver ? taskCast(leaver, far) : c)));
          }
        } else if (x.id !== leaver) after.push({ t: T - cutAt, text: x.say });
      }
    }
    runs.push({ mode, seed, leaver, after });
    r.stage.dispose();
  }
}
console.log(JSON.stringify({ runs, bye: POOLS.bye }));
"""


@needs_node
def test_no_one_answers_a_member_who_left(tmp_path):
    out = run_node(tmp_path, LEAVE)
    cut = {"speaker": 0, "listener": 0}
    for run in out["runs"]:
        if run["leaver"] is None:
            continue
        cut[run["mode"]] += 1
        assert run["after"], run
        assert all(line["text"] in out["bye"] for line in run["after"]), f"{run['mode']} {run['seed']}: whoever stayed says only a goodbye after the other left: {run['after']}"
    assert cut["speaker"] >= 20 and cut["listener"] >= 5, cut


# ---- 16. the figure's head takes its place

HEAD = r"""
import "@FAKE@";
import { createFigure } from "@JS@/blocks/world-figure.js";
import { LOOKS } from "@DEMO@/gallery-data.js";
const look = LOOKS.ada;
// the page measures a bubble: 28 by 20 while it is a chip, else 180 by 35 (the fake document has no layout of its own)
const sizeGetter = (axis) => ({ configurable: true, get() { const c = this.attrs.class || ""; return !c.includes("wb-blk-wp-bubble") ? 0 : c.includes("is-chip") ? (axis === "w" ? 28 : 20) : (axis === "w" ? 180 : 35); } });
Object.defineProperty(globalThis.Node.prototype, "offsetWidth", sizeGetter("w"));
Object.defineProperty(globalThis.Node.prototype, "offsetHeight", sizeGetter("h"));
const fig = createFigure({ paint: () => {} });
const model = { name: "Ada", look, state: "idle", pose: "stand", dir: "down", say: "Plans for the weekend? \u{1F4AC}", emote: "\u{1F602}", scale: 3 };
fig.set(model);
const bubble = () => fig.el.querySelector(".wb-blk-wp-bubble");
const head = () => fig.el.querySelector(".wb-blk-wp-head");
const emote = () => fig.el.querySelector(".wb-blk-wp-emote");
const out = { first: fig.slots().bubble };
fig.arrange({ label: null, bubble: { lift: 0, chip: true, at: 1 }, emote: null });
out.chip = [bubble().attrs.class, emote().attrs.class];
out.afterChip = fig.slots().bubble;
fig.set({ ...model, say: "A brand new line that is long enough to wrap onto two lines of the bubble, really" });
out.fresh = bubble().attrs.class;
out.slots = fig.slots().bubble;
fig.arrange({ label: "below", bubble: { lift: 1, chip: false, at: 2 }, emote: -1 });
out.lift1 = [head().attrs.class, bubble().attrs.class, emote().attrs.class];
fig.arrange({ label: "above", bubble: { lift: 2, chip: false, at: 2 }, emote: 1 });
out.lift2 = [head().attrs.class, bubble().attrs.class, emote().attrs.class];
fig.arrange({ label: "above", bubble: { lift: 0, chip: false, at: 2 }, emote: 1 });
out.lift0 = [head().attrs.class, bubble().attrs.class];
fig.arrange({ label: "above", bubble: null, emote: null });
out.hidden = [bubble().attrs.class, emote().attrs.class];
// a figure first measured while its bubble is a chip (attached late): the chip's size is not taken for the line's
const late = createFigure({ paint: () => {} });
late.set(model);
late.arrange({ label: null, bubble: { lift: 0, chip: true, at: 1 }, emote: null });
out.late = late.slots().bubble.w;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_figures_head_takes_its_place(tmp_path):
    from test_interface_blocks import DEMO
    out = run_dom_node(tmp_path, HEAD.replace("@DEMO@", DEMO.as_uri()))
    assert (out["first"]["w"], out["first"]["h"]) == (180, 35) and "is-chip" in out["chip"][0], "the first size is the page's own, and arrange makes the chip"
    assert out["late"] > 28, "a bubble first seen as a chip is estimated, never measured as 28"
    assert (out["afterChip"]["w"], out["afterChip"]["h"]) == (180, 35), "the chip is never taken for the line's size: the measured size is kept"
    assert out["chip"][1] == "wb-blk-wp-emote is-hidden"
    assert out["fresh"] == "wb-blk-wp-bubble wb-blk-wp-say", "a new line is a new bubble with none of the layout's classes"
    assert (out["slots"]["w"], out["slots"]["h"], out["slots"]["kind"]) == (180, 35, "say"), "the new line is measured at its full size, not the chip's 28"
    assert out["lift1"][0] == "wb-blk-wp-head is-label-below is-lifted" and out["lift1"][1] == "wb-blk-wp-bubble wb-blk-wp-say is-lift-1" and out["lift1"][2] == "wb-blk-wp-emote is-left"
    assert out["lift2"][1] == "wb-blk-wp-bubble wb-blk-wp-say is-lift-2" and out["lift2"][0] == "wb-blk-wp-head is-lifted" and out["lift2"][2] == "wb-blk-wp-emote"
    assert out["lift0"] == ["wb-blk-wp-head", "wb-blk-wp-bubble wb-blk-wp-say"], "lift 0: neither is-lifted nor a lift class"
    assert out["hidden"] == ["wb-blk-wp-bubble wb-blk-wp-say is-hidden", "wb-blk-wp-emote is-hidden"]
    css = _closed_css()
    assert ".wb-blk-wp-bubble.is-lift-1 { translate: 0 calc(-100% - 4px); pointer-events: none; }" in css
    assert ".wb-blk-wp-bubble.is-lift-2 { translate: 0 calc(-200% - 8px); pointer-events: none; }" in css
    overlay = (OFFICE / "overlay.js").read_text(encoding="utf-8")
    assert "export const GAP = 4;" in overlay, "the 4 px of the lift rules is GAP"
