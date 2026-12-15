#!/usr/bin/env python3
"""Generate the director's vocabulary from the sources the renderer and the review already hold.

Writes two files into --out-dir: `vocabulary.md` (what the director reads) and `vocabulary.json` (what `check_edit.py`
reads), so the skill folder is self-contained and carries no path into the repository's other folders. The sources are
given by flag: this script never looks for them.

Usage:
  python3 gen_vocabulary.py --catalogue <catalogue.json> --presets <video-presets.json> \\
      --renderer-presets <renderer-presets.json> --captions <captions.py> --edl <_edl.py> --out-dir <folder>
  python3 gen_vocabulary.py ... --out-dir <folder> --check

  --catalogue          the renderer's block catalogue (each block's id, kind, parameters and `use_when`)
  --presets            the closed vocabulary of the script's animations (icons, palette, limits)
  --renderer-presets   the renderer's defaults (transitions, effects, zoom, punch, audio, caption)
  --captions           the review's module: read as text (never imported) for its closed lists, `OPS` first
  --edl                the renderer's edit-list module: read as text (never imported) for the page transitions and the one
                       preset of a beat that may carry them (the rule of `check_transitions`)
  --out-dir            where the two files are written, or, with --check, where they are compared
  --check              write nothing; exit 1 when a committed file differs from what would be written

Output: one JSON line on stdout, {"ok": bool, "written": [...]} (or {"ok": false, "differs": [...]} with --check).
Diagnostics go to stderr. Exit codes: 0 done, 1 --check found a difference, 2 usage or unreadable source.
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

# The ops the proposal may use, and the keys each takes in a proposal (a proposal only adds: no id, no remove, no clear).
ALLOWED_OPS = ("anchor", "overlay", "animation", "effect", "transition", "caption", "zoom", "font", "slot", "slot_search",
               "audio_bed", "audio_event", "audio_sfx_add", "grade", "slot_grade")
DROPPED_KEYS = {"animation": {"id", "remove"}, "effect": {"id", "remove"}, "transition": {"id", "remove"}, "anchor": {"clear"},
                "caption": {"clear"}, "zoom": {"clear"}, "font": {"clear"}, "grade": {"id", "clear"}}
CAPTION_LISTS = ("OPS", "WORD_OPS", "TRANSITION_KINDS", "PAGE_TRANSITIONS", "EFFECT_KINDS", "GRADE_KINDS", "OVERLAY_GRADES", "AUDIO_EVENTS",
                 "AUDIO_DROPOUTS", "AUDIO_GAIN", "ZOOM_MODES", "ZOOM_MAX", "FONT_ROLES", "CAPTION_POSITIONS", "SHOW", "SEARCH_WORDS",
                 "STOCK_SLOTS_MAX", "SFX_MAX", "ANIMATIONS_MAX", "LUT_GRADES_MAX", "ANIMATION_BEAT_BASE", "REFUSED_CATEGORIES")
SLOT_TYPES = ("image", "clip")
# How a look is put into words (STOP-3): the keys of a look's `adjust` in the order of the renderer's `_lut_grade.KEYS` (a test keeps the two equal), and the phrase of a
# value at or above LOOK_MIN in either direction. The words come from the numbers and hold no taste claim.
LOOK_KEYS = ("exposure", "contrast", "highlights", "shadows", "whites", "blacks", "temperature", "tint", "vibrance", "saturation")
LOOK_MIN = 0.1
LOOK_WORDS = {"exposure": ("brighter", "darker"), "contrast": ("more contrast", "softer contrast"), "highlights": ("brighter highlights", "softer highlights"),
              "shadows": ("lifted shadows", "deeper shadows"), "whites": ("brighter whites", "dimmer whites"), "blacks": ("lifted blacks", "deeper blacks"),
              "temperature": ("warmer", "cooler"), "tint": ("more magenta", "more green"), "vibrance": ("more vivid", "less vivid"),
              "saturation": ("more colour", "less colour")}
LIGHT_TOUCH, VIGNETTE_WORDS, MONO_WORDS = "a light touch", "with a vignette (darker corners)", "black and white"


class SourceError(Exception):
    pass


def read_json(path: str):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SourceError(f"unreadable: {Path(path).name}") from e


def read_captions(path: str) -> dict:
    """The module-level constants of captions.py named in CAPTION_LISTS, read with ast and never executed."""
    try:
        tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError) as e:
        raise SourceError("unreadable: captions") from e
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in CAPTION_LISTS:
            name = node.targets[0].id
            try:
                found[name] = ast.literal_eval(node.value)
            except ValueError:
                if name == "FONT_ROLES":
                    raise
                found[name] = None
    weights = None      # FONT_WEIGHTS is tuple(range(a, b, c)): read the three numbers, never call anything
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "FONT_WEIGHTS":
            call = node.value
            if isinstance(call, ast.Call) and call.args and isinstance(call.args[0], ast.Call):
                weights = list(range(*[ast.literal_eval(a) for a in call.args[0].args]))
    found["FONT_WEIGHTS"] = weights
    missing = [k for k in CAPTION_LISTS if found.get(k) is None] + (["FONT_WEIGHTS"] if weights is None else [])
    if missing:
        raise SourceError("missing in captions: " + ", ".join(missing))
    return found


def read_edl(path: str) -> dict:
    """From the renderer's `_edl.py`, read as text: PAGE_TRANSITIONS, and the preset a beat must have to carry a page transition (the one string that
    `check_transitions` compares an entry's preset with). Nothing is imported or run."""
    try:
        tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError) as e:
        raise SourceError("unreadable: _edl") from e
    pages, func = None, None
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "PAGE_TRANSITIONS":
            pages = list(ast.literal_eval(node.value))
        if isinstance(node, ast.FunctionDef) and node.name == "check_transitions":
            func = node
    if pages is None or func is None:
        raise SourceError("missing in _edl: PAGE_TRANSITIONS or check_transitions")
    found = set()
    for node in ast.walk(func):
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.NotEq):
            sides = [node.left, node.comparators[0]]
            texts = [s.value for s in sides if isinstance(s, ast.Constant) and isinstance(s.value, str)]
            names = {n.id for s in sides for n in ast.walk(s) if isinstance(n, ast.Name)}
            if len(texts) == 1 and "presets" in names:
                found.add(texts[0])
    if len(found) != 1:
        raise SourceError("_edl: the preset of a page transition's beat was not found")
    return {"page_kinds": pages, "page_beat_preset": found.pop()}


def look_words(look: dict) -> str:
    """The director's words for one look of the renderer's presets, from its numbers alone: one phrase for each key of `adjust` at or above LOOK_MIN, in LOOK_KEYS order, `black and white`
    for a saturation of -1 or below, `a light touch` when no key counts, and the vignette last."""
    adjust, bits = look["adjust"], []
    for key in LOOK_KEYS:
        value = adjust.get(key, 0)
        if abs(value) < LOOK_MIN - 1e-9:
            continue
        bits.append(MONO_WORDS if key == "saturation" and value <= -1 else LOOK_WORDS[key][0 if value > 0 else 1])
    text = ", ".join(bits) or LIGHT_TOUCH
    return text + (", " + VIGNETTE_WORDS if look.get("vignette") else "")


def build(catalogue: dict, presets: dict, renderer: dict, captions: dict, edl: dict) -> dict:
    blocks = {}
    for item in catalogue["blocks"]:
        params = {}
        for name, spec in item["params"].items():
            kept = {k: spec[k] for k in ("type", "max", "max_items", "pattern", "required", "values", "default") if k in spec}
            params[name] = kept
        picture = [n for n, s in params.items() if s["type"] in SLOT_TYPES or (isinstance(s["type"], list) and set(s["type"]) <= set(SLOT_TYPES))]
        blocks[item["name"]] = {
            "kind": item["kind"], "band": item["band"], "preset": item["preset"], "natural_duration": item["natural_duration"],
            "use_when": item["use_when"], "params": params, "picture_params": picture,
        }
    addable = sorted(n for n, b in blocks.items() if b["kind"] in ("overlay", "layout") and b["preset"] is not None and not (b["picture_params"] and n.startswith("hf:")))
    caption_blocks = sorted(n for n, b in blocks.items() if b["kind"] == "caption")
    script_only = sorted(n for n in blocks if n not in addable and n not in caption_blocks)
    ops = {op: sorted((captions["OPS"][op] - DROPPED_KEYS.get(op, set())) | {"why"}) for op in ALLOWED_OPS}
    refused = sorted(set(captions["OPS"]) - set(ALLOWED_OPS))
    if sorted(edl["page_kinds"]) != sorted(captions["PAGE_TRANSITIONS"]):
        raise SourceError("the page transitions of captions and _edl differ")
    tr, ef, zm, pn, au = renderer["transitions"], renderer["effects"], renderer["zoom"], renderer["punch"], renderer["audio"]
    return {
        "schema_version": 1,
        "blocks": blocks, "addable": addable, "caption_blocks": caption_blocks, "script_only": script_only,
        "icons": presets["icons"], "palette": presets["palette"],
        "limits": {"show": list(captions["SHOW"]), "search_words": captions["SEARCH_WORDS"], "slots_max": captions["STOCK_SLOTS_MAX"],
                   "animations_max": captions["ANIMATIONS_MAX"], "sfx_max": captions["SFX_MAX"], "animation_beat_base": captions["ANIMATION_BEAT_BASE"],
                   "params_bytes_max": 8192, "refused_categories": sorted(captions["REFUSED_CATEGORIES"])},
        "transitions": {"kinds": list(captions["TRANSITION_KINDS"]), "page_kinds": list(edl["page_kinds"]), "page_beat_preset": edl["page_beat_preset"],
                        "lead": {k: v["lead"] for k, v in tr["kinds"].items()}},
        "effects": {"kinds": list(captions["EFFECT_KINDS"]), "grade_kinds": list(captions["GRADE_KINDS"]), "overlay_grades": list(captions["OVERLAY_GRADES"]),
                    "grade_min_seconds": ef["grade_min_seconds"], "punch_factor": pn["factor"], "punch_min_seconds": pn["min_seconds"]},
        "zoom": {"modes": list(captions["ZOOM_MODES"]), "default_mode": zm["default_mode"], "factor": zm["factor"], "push_in": zm["push_in"],
                 "push_min_seconds": zm["push_min_seconds"], "max": captions["ZOOM_MAX"]},
        "caption": {"positions": list(captions["CAPTION_POSITIONS"]), "max_words": renderer["caption"]["max_words"]},
        "fonts": {"roles": list(captions["FONT_ROLES"]), "weights": captions["FONT_WEIGHTS"]},
        "audio": {"events": list(captions["AUDIO_EVENTS"]), "dropouts": list(captions["AUDIO_DROPOUTS"]), "gain_db": list(captions["AUDIO_GAIN"]),
                  "bed_gain_db": au["bed_gain_db"], "sfx_gain_db": au["sfx_gain_db"], "duck_depth_db": au["duck"]["depth_db"]},
        "looks": {"ids": list(renderer["lut_grades"]["looks"]), "about": {k: look_words(v) for k, v in renderer["lut_grades"]["looks"].items()},
                  "max_spans": captions["LUT_GRADES_MAX"]},
        "ops": {"allowed": ops, "refused": refused, "word_ops": sorted(captions["WORD_OPS"])},
    }


def spec_text(name: str, spec: dict, icons: list, palette: list) -> str:
    kind = spec["type"]
    if isinstance(kind, list):
        return f"{name}: a picture or a clip (never typed)"
    if kind in SLOT_TYPES:
        return f"{name}: {'an' if kind == 'image' else 'a'} {'image' if kind == 'image' else kind} (never typed)"
    bits = [kind]
    if kind == "text":
        if "max" in spec:
            bits.append(f"at most {spec['max']} characters")
        if "max_items" in spec:
            bits.append(f"up to {spec['max_items']} items joined by ' | '")
        if "pattern" in spec:
            bits.append(f"pattern {spec['pattern']}")
    elif kind == "choice":
        bits.append("one of " + ", ".join(spec["values"]))
    elif kind == "icon":
        bits.append("one of the icons")
    elif kind == "color":
        bits.append("one of the palette tokens")
    if spec.get("required"):
        bits.append("required")
    return f"{name}: " + ", ".join(bits)


def render_md(v: dict) -> str:
    out = ["# The director's vocabulary", "",
           "Generated by `scripts/gen_vocabulary.py` from the renderer's block catalogue, the presets and the review's closed edits; never edited by hand "
           "(a test keeps it equal to its sources). `vocabulary.json` beside it is the same content for `check_edit.py`.", ""]
    out += ["## Blocks an `animation` edit may add", "",
            "Each line: the block id, its kind, how long it lasts by itself, when to use it, and its parameters. A picture or clip parameter is never typed in "
            "`params`: give the edit `show` (what the picture shows, in words) and, when a search should find it, `search` (ASCII words) with `want` "
            "(`image` or `clip`). Text parameters hold the speaker's own words or the script's on-screen text.", ""]
    for name in v["addable"]:
        b = v["blocks"][name]
        dur = f"{b['natural_duration']} s" if b["natural_duration"] else "no fixed length"
        out.append(f"- `{name}` ({b['kind']}, {dur}): {b['use_when']}.")
        out.append("  Parameters: " + ("; ".join(spec_text(n, s, v["icons"], v["palette"]) for n, s in b["params"].items()) or "none") + ".")
    out += ["", f"Icons: {', '.join(v['icons'])}. Palette tokens: {', '.join(v['palette'])}.", "",
            "## Caption blocks (the `caption` edit, one for the whole video)", ""]
    for name in v["caption_blocks"]:
        out.append(f"- `{name}`: {v['blocks'][name]['use_when']}.")
    out += ["", f"Positions: {', '.join(v['caption']['positions'])}.", "",
            "## Blocks only a script beat can carry (never an `animation` edit)", ""]
    for name in v["script_only"]:
        out.append(f"- `{name}`: {v['blocks'][name]['use_when']}.")
    t, e, z, a, f = v["transitions"], v["effects"], v["zoom"], v["audio"], v["fonts"]
    out += ["", "## Transitions (the `transition` edit)", "",
            f"Kinds: {', '.join(t['kinds'])}. Kinds drawn on the join itself: {', '.join(k for k in t['kinds'] if k not in t['page_kinds'])} (anchored by `word` or `beat`). "
            f"Kinds that only a beat can carry: {', '.join(t['page_kinds'])} (anchored by `beat`, and only a beat whose preset is `{t['page_beat_preset']}`: a script beat of that preset, or an `animation` of a block of that preset placed earlier in the list).", "",
            "## Effects (the `effect` edit: `kind`, `word_from`, `word_to`)", "",
            f"Kinds: {', '.join(e['kinds'])}. `punch` is a punch-in of the speaker's own shot (factor {e['punch_factor']}, at least {e['punch_min_seconds']} s); "
            f"{', '.join(e['grade_kinds'])} change the look of the shot (at least {e['grade_min_seconds']} s). Colour-layer grades ({', '.join(e['overlay_grades'])}) never overlap.", "",
            "## Looks (the `grade` edit, and `slot_grade`)", "",
            "One line for each look the renderer has: its id and what it does to the picture, put into words from its numbers.", ""]
    out += [f"- `{k}`: {v['looks']['about'][k]}." for k in v["looks"]["ids"]]
    out += ["", f"`grade` with `look` alone: the look of the whole video, at most one. With `word_from` and `word_to`: that look on those words only, at most {v['looks']['max_spans']} spans, and two looks on words never overlap. "
            f"A look is drawn first; the colour effects ({', '.join(e['grade_kinds'])}) are drawn over it. "
            "`slot_grade` with `slot` and `follow` true: the picture of that added layout takes the look of its words; by default a picture keeps its own colours. "
            "For Stop rule 4, a look counts as an admitted block: a filter or a colour look that is not listed takes the nearest look as a `grade` edit, and the gap's `nearest` is that look's id.", "",
            "## Zoom, caption and font choices", "",
            f"`zoom`: `mode` ({', '.join(z['modes'])}; default {z['default_mode']}), `factor` from 1 to {z['max']} (default {z['factor']}), `push_in` at least 0 (default {z['push_in']}). "
            f"`caption`: `block` and `position`. `font`: `role` ({', '.join(f['roles'])}), `id` of a font the project holds, `weight` ({f['weights'][0]} to {f['weights'][-1]} by 100).", "",
            "## Sound (only items of the project's library)", "",
            f"`audio_bed`: `item` (a music item), `gain_db` ({a['gain_db'][0]} to {a['gain_db'][1]}; default {a['bed_gain_db']}), `dropouts` ({', '.join(a['dropouts'])}). "
            f"`audio_event`: `event` ({', '.join(a['events'])}) and `item` (a sound-effect item). `audio_sfx_add`: `id` (s1 to s{v['limits']['sfx_max']}), `item`, and `word` or `beat`, "
            f"optional `gain_db` (default {a['sfx_gain_db']}).", "",
            "## The closed edits the proposal may use", "",
            "Every edit is an object with `op`, the keys below and a `why`. A proposal only adds: it never carries `id`, `remove` or `clear`. Word indices are the transcript's.", ""]
    for op in ALLOWED_OPS:
        out.append(f"- `{op}`: " + ", ".join(f"`{k}`" for k in v["ops"]["allowed"][op]))
    out += ["", "Refused whatever the direction says: " + ", ".join(f"`{o}`" for o in v["ops"]["word_ops"]) + " (the words are the person's); "
            + ", ".join(f"`{o}`" for o in v["ops"]["refused"] if o not in v["ops"]["word_ops"]) + " (the person's own choices).", ""]
    return "\n".join(out)


def render_json(v: dict) -> str:
    return json.dumps(v, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Generate the director's vocabulary files from their sources.")
    for flag in ("catalogue", "presets", "renderer-presets", "captions", "edl", "out-dir"):
        p.add_argument("--" + flag, required=True)
    p.add_argument("--check", action="store_true")
    a = p.parse_args(argv)
    try:
        v = build(read_json(a.catalogue), read_json(a.presets), read_json(a.renderer_presets), read_captions(a.captions), read_edl(a.edl))
    except (SourceError, KeyError, TypeError, ValueError) as e:
        print(f"cannot read the sources: {type(e).__name__} {e}", file=sys.stderr)
        return 2
    files = {"vocabulary.md": render_md(v), "vocabulary.json": render_json(v)}
    out = Path(a.out_dir)
    if a.check:
        differs = [n for n, text in files.items() if not (out / n).is_file() or (out / n).read_text(encoding="utf-8") != text]
        print(json.dumps({"ok": not differs, "differs": differs}))
        return 1 if differs else 0
    out.mkdir(parents=True, exist_ok=True)
    for n, text in files.items():
        (out / n).write_text(text, encoding="utf-8")
    print(json.dumps({"ok": True, "written": sorted(files)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
