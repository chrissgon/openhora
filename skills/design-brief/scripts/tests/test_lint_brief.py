"""Tests for skills/design-brief/scripts/lint_brief.py. Offline; every name and number below is fictional.

Run: uv run --with pytest pytest skills/design-brief/scripts/tests
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(rel: str, *args: str, cwd: Path | None = None, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / rel), *args], capture_output=True, text=True,
                          cwd=cwd, input=stdin, timeout=60)


# ---------- design-brief/lint_brief.py: SCREEN lists from the flows ----------

LINT_BRIEF = "skills/design-brief/scripts/lint_brief.py"


FLOWS_BOTH_SEPARATORS = """# Flows

## Screens

- SCREEN-1: Home. Purpose: introduce the site. Regions: hero (name, role), project list, footer. States: default, no JavaScript (theme toggle inert), reduced motion. Breakpoints: one column. Source: spec REQ-1.
- SCREEN-2: Post. Purpose: read a post. Regions: header, body. States: default; copied (feedback, 1 second); offline, cached copy shown. Breakpoints: one column. Source: spec REQ-2.

## Flows
"""


def screen_errors(tmp_path: Path, screen: str, content: str) -> list[str]:
    flows = tmp_path / "flows.md"
    flows.write_text(FLOWS_BOTH_SEPARATORS, encoding="utf-8")
    brief = tmp_path / "brief.md"
    brief.write_text(f"# Brief\n\n## Content\n\n{content}\n", encoding="utf-8")
    r = run(LINT_BRIEF, "--file", str(brief), "--type", "screen", "--values", "inline",
            "--flows", str(flows), "--screen", screen)
    return [e for e in json.loads(r.stdout)["errors"] if f"of {screen}" in e or "not found" in e]


def test_lint_brief_splits_lists_on_commas_or_semicolons():
    split = load(LINT_BRIEF, "lint_brief").split_list
    assert split("default, no JavaScript (theme toggle inert), reduced motion") == [
        "default", "no JavaScript (theme toggle inert)", "reduced motion"]
    assert split("default; copied (feedback, 1 second); offline, cached copy shown") == [
        "default", "copied (feedback, 1 second)", "offline, cached copy shown"]


def test_lint_brief_accepts_comma_separated_states(tmp_path):
    content = ("- Regions: hero, project list, footer\n- States:\n  - default\n"
               "  - no JavaScript: the toggle is inert\n  - reduced motion: no animation")
    assert screen_errors(tmp_path, "SCREEN-1", content) == []


def test_lint_brief_accepts_semicolon_separated_states(tmp_path):
    content = "- Regions: header, body\n- States:\n  - default\n  - copied: feedback\n  - offline, cached copy shown"
    assert screen_errors(tmp_path, "SCREEN-2", content) == []


def test_lint_brief_reports_a_state_missing_from_content(tmp_path):
    errors = screen_errors(tmp_path, "SCREEN-1", "- Regions: hero, project list, footer\n- States: default")
    assert errors == [
        "state 'no JavaScript (theme toggle inert)' of SCREEN-1 is not named in Content (looked for 'no javascript')",
        "state 'reduced motion' of SCREEN-1 is not named in Content (looked for 'reduced motion')"]


def test_lint_brief_eval_fixture_screens_keep_their_items():
    split = load(LINT_BRIEF, "lint_brief").split_list
    flows = (ROOT / "skills/design-brief/evals/files/docs-site/docs/design/flows.md").read_text(encoding="utf-8")
    states = re.search(r"SCREEN-3:.*?States:\s*(.*?)\.\s*Breakpoints:", flows).group(1)
    assert split(states) == ["default", "light and dark (from `data-mode`)", "theme colour applied",
                             "search entry point absent when the build has no search"]


# ---------- design-brief/lint_brief.py: --report and the command line ----------

def test_lint_brief_report_records_the_arguments_date_and_result(tmp_path):
    flows = tmp_path / "flows.md"
    flows.write_text(FLOWS_BOTH_SEPARATORS, encoding="utf-8")
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\n\n## Content\n\n- Regions: hero, project list, footer\n- States: default\n", encoding="utf-8")
    report = tmp_path / "lint.json"
    r = run(LINT_BRIEF, "--file", str(brief), "--type", "screen", "--values", "inline",
            "--flows", str(flows), "--screen", "SCREEN-1", "--report", str(report), "--json")
    text = report.read_text(encoding="utf-8")
    printed, saved = json.loads(r.stdout), json.loads(text)
    assert r.returncode == 1 and printed["ok"] is False and text.endswith("\n")
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", saved.pop("date"))
    assert saved == {"script": "lint_brief.py",
                     "arguments": {"--file": str(brief), "--type": "screen", "--values": "inline",
                                   "--flows": str(flows), "--screen": "SCREEN-1", "--json": True},
                     "ok": False, "summary": printed["summary"], "errors": printed["errors"],
                     "counts": printed["counts"]}
    assert printed["summary"].startswith(f"lint_brief FAILED: {len(printed['errors'])} errors; ")
    assert any("reduced motion" in e for e in saved["errors"])


def test_lint_brief_refuses_unknown_flags_and_prints_usage_errors_on_stderr(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\n", encoding="utf-8")
    base = (LINT_BRIEF, "--file", str(brief), "--type", "screen", "--values", "inline")
    for args in (("--reprot", str(tmp_path / "x.json")), ("--strict",)):
        r = run(*base, *args)
        assert r.returncode == 2 and "unknown argument" in r.stderr and r.stdout == ""
    assert not (tmp_path / "x.json").exists()
    r = run(LINT_BRIEF)
    assert r.returncode == 2 and r.stdout == "" and "--file" in r.stderr
    r = run(LINT_BRIEF, "--help")
    assert r.returncode == 0 and "--report" in r.stdout


def test_lint_brief_report_needs_a_writable_path(tmp_path):
    brief = tmp_path / "brief.md"
    brief.write_text("# Brief\n", encoding="utf-8")
    base = (LINT_BRIEF, "--file", str(brief), "--type", "screen", "--values", "inline")
    r = run(*base, "--report")
    assert r.returncode == 2 and "--report needs a value" in r.stderr
    r = run(*base, "--report", str(tmp_path / "absent" / "lint.json"))
    assert r.returncode == 2 and "cannot write the report" in r.stderr


# ---------- the project's sources: colours, few values, proposed texts ----------

WHOLE = """# Design brief: x

- Owner: design-brief
- Values: inline
- Direction: chosen: Quiet

## Summary

One image.

## Sources

- docs/brand/identity.md
{user}

## Subject

A bakery.

## Audience and voice

- Neighbours.

## Creative direction

- Direction A, "Quiet": one line on a plain ground.

## Visual language

{visual}

## Content

- **Size:** 1080 x 1350 px
- **Format:** PNG
- **Text:** below
{text}

## Constraints

- Values only from Visual language.

## Deliverables

- Round 1: one image.

## Evaluation criteria

- CRIT-1: a
- CRIT-2: b
- CRIT-3: c
- CRIT-4: d
- CRIT-5: e

## Attachments

- Send: this brief

## Prompt

```text
Direction: Quiet
```

## Open questions

- none

## Readiness

- Ready for design-execute: yes
"""
FOUR = "- Lora for text\n- Ink #2B2118, paper #FFF8EC, crust #B5651D, sage #7A8B69\n- Title 120 px"
POST = "```post\nThe oven opens at 6:30, from Tuesday to Saturday.\nCome early.\n```\n"


TITLE = '- Proposed text: "Up before the street" From: "Come early."'


def whole(tmp_path: Path, visual: str = FOUR, text: str = TITLE, user: str = "", sources=("identity", "post"),
          kind: str = "image") -> dict:
    files = {"identity": "Ink #2b2118, paper #FFF8EC, crust #B5651D, sage #7A8B69; white #FFF\n", "post": POST,
             "system": "- Brand: #1A6B3C\n"}
    brief = tmp_path / "brief.md"
    brief.write_text(WHOLE.replace("{visual}", visual).replace("{text}", text).replace("{user}", user), encoding="utf-8")
    flags = []
    for name in sources:
        (tmp_path / f"{name}.md").write_text(files[name], encoding="utf-8")
        flags += ["--source", str(tmp_path / f"{name}.md")]
    r = run(LINT_BRIEF, "--file", str(brief), "--type", kind, "--values", "inline", *flags)
    assert r.returncode in (0, 1), r.stderr
    return json.loads(r.stdout)


def test_lint_brief_passes_a_brand_of_four_colours_and_one_typeface(tmp_path):
    out = whole(tmp_path)
    assert out["ok"] is True and out["errors"] == [] and out["counts"]["hex_colours"] == 4


def test_lint_brief_takes_a_colour_of_any_source_in_any_case(tmp_path):
    visual = FOUR + "\n- Brand #1a6b3c, white #FFFFFF"
    assert whole(tmp_path, visual, text="", sources=("system", "identity"))["errors"] == []
    assert whole(tmp_path, visual, text="", sources=("identity",))["errors"] == ["colour #1A6B3C is in no source of the project"]


def test_lint_brief_refuses_an_invented_colour_once_wherever_it_stands(tmp_path):
    out = whole(tmp_path, FOUR + "\n- Glow #FF00AA", text=TITLE + "\n- a shape in #ff00aa")
    assert out["ok"] is False and out["errors"] == ["colour #FF00AA is in no source of the project"]


def test_lint_brief_takes_a_colour_the_user_said_and_counts_it(tmp_path):
    said = '- User, 2038-10-10: "o fundo desta e azul-marinho" (#10204A)'
    out = whole(tmp_path, FOUR + "\n- Ground #10204A", user=said)
    assert out["ok"] is True and "colours from the user's words: 1" in out["summary"]
    assert whole(tmp_path, FOUR + "\n- Ground #10204A", user="- a note (#10204A)")["ok"] is False
    alone = '- User, 2038-10-10: "look B" (#2B2118, #FFF8EC, #B5651D, #7A8B69)'
    assert whole(tmp_path, text="", user=alone, sources=())["ok"] is True


def test_lint_brief_with_colours_and_no_source_fails(tmp_path):
    assert any("no --source was given" in e for e in whole(tmp_path, sources=())["errors"])


def test_lint_brief_inline_still_needs_values_written_out(tmp_path):
    errors = whole(tmp_path, "- the tokens of the identity")["errors"]
    assert len(errors) == 3 and all(e.startswith("Visual language") for e in errors)


def test_lint_brief_takes_sizes_in_points(tmp_path):
    assert whole(tmp_path, FOUR.replace("120 px", "18 pt"))["errors"] == []


def test_lint_brief_never_takes_a_brief_or_a_result_as_a_source(tmp_path):
    old = tmp_path / "docs/design/briefs/old.md"
    old.parent.mkdir(parents=True)
    old.write_text("#FF00AA\n", encoding="utf-8")
    brief = tmp_path / "brief.md"
    brief.write_text(WHOLE, encoding="utf-8")
    for path in (old, brief):
        r = run(LINT_BRIEF, "--file", str(brief), "--type", "image", "--values", "inline", "--source", str(path))
        assert r.returncode == 2 and "not a source of the project" in r.stderr and r.stdout == ""


def test_lint_brief_takes_a_proposed_text_that_quotes_its_sentence(tmp_path):
    for line in ('- Proposed text: "Bread at 6:30" From: "The oven opens at 6:30, from Tuesday to Saturday."',
                 '- **Proposed text:** \u201cSet the alarm\u201d **From:** \u201cCome early.\u201d (title, 120 px)'):
        out = whole(tmp_path, text=line)
        assert out["errors"] == [] and out["counts"]["proposed_texts"] == 1 and out["summary"].endswith("proposed texts: 1")


def test_lint_brief_refuses_a_proposed_text_with_another_number_or_no_sentence(tmp_path):
    line = '- Proposed text: "{}" From: "{}"'
    real = "The oven opens at 6:30, from Tuesday to Saturday."
    assert whole(tmp_path, text=line.format("Bread at 5:30", real))["errors"] == [
        "proposed text 'Bread at 5:30': the number 5 is not in its From sentence"]
    assert any("word for word" in e for e in whole(tmp_path, text=line.format("Best in town", "We are the best."))["errors"])
    assert any("is written" in e for e in whole(tmp_path, text='- Proposed text: "Best in town"')["errors"])


def test_lint_brief_refuses_a_proposed_text_that_is_its_sentence_again(tmp_path):
    line = '- Proposed text: "{}" From: "Come early."'
    for words in ("Come early.", "come early", "Come early!"):
        assert any("From sentence again" in e for e in whole(tmp_path, text=line.format(words))["errors"])
    assert whole(tmp_path, text=line.format("The first loaf waits for no one"))["errors"] == []


def test_lint_brief_refuses_the_post_itself_in_place_of_a_title(tmp_path):
    copied = '- Headline: "Come early." From: "Come early."\n- Subline: "The oven opens at 6:30, from Tuesday to Saturday."'
    for text in ("", copied):
        errors = whole(tmp_path, text=text)["errors"]
        assert len(errors) == 1 and errors[0].startswith("the image of post.md has no title: write one in Content")


def test_lint_brief_asks_a_title_for_each_post(tmp_path):
    other = tmp_path / "wax.md"
    other.write_text("```post\nWax the chain.\n```\n", encoding="utf-8")
    brief = tmp_path / "brief.md"
    assert whole(tmp_path)["errors"] == []
    r = run(LINT_BRIEF, "--file", str(brief), "--type", "image", "--values", "inline", "--source", str(tmp_path / "identity.md"),
            "--source", str(tmp_path / "post.md"), "--source", str(other))
    errors = json.loads(r.stdout)["errors"]
    assert len(errors) == 1 and errors[0].startswith("the image of wax.md has no title")


def test_lint_brief_lets_the_user_or_a_document_put_the_post_on_the_image(tmp_path):
    copied = '- Text: "Come early."'
    flow = '- Words asked: "The text on each image is what the recorded direction says goes there, in the post\'s own words" By: user'
    assert whole(tmp_path, text=copied, user=flow)["errors"] == []
    guide = tmp_path / "identity.md"
    line = '- Words asked: "{}" By: docs/brand/identity.md'
    real = "Ink #2b2118, paper #FFF8EC"
    assert whole(tmp_path, text=copied, user=line.format(real))["errors"] == [] and guide.exists()
    for wrong in (line.format("The image carries the post."), line.format("Come early.").replace("docs/brand/identity.md", "post.md"),
                  "- Words asked: the post"):
        errors = whole(tmp_path, text=copied, user=wrong)["errors"]
        assert len(errors) == 1 and errors[0].startswith("the line is written 'Words asked:")


def test_lint_brief_wants_the_post_it_names_among_the_sources(tmp_path):
    named = "- docs/marketing/content/2038-11-04-forno.md"
    assert whole(tmp_path, text="", user=named, sources=("identity",))["errors"] == [
        "Sources names the post 2038-11-04-forno.md; pass that file with --source too"]


REAL = "The oven opens at 6:30, from Tuesday to Saturday."


def test_lint_brief_refuses_a_sentence_of_the_post_under_a_longer_from(tmp_path):
    line = '- Proposed text: "{}" From: "' + REAL + ' Come early."'
    for words in ("Come early", REAL, "Come early. " + REAL):
        assert any("or a sentence of the post" in e for e in whole(tmp_path, text=line.format(words))["errors"]), words
    assert whole(tmp_path, text=line.format("Early bread, from 6:30"))["errors"] == []


def test_lint_brief_reads_the_title_in_content_only(tmp_path):
    out = whole(tmp_path, text="")
    assert len(out["errors"]) == 1
    brief = tmp_path / "brief.md"
    brief.write_text(brief.read_text(encoding="utf-8").replace("Direction: Quiet\n```", "Direction: Quiet\n" + TITLE + "\n```"), encoding="utf-8")
    r = run(LINT_BRIEF, "--file", str(brief), "--type", "image", "--values", "inline", "--source", str(tmp_path / "identity.md"),
            "--source", str(tmp_path / "post.md"))
    assert json.loads(r.stdout)["errors"] == out["errors"]


def test_lint_brief_takes_only_the_word_user_for_the_user(tmp_path):
    line = '- Words asked: "put the post on it" By: {}'
    for who in ("user", "the user", "User.", "`user`, in the request"):
        assert whole(tmp_path, text="", user=line.format(who))["errors"] == [], who
    for who in ("user-notes.md", "users", "userland"):
        assert len(whole(tmp_path, text="", user=line.format(who))["errors"]) == 1, who


def test_lint_brief_takes_a_file_name_with_a_stop_after_it(tmp_path):
    line = '- Words asked: "Ink #2b2118" By: {}'
    for who in ("docs/brand/identity.md.", "`docs/brand/identity.md`.", "docs/brand/identity.md, Colours"):
        assert whole(tmp_path, text="", user=line.format(who))["errors"] == [], who


def test_lint_brief_ends_from_at_its_own_quote(tmp_path):
    for tail in ('(font "Lora")', '(Lora 700, 120 px, ground "Paper")', '; the name "Forno" under it "small"'):
        assert whole(tmp_path, text=f'- Proposed text: "Bread at 6:30" From: "{REAL}" {tail}')["errors"] == [], tail
    (tmp_path / "quoted.md").write_text('```post\nShe said "go" at 5 and left.\n```\n', encoding="utf-8")
    brief = tmp_path / "brief.md"
    for words, errors in (("Gone at 5", 0), ("Gone at 7", 1)):
        whole(tmp_path, text=f'- Proposed text: "{words}" From: "She said "go" at 5 and left."')
        r = run(LINT_BRIEF, "--file", str(brief), "--type", "image", "--values", "inline", "--source", str(tmp_path / "identity.md"),
                "--source", str(tmp_path / "quoted.md"))
        assert len(json.loads(r.stdout)["errors"]) == errors, words


def test_lint_brief_open_directions_wait_for_the_user(tmp_path):
    two = '- Direction A, "Quiet": x\n- Direction B, "Loaf": y'
    def errors(header, ready):
        brief = tmp_path / "brief.md"
        text = (WHOLE.replace("{visual}", FOUR).replace("{text}", "").replace("{user}", "").replace("- Direction: chosen: Quiet", header)
                .replace('- Direction A, "Quiet": one line on a plain ground.', two).replace("design-execute: yes", f"design-execute: {ready}"))
        brief.write_text(text, encoding="utf-8")
        (tmp_path / "s.md").write_text(FOUR, encoding="utf-8")
        r = run(LINT_BRIEF, "--file", str(brief), "--type", "image", "--values", "inline", "--source", str(tmp_path / "s.md"))
        return json.loads(r.stdout)["errors"]
    assert errors("- Direction: open: 2 directions", "no, because OPEN-1") == []
    assert errors("- Direction: chosen: all, drawn to compare", "yes") == []
    assert errors("- Direction: open: 2 directions", "yes") == ["the directions are open, so Readiness is no until the user chooses one"]


def test_lint_brief_refuses_a_proposed_text_outside_an_image(tmp_path):
    line = '- Proposed text: "Come early" From: "Come early."'
    assert any("only an image brief may" in e for e in whole(tmp_path, text=line, kind="logo")["errors"])


def test_lint_brief_asks_no_typeface_of_an_image_without_words(tmp_path):
    bare = FOUR.replace("- Lora for text\n", "")
    asked = '- Words asked: "no words on it" By: user'
    assert whole(tmp_path, bare, text="- **Text:** none", user=asked)["errors"] == []
    assert len(whole(tmp_path, bare, text='- **Text:** "Early bread"', user=asked)["errors"]) == 1


def test_lint_brief_takes_a_typeface_with_a_number_or_a_weight(tmp_path):
    for face in ("Source Sans 3 for titles", "Lora 700 for titles", "IBM Plex Sans for text"):
        assert whole(tmp_path, FOUR.replace("Lora for text", face))["errors"] == [], face


def test_lint_brief_reads_a_curly_apostrophe_as_a_straight_one(tmp_path):
    (tmp_path / "said.md").write_text("```post\nDon\u2019t be late.\n```\n", encoding="utf-8")
    whole(tmp_path, text='- Proposed text: "Up before the street" From: "Don\'t be late."')
    r = run(LINT_BRIEF, "--file", str(tmp_path / "brief.md"), "--type", "image", "--values", "inline",
            "--source", str(tmp_path / "identity.md"), "--source", str(tmp_path / "said.md"))
    assert json.loads(r.stdout)["errors"] == []


def test_lint_brief_refuses_an_invented_short_colour(tmp_path):
    assert whole(tmp_path, FOUR + "\n- Paper #FFF")["errors"] == []
    assert whole(tmp_path, FOUR + "\n- Glow #F0A")["errors"] == ["colour #FF00AA is in no source of the project"]
    said = '- User, 2038-10-10: "pink" (#F0A)'
    assert whole(tmp_path, FOUR + "\n- Glow #F0A", user=said)["errors"] == []


def test_lint_brief_reads_the_words_asked_in_sources_only(tmp_path):
    errors = whole(tmp_path, text='- the post\n- Words asked: "put the post on it" By: user')["errors"]
    assert len(errors) == 1 and errors[0].startswith("the image of post.md has no title")
