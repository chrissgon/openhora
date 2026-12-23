"""Tests for `check` of listing_budget.py: whether the skill list of this machine has room.

Offline, no model and no harness. Every home, project and skills folder is made up under the test's temporary
folder and given to `check` as its environment; nothing reads or writes the real ones.

Run: uv run --with pytest pytest adapters/claude-code/tests
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
VAR = "SLASH_COMMAND_TOOL_CHAR_BUDGET"
spec = importlib.util.spec_from_file_location("listing_check", ROOT / "adapters/claude-code/listing_budget.py")
lb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lb)


class Box:
    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.home, self.proj = tmp / "home", tmp / "proj"
        self.home.mkdir()
        self.proj.mkdir()
        self.env = {"HOME": str(self.home)}
        self.user = self.home / ".claude"
        self.personal = self.user / "skills"

    def skill(self, name, description="Invented work, used when it is asked for.", folder=None, header=None, body="# Demo\n"):
        folder = (folder or self.personal) / name
        folder.mkdir(parents=True, exist_ok=True)
        header = f"name: {name}\ndescription: {description}" if header is None else header
        (folder / "SKILL.md").write_text(f"---\n{header}\n---\n{body}", encoding="utf-8")
        return folder

    def settings(self, data, path=None):
        path = path or self.user / "settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    def room(self, value, path=None):
        return self.settings({"env": {VAR: str(value)}}, path)

    def check(self, project=None):
        return lb.check(project=str(project) if project else None, environ=self.env)


@pytest.fixture
def box(tmp_path):
    return Box(tmp_path.resolve())


def size(name, text):
    return len(f"- {name}: {text}\n")


def test_the_shared_arithmetic():
    assert lb.listing_line("a", "b") == "- a: b\n"
    assert lb.need(100) == 11000 and lb.need(40000) == 50000 and lb.need(40001) == 51000


def test_compute_is_unchanged():
    out = lb.compute("all")
    chars = out["characters"]
    budget = max(200000, -(-(chars + max(10000, -(-chars // 4))) // 1000) * 1000)
    assert out == {"pack": "all", "skills": out["skills"], "characters": chars, "margin": budget - chars, "budget": budget}


def test_an_empty_home_has_no_skill(box):
    out = box.check()
    assert out["state"] == "none" and out["skills"] == 0 and out["characters"] == 0 and "fix" not in out
    assert out["room"] is None and out["room_from"] is None and str(box.personal) in out["folders"]
    assert not any("Not counted" in n for n in out["notes"])
    assert any("--project" in n for n in out["notes"])


def build_wb(box, pack="default"):
    wb = box.tmp / "wb"
    for rel in ("adapters/claude-code/build.py", "adapters/claude-code/listing_budget.py",
                "adapters/claude-code/plugin.json", "scripts/select_skills.py", "scripts/validate.py"):
        (wb / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, wb / rel)
    (wb / "agents").mkdir()
    for name, text in (("eng-alpha", "An invented skill of these tests."), ("eng-beta", "A second invented one.")):
        box.skill(name, text, folder=wb / "skills")
    (wb / "packs").mkdir()
    (wb / "packs" / "default.txt").write_text("*\n", encoding="utf-8")
    (wb / "packs" / "one.txt").write_text("eng-alpha\n", encoding="utf-8")
    subprocess.run([sys.executable, str(wb / "adapters/claude-code/build.py"), "--pack", pack], check=True,
                   capture_output=True)
    box.personal.mkdir(parents=True)
    (box.personal / "openhora").symlink_to(wb / "adapters/claude-code/build" / pack)
    return wb


def computed(wb, pack):
    r = subprocess.run([sys.executable, str(wb / "adapters/claude-code/listing_budget.py"), "compute", "--pack", pack],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


@pytest.mark.parametrize("pack", ["default", "one"])
def test_a_real_build_counts_what_compute_counts(box, pack):
    wb = build_wb(box, pack)
    out = box.check()
    assert out["characters"] == computed(wb, pack)["characters"] and out["skills"] == computed(wb, pack)["skills"]


def test_only_part_of_a_pack_is_present_and_a_dangling_link_is_named(box):
    wb = build_wb(box)
    shutil.rmtree(wb / "skills" / "eng-beta")
    out = box.check()
    assert out["skills"] == 1 and out["characters"] == size("openhora:eng-alpha", "An invented skill of these tests.")
    assert any("eng-beta" in n and "install again" in n for n in out["notes"])
    shutil.rmtree(wb)
    out = box.check()
    assert out["state"] == "none" and any(str(box.personal / "openhora") in n for n in out["notes"])


def plugin(box, name="tool-kit", folder=None):
    folder = (folder or box.personal) / name
    (folder / ".claude-plugin").mkdir(parents=True)
    (folder / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": name}), encoding="utf-8")
    box.skill("one", "Short.", folder=folder / "skills")
    return folder


def test_a_plugin_folders_skills_are_listed_under_its_name_and_apart(box):
    plugin(box)
    box.skill("one", "Short.")
    box.room(100000)
    out = box.check()
    assert out["skills"] == 2 and out["characters"] == size("tool-kit:one", "Short.") + size("one", "Short.")
    assert out["state"] == "fits" and "fix" not in out


def test_the_boundaries_of_short_tight_and_fits(box):
    box.skill("one", "x" * 1000)
    chars = size("one", "x" * 1000)
    for room, state in ((chars - 1, "short"), (chars, "tight"), (lb.need(chars) - 1, "tight"), (lb.need(chars), "fits")):
        path = box.room(room)
        out = box.check()
        assert (out["state"], out["room"], out["room_from"]) == (state, room, str(path)), room
        assert ("fix" in out) == (state != "fits")
    assert f"{chars:,}" in out["detail"]


def test_a_skill_of_someone_else_is_counted_and_turns_fits_into_tight_and_short(box):
    build_wb(box)
    chars = box.check()["characters"]
    box.room(lb.need(chars))
    assert box.check()["state"] == "fits"
    box.skill("foreign", "y" * 1500)
    assert box.check()["state"] == "tight"
    box.skill("foreign-two", "z" * 1500)
    for n in range(10):
        box.skill(f"foreign-{n}", "z" * 1500)
    out = box.check()
    assert out["state"] == "short" and out["skills"] == 14
    assert str(box.user / "settings.json") in out["fix"] and "200000" in out["fix"] and "new session" in out["fix"]


def test_unset_says_what_is_needed_and_where_to_set_it(box):
    box.skill("one")
    out = box.check()
    assert out["state"] == "not-set" and out["room"] is None
    assert "8,000" in out["detail"] and "1%" in out["detail"] and f"{out['characters']:,}" in out["detail"]
    assert str(box.user / "settings.json") in out["fix"] and lb.line(200000) in out["fix"]
    assert any("Not counted" in n for n in out["notes"])
    assert str(box.proj / ".claude" / "settings.json") in box.check(box.proj)["fix"]
    assert "1% of its context" in out["detail"]
    box.settings({"skillListingBudgetFraction": 0.02})
    assert "skillListingBudgetFraction" in box.check()["detail"] and "1%" not in box.check()["detail"]


def test_the_precedence_is_local_project_user_shell(box):
    box.skill("one")
    box.env[VAR] = "400000"
    out = box.check(box.proj)
    assert (out["room"], out["room_from"]) == (400000, "the shell")
    for value, path in ((300000, box.user / "settings.json"), (250000, box.proj / ".claude" / "settings.json"),
                        (220000, box.proj / ".claude" / "settings.local.json")):
        box.room(value, path)
        out = box.check(box.proj)
        assert (out["room"], out["room_from"]) == (value, str(path))
    box.room(1, box.proj / ".claude" / "settings.local.json")
    assert str(box.proj / ".claude" / "settings.local.json") in box.check(box.proj)["fix"]


def test_a_short_value_from_the_shell_is_fixed_in_a_settings_file(box):
    box.skill("one")
    box.env[VAR] = "1"
    out = box.check()
    assert out["state"] == "short" and str(box.user / "settings.json") in out["fix"]


def test_a_subfolder_reads_the_parents_skills_and_the_roots_local_file(box):
    (box.proj / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    sub = box.proj / "packages" / "web"
    sub.mkdir(parents=True)
    box.skill("top", folder=box.proj / ".claude" / "skills")
    box.skill("near", folder=sub / ".claude" / "skills")
    box.skill("above", folder=box.tmp / ".claude" / "skills")
    local = box.room(100000, box.proj / ".claude" / "settings.local.json")
    box.room(5, box.proj / ".claude" / "settings.json")  # the shared file is read from the folder itself only
    out = box.check(sub)
    assert out["skills"] == 2 and (out["room"], out["room_from"]) == (100000, str(local))
    shutil.rmtree(box.proj / ".git") if (box.proj / ".git").is_dir() else (box.proj / ".git").unlink()
    out = box.check(sub)
    assert out["skills"] == 1 and out["room"] is None


def test_a_repository_at_the_home_folder_does_not_lend_its_local_file(box):
    (box.home / ".git").mkdir()
    sub = box.home / "work"
    sub.mkdir()
    box.skill("one")
    box.room(5, box.user / "settings.local.json")
    assert box.check(sub)["room"] is None


def test_personal_wins_over_project_and_one_target_counts_once(box):
    box.skill("same", "Personal.")
    box.skill("same", "Project, a longer one.", folder=box.proj / ".claude" / "skills")
    target = box.skill("linked", folder=box.tmp / "elsewhere")
    (box.personal / "linked").symlink_to(target)
    (box.proj / ".claude" / "skills" / "other-name").symlink_to(target)
    out = box.check(box.proj)
    assert out["skills"] == 2
    assert out["characters"] == size("same", "Personal.") + size("linked", "Invented work, used when it is asked for.")


def test_a_dangling_link_is_named_and_synced_is_skipped(box):
    box.skill("one")
    box.skill("cloud", folder=box.personal / "synced")
    (box.personal / "synced" / "SKILL.md").write_text("---\ndescription: no\n---\n", encoding="utf-8")
    (box.personal / "gone").symlink_to(box.tmp / "nowhere")
    out = box.check()
    assert out["skills"] == 1 and any(str(box.personal / "gone") in n for n in out["notes"])


PLANTED = "planted-marker-in-a-file"


def broken(path: Path, kind: str, box):
    path.parent.mkdir(parents=True, exist_ok=True)
    if kind == "fifo":
        os.mkfifo(path)
    elif kind == "dangling":
        path.symlink_to(box.tmp / "nowhere")
    elif kind == "folder":
        path.mkdir()
    else:
        path.write_bytes({"broken": f'{{"a": "{PLANTED}",'.encode(), "array": f'["{PLANTED}"]'.encode(),
                          "env": f'{{"env": "{PLANTED}"}}'.encode(), "bytes": b"\xff\xfe" + PLANTED.encode(),
                          "deep": b"[" * 100000}[kind])


@pytest.mark.parametrize("kind", ["fifo", "dangling", "folder", "broken", "array", "env", "bytes", "deep"])
def test_a_settings_file_that_cannot_be_read_is_not_known_and_never_quoted(box, kind):
    box.skill("one")
    broken(box.proj / ".claude" / "settings.json", kind, box)
    out = box.check(box.proj)
    assert out["state"] == "not-known" and str(box.proj / ".claude" / "settings.json") in out["detail"]
    assert out["fix"] and PLANTED not in json.dumps(out)
    # It wins over "none": with no skill at all the file is still said to be broken.
    shutil.rmtree(box.personal)
    assert box.check(box.proj)["state"] == "not-known"


@pytest.mark.parametrize("value", ["lots", "0", "-5", "1_", "1.5e0", "1e999", "+5", "", None, True, "x" * 80])
def test_a_value_that_is_not_a_whole_number_above_zero_is_not_known(box, value):
    box.skill("one")
    box.settings({"env": {VAR: value}, "other": PLANTED})
    out = box.check()
    assert out["state"] == "not-known" and VAR in out["detail"] and str(box.user / "settings.json") in out["detail"]
    assert out["room"] is None and PLANTED not in json.dumps(out) and "x" * 41 not in json.dumps(out)


@pytest.mark.parametrize("value, room", [("250_000", 250000), ("2e5", 200000), ("1.5E+5", 150000), (" 300000 ", 300000), (7, 7)])
def test_the_spellings_claude_code_reads_are_read(box, value, room):
    box.skill("one")
    box.settings({"env": {VAR: value}})
    assert box.check()["room"] == room


def test_the_overrides(box):
    for name in ("on", "name-only", "user-only", "off"):
        box.skill(name, "Text.")
    plugin(box)
    box.settings({"skillOverrides": {"on": "on", "name-only": "name-only", "user-only": "user-invocable-only",
                                     "off": "off", "one": "off", "tool-kit:one": "off"}})
    out = box.check()
    assert out["skills"] == 3
    assert out["characters"] == size("on", "Text.") + len("- name-only\n") + size("tool-kit:one", "Short.")


def test_what_the_header_says(box):
    box.skill("hidden", header="description: Never listed.\ndisable-model-invocation: true")
    box.skill("long", "a" * 2000)
    box.skill("both", header="description: First.\nwhen_to_use: Second.")
    box.skill("bare", header="name: bare", body="\n\n# The first line\nThe second.\n")
    out = box.check()
    assert out["skills"] == 3
    assert out["characters"] == (size("long", "a" * 1536) + size("both", "First. Second.")
                                 + size("bare", "# The first line"))
    box.settings({"skillListingMaxDescChars": 10})
    assert box.check()["characters"] == size("long", "a" * 10) + size("both", "First. Sec") + size("bare", "# The firs")


@pytest.mark.parametrize("content", [f"---\nname: {PLANTED}\n  more\n---\n", f"---\ndescription: {PLANTED}\n",
                                     f"\ufeff---\ndescription: {PLANTED}\n---\n"])
def test_a_header_that_cannot_be_read(box, content):
    path = box.skill("odd") / "SKILL.md"
    path.write_text(content, encoding="utf-8")
    # Its text takes at most the cap: the answer stands when it is the same at both ends, and the file is always named.
    for room, state in ((None, "not-set"), (100000, "fits"), (11500, "not-known"), (1000, "not-known"), (1, "short")):
        if room:
            box.room(room)
        out = box.check()
        assert out["state"] == state and out["characters"] == len("- odd\n") and PLANTED not in json.dumps(out)
        assert str(path) in " ".join(out["notes"])
        assert ("between 6 and 1,544" if state == "not-known" else "at least 6 ") in out["detail"]
        assert ("fix" in out) == (state != "fits")


@pytest.mark.parametrize("header, text", [
    ("description: One line\n  and a second.", "One line and a second."),
    ('description: "One line\n  and a second."', "One line and a second."),
    ("description: >+\n  One line\n\n  and a second.\nlicense: MIT", "One line and a second."),
    ("description: Short.\nhooks:\n  PreToolUse:\n    - matcher: \"Bash\"\n      hooks:\n        - type: command", "Short."),
    ("description: Short.\nwhen_to_use: Later\n  on.", "Short. Later on."),
])
def test_an_ordinary_header_outside_the_small_parser_is_read(box, header, text):
    box.skill("odd", header=header)
    out = box.check()
    assert out["characters"] == size("odd", text) and "could not read" not in json.dumps(out)


def test_a_hidden_skill_with_a_comment_and_nothing_else_needs_no_room(box):
    box.skill("hidden", header="description: Never.\ndisable-model-invocation: true  # by hand only")
    out = box.check()
    assert out["state"] == "none" and "hidden" in out["detail"] and "fix" not in out


@pytest.mark.parametrize("kind", ["fifo", "dangling", "folder", "bytes"])
def test_a_skill_file_that_cannot_be_read_is_not_known(box, kind):
    path = box.personal / "odd" / "SKILL.md"
    broken(path, kind, box)
    box.room(1000)  # enough for the name, not for the longest text it may have
    out = box.check()
    assert out["state"] == "not-known" and str(path) in " ".join(out["notes"]) and PLANTED not in json.dumps(out)


def test_a_folder_that_cannot_be_listed_is_not_none(box):
    box.user.mkdir()
    box.personal.write_text("a file where the folder should be", encoding="utf-8")
    out = box.check()
    assert out["state"] == "not-known" and str(box.personal) in out["detail"]
    box.personal.unlink()
    folder = plugin(box)
    shutil.rmtree(folder / "skills")
    (folder / "skills").symlink_to(box.tmp / "nowhere")
    assert box.check()["state"] == "not-known"


def test_a_project_that_is_not_there(box):
    out = box.check(box.tmp / "missing")
    assert out["state"] == "not-known" and str(box.tmp / "missing") in out["detail"] and out["fix"]


def test_the_config_folder_and_the_skills_dir_variable(box):
    other = box.tmp / "config"
    box.env["CLAUDE_CONFIG_DIR"] = str(other)
    box.skill("moved", folder=other / "skills")
    box.skill("left", folder=box.personal)
    box.room(100000, other / "settings.json")
    box.env["CLAUDE_SKILLS_DIR"] = str(box.tmp / "cc")
    out = box.check()
    assert out["skills"] == 1 and out["room"] == 100000
    assert any("CLAUDE_SKILLS_DIR" in n and "not counted" in n for n in out["notes"])
    box.env["CLAUDE_SKILLS_DIR"] = str(other / "skills")
    assert not any("CLAUDE_SKILLS_DIR" in n for n in box.check()["notes"])


def snapshot(folder: Path):
    out = {}
    for base, dirs, names in os.walk(folder):
        for name in dirs + names:
            p = os.path.join(base, name)
            st = os.lstat(p)
            content = Path(p).read_bytes() if os.path.isfile(p) else (os.readlink(p) if os.path.islink(p) else None)
            out[p] = (st.st_mtime_ns, st.st_mode, content)
    return out


def test_check_changes_nothing(box):
    build_wb(box)
    box.room(1)
    box.skill("one", folder=box.proj / ".claude" / "skills")
    before = snapshot(box.tmp)
    assert box.check(box.proj)["state"] == "short"
    assert snapshot(box.tmp) == before


def test_a_plugin_is_named_by_its_manifest_and_counted_once(box):
    folder = plugin(box, "tool-kit")
    (folder / ".claude-plugin" / "plugin.json").write_text('{"name": "kit"}', encoding="utf-8")
    (box.personal / "again").symlink_to(folder)
    out = box.check()
    assert out["skills"] == 1 and out["characters"] == size("kit:one", "Short.")


def test_the_other_places_of_a_plugins_skills(box):
    folder = plugin(box, "kit")
    box.skill("two", "Short.", folder=folder / "extra")
    box.skill("alone", "Short.", folder=folder / "more")
    manifest = folder / ".claude-plugin" / "plugin.json"
    manifest.write_text(json.dumps({"name": "kit", "skills": ["./extra/", "./more/alone"]}), encoding="utf-8")
    assert box.check()["characters"] == sum(size(f"kit:{n}", "Short.") for n in ("one", "two", "alone"))
    shutil.rmtree(folder / "skills")
    manifest.write_text('{"name": "kit"}', encoding="utf-8")
    (folder / "SKILL.md").write_text("---\ndescription: Short.\n---\n", encoding="utf-8")
    out = box.check()
    assert out["skills"] == 1 and out["characters"] == size("kit:kit", "Short.")


def test_a_broken_manifest_is_said_whatever_the_state(box):
    manifest = plugin(box) / ".claude-plugin" / "plugin.json"
    manifest.write_text("{" + PLANTED, encoding="utf-8")
    assert box.check()["state"] == "not-known"
    box.room(5)
    out = box.check()
    assert out["state"] == "short" and str(manifest) in " ".join(out["notes"]) and PLANTED not in json.dumps(out)


def test_a_linked_worktree_reads_the_main_checkouts_local_file_and_skills(box):
    main, tree = box.proj, box.tmp / "tree"
    inner = main / ".git" / "worktrees" / "tree"
    inner.mkdir(parents=True)
    (inner / "commondir").write_text("../..\n", encoding="utf-8")
    tree.mkdir()
    (tree / ".git").write_text(f"gitdir: {inner}\n", encoding="utf-8")
    box.skill("top", folder=main / ".claude" / "skills")
    local = box.room(5, main / ".claude" / "settings.local.json")
    out = box.check(tree)
    assert out["state"] == "short" and out["skills"] == 1 and out["room_from"] == str(local)
    box.skill("mine", "Its own.", folder=tree / ".claude" / "skills")
    assert box.check(tree)["characters"] == size("mine", "Its own.")


def test_the_same_name_at_two_levels_of_a_repository_counts_twice(box):
    (box.proj / ".git").mkdir()
    sub = box.proj / "web"
    for folder in (box.proj, sub):
        box.skill("deploy", "Short.", folder=folder / ".claude" / "skills")
    assert box.check(sub)["skills"] == 2


def test_reserved_names_are_not_counted(box):
    for name in ("Synced", "anthropic-skills"):
        box.skill(name)
    assert box.check()["state"] == "none"


def test_a_loop_of_links_is_named(box):
    box.skill("one")
    (box.personal / "loop").symlink_to(box.personal / "loop")
    assert str(box.personal / "loop") in " ".join(box.check()["notes"])


def test_a_large_installation_is_advised_more_than_the_fixed_value(box):
    for n in range(150):
        box.skill(f"skill-{n}", "a" * 1536)
    out = box.check()
    assert f'"{lb.need(out["characters"])}"' in out["fix"] and lb.need(out["characters"]) > lb.FIXED_BUDGET
    path = box.room(5)
    assert box.check()["fix"].startswith(f'set {VAR} to "') and str(path) in box.check()["fix"]


@pytest.mark.parametrize("header", ["description: Use when: the person asks\ndisable-model-invocation: true",
                                    "description: \"One\" and \"two\"\ndisable-model-invocation: true"])
def test_a_header_that_may_not_be_valid_is_named_and_its_flag_is_not_obeyed(box, header):
    path = box.skill("odd", header=header) / "SKILL.md"
    box.skill("fine", header="description: \"Use when: asked\"  # a: note\nargument-hint: https://demo.example\nmore: 'it''s: one'")
    box.room(200000)
    out = box.check()
    (note,) = [n for n in out["notes"] if "may not be valid" in n]
    assert out["skills"] == 2 and str(path) in note and "fine" not in note


def test_no_skill_of_this_checkout_has_an_odd_header():
    for path in sorted((ROOT / "skills").glob("*/SKILL.md")):
        header, _ = lb.split_frontmatter(str(path))
        assert not lb._odd_header(header), path


@pytest.mark.parametrize("header", ['"description": Long.', "'description': Long.", "description : Long.", "{name: x, description: Long.}"])
def test_a_description_under_another_spelling_is_not_taken_for_none(box, header):
    path = box.skill("odd", header=header) / "SKILL.md"
    assert str(path) in " ".join(box.check()["notes"])


def test_a_personal_skill_does_not_hide_a_project_plugin(box):
    box.skill("kit", "Short.")
    plugin(box, "kit", folder=box.proj / ".claude" / "skills")
    assert box.check(box.proj)["skills"] == 2


def test_a_plugin_the_settings_turn_off_is_said(box):
    plugin(box, "kit")
    box.settings({"enabledPlugins": {"kit@skills-dir": False, "other@somewhere": False}})
    (note,) = [n for n in box.check()["notes"] if "turn off" in n]
    assert "kit" in note and "other" not in note
