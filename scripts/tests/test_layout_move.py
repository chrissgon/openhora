"""scripts/layout_move.py: a file of a person's project moves only after the typed word in a real terminal, is never
overwritten and is never written outside the project."""
from __future__ import annotations

import errno
import importlib.util
import os
import select
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "layout_move.py"
CHECK = ROOT / "scripts" / "layout_check.py"
INIT = ROOT / "skills" / "core-project-init" / "scripts" / "init_project.py"
sys.dont_write_bytecode = True

pty = pytest.importorskip("pty")

HEAD = "These files are not where the project keeps this kind of file. Nothing has moved yet."
ASK = ("Do this when no work is running in the project and no approved post is waiting to go out. To move these "
       "{n} files, type \"move\" and press Enter. Any other answer moves nothing.")
DONE = "{n} files moved. The links inside the documents were not changed."
NOTHING = "Nothing moved."
STOPPED = ("Stopped at {file}: {reason}. {n} files had already moved; the others are where they were. "
           "Run this again to see what is left.")
NOW_IGNORED = "git keeps this file today and will ignore it there"
NOW_KEPT = "git ignores this file today and will keep it there"
UNCOMMITTED = "it has changes not committed yet"
MENTIONS = "these files mention the old place: "

FILES = ("a.svg", "b.svg", "c.svg")
OLD, NEW = "docs/marketing/pieces/", "docs/brand/pieces/"


def env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "PYTHONDONTWRITEBYTECODE"}


def git(root, *args):
    subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@t.example", *args],
                   cwd=root, check=True, capture_output=True, env=env())


def put(root, rel, text="x\n"):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def owned_by(skill, more=""):
    return f"# Note\n\n- Owner: {skill}\n- Status: draft\n{more}"


def project(tmp_path, docs="all", rows="", names=FILES):
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run([sys.executable, str(INIT), "--root", str(root), "--apply", "--autonomy", "end",
                    "--name", "Lumen Ledger", "--docs", docs], check=True, capture_output=True, env=env())
    if rows:
        state = root / "docs/workbench/state.md"
        text = state.read_text(encoding="utf-8")
        marker = "|----------|-------------|--------|---------|\n"
        assert marker in text
        state.write_text(text.replace(marker, marker + rows), encoding="utf-8")
    for name in names:
        put(root, OLD + name, f"<svg>{name}</svg>\n")
    return root


def snapshot(folder):
    """Every entry below folder, outside .git, with what it holds."""
    held = {}
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in dirs + files:
            path = os.path.join(base, name)
            rel = os.path.relpath(path, folder)
            if os.path.islink(path):
                held[rel] = ("link", os.readlink(path))
            elif os.path.isdir(path):
                held[rel] = ("folder",)
            else:
                with open(path, "rb") as f:
                    held[rel] = ("file", f.read())
    return held


def cli(*args, stdin=None):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, env=env(),
                          input=stdin, stdin=subprocess.DEVNULL if stdin is None else None, timeout=60)


def typed(root, answer="move\n", before=None):
    """Run the script with a terminal as its input; `before` runs between the list and the answer."""
    master, slave = pty.openpty()
    process = subprocess.Popen([sys.executable, str(SCRIPT), str(root)], stdin=slave, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, env=env())
    os.close(slave)
    out, deadline = b"", time.time() + 60
    try:
        while b"Any other answer moves nothing." not in out and time.time() < deadline:
            if select.select([process.stdout], [], [], 1)[0]:
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    break
                out += chunk
        asked = b"Any other answer moves nothing." in out
        if asked:
            if before:
                before()
            os.write(master, answer.encode())
        rest, err = process.communicate(timeout=60)
    finally:
        if process.poll() is None:
            process.kill()
        os.close(master)
    return process.returncode, (out + rest).decode(), err.decode(), asked


def check(root):
    return subprocess.run([sys.executable, str(CHECK), "project", str(root)], capture_output=True, text=True,
                          env=env())


# --- nothing moves without the typed word ----------------------------------------------------------------------

def test_the_typed_word_moves_each_file_with_the_same_bytes(tmp_path):
    root = project(tmp_path)
    held = {n: (root / OLD / n).read_bytes() for n in FILES}
    code, out, err, asked = typed(root)
    assert (code, asked) == (0, True), (out, err)
    assert HEAD in out and ASK.format(n=3) in out and DONE.format(n=3) in out
    assert out.index(HEAD) < out.index(OLD + "a.svg -> " + NEW + "a.svg") < out.index(ASK.format(n=3))
    for name in FILES:
        assert (root / NEW / name).read_bytes() == held[name]
        assert not os.path.lexists(root / OLD / name)
    assert (root / OLD).is_dir() and "left empty: " + OLD in out
    after = check(root)
    assert after.returncode == 0, after.stdout + after.stderr


@pytest.mark.parametrize("answer", ["yes\n", "\n", "MOVE\n", "move it\n", " move\n", "\x04"])
def test_another_answer_moves_nothing(tmp_path, answer):
    root = project(tmp_path)
    before = snapshot(root)
    code, out, err, asked = typed(root, answer)
    assert (code, asked) == (1, True), (out, err)
    assert out.rstrip().endswith(NOTHING)
    assert snapshot(root) == before


@pytest.mark.parametrize("stdin", [None, "move\n"])
def test_an_input_that_is_not_a_terminal_moves_nothing(tmp_path, stdin):
    root = project(tmp_path)
    before = snapshot(root)
    r = cli(root, stdin=stdin)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "a.svg -> " in r.stdout and r.stdout.rstrip().endswith(NOTHING)
    assert "press Enter" not in r.stdout
    assert snapshot(root) == before


def test_list_shows_and_never_asks(tmp_path):
    root = project(tmp_path)
    before = snapshot(root)
    master, slave = pty.openpty()
    try:
        r = subprocess.run([sys.executable, str(SCRIPT), str(root), "--list"], stdin=slave, capture_output=True,
                           text=True, env=env(), timeout=60)
    finally:
        os.close(slave)
        os.close(master)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "a.svg -> " in r.stdout and "press Enter" not in r.stdout
    assert snapshot(root) == before


def test_no_flag_answers_for_the_person(tmp_path):
    root = project(tmp_path)
    before = snapshot(root)
    for flag in ("--yes", "-y", "--force"):
        r = cli(root, flag)
        assert r.returncode == 2 and "usage:" in r.stderr
    assert snapshot(root) == before


def test_nothing_to_move_and_usage(tmp_path):
    root = project(tmp_path, names=())
    r = cli(root)
    assert r.returncode == 0 and r.stdout.strip() == NOTHING, r.stdout + r.stderr
    assert cli(tmp_path / "missing").returncode == 2
    assert cli().returncode == 2


# --- nothing is overwritten and nothing is written outside -----------------------------------------------------

def test_a_file_that_appears_at_the_place_is_not_overwritten(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    code, out, err, _ = typed(root, before=lambda: put(root, NEW + "a.svg", "theirs\n"))
    assert code == 1, (out, err)
    assert (root / NEW / "a.svg").read_text() == "theirs\n"
    assert (root / OLD / "a.svg").read_text() == "<svg>a.svg</svg>\n"
    assert STOPPED.format(file=OLD + "a.svg", reason="the place is taken", n=0) in out


@pytest.mark.parametrize("change", ["text", "other-file", "link", "gone"])
def test_a_file_that_changes_after_the_list_stays(tmp_path, change):
    root = project(tmp_path, names=("a.svg",))
    path = root / OLD / "a.svg"
    outside = put(tmp_path, "secret.txt", "secret\n")

    def alter():
        if change == "text":
            path.write_text("other\n", encoding="utf-8")
        elif change == "other-file":  # the same bytes in another file
            put(root, "copy.svg", path.read_text(encoding="utf-8")).replace(path)
        else:
            path.unlink()
            if change == "link":
                path.symlink_to(outside)

    code, out, err, _ = typed(root, before=alter)
    assert code == 1, (out, err)
    assert not os.path.lexists(root / NEW / "a.svg")
    assert "Stopped at " + OLD + "a.svg: " in out
    assert outside.read_text() == "secret\n"


@pytest.mark.parametrize("swapped", ["docs/brand", "docs/brand/pieces", "docs", "docs/marketing"])
def test_a_folder_that_becomes_a_link_leads_nothing_outside(tmp_path, swapped):
    root = project(tmp_path)
    (root / NEW).mkdir(parents=True)
    outside = tmp_path / "outside"

    def swap():
        (root / swapped).rename(outside)
        (root / swapped).symlink_to(outside, target_is_directory=True)

    before = []
    code, out, err, _ = typed(root, before=lambda: (swap(), before.append(snapshot(outside))))
    assert code == 1, (out, err)
    assert snapshot(outside) == before[0]
    assert "a folder on the way is a link" in out


def test_a_problem_at_the_second_file_stops_there(tmp_path):
    root = project(tmp_path)
    code, out, err, _ = typed(root, before=lambda: (root / OLD / "b.svg").write_text("other\n", encoding="utf-8"))
    assert code == 1, (out, err)
    assert (root / NEW / "a.svg").exists() and not (root / OLD / "a.svg").exists()
    assert (root / OLD / "b.svg").exists() and (root / OLD / "c.svg").exists()
    assert not (root / NEW / "b.svg").exists() and not (root / NEW / "c.svg").exists()
    assert STOPPED.format(file=OLD + "b.svg", reason="it changed since the list was shown", n=1) in out
    assert "moved: " + OLD + "a.svg -> " + NEW + "a.svg" in out
    assert "not moved: " + OLD + "b.svg" in out and "not moved: " + OLD + "c.svg" in out
    assert "a.svg" not in cli(root, "--list").stdout


def load_module():
    spec = importlib.util.spec_from_file_location("layout_move_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Terminal:
    def isatty(self):
        return True

    def readline(self):
        return "move\n"


def run_here(module, root, monkeypatch, capsys):
    monkeypatch.setattr(module.sys, "stdin", Terminal())
    code = module.main([str(root)])
    return code, capsys.readouterr().out


@pytest.mark.parametrize("number", [errno.EPERM, errno.EXDEV, errno.ENOTSUP])
def test_a_disk_that_cannot_link_moves_nothing(tmp_path, monkeypatch, capsys, number):
    module, root = load_module(), project(tmp_path)
    before = snapshot(root)

    def cannot(*args, **kwargs):
        raise OSError(number, os.strerror(number))

    monkeypatch.setattr(module.os, "link", cannot)
    code, out = run_here(module, root, monkeypatch, capsys)
    assert code == 1 and "Stopped at " + OLD + "a.svg: " in out and os.strerror(number) in out
    after = snapshot(root)
    assert {k: v for k, v in after.items() if v[0] == "file"} == {k: v for k, v in before.items() if v[0] == "file"}


def test_an_old_name_that_cannot_be_removed_leaves_one_name(tmp_path, monkeypatch, capsys):
    module, root = load_module(), project(tmp_path, names=("a.svg",))
    real = os.unlink

    def refuse_the_old(name, *args, dir_fd=None, **kwargs):
        if dir_fd is not None and os.path.samestat(os.fstat(dir_fd), os.stat(root / OLD)):
            raise OSError(errno.EACCES, os.strerror(errno.EACCES))
        real(name, *args, dir_fd=dir_fd, **kwargs)

    monkeypatch.setattr(module.os, "unlink", refuse_the_old)
    code, out = run_here(module, root, monkeypatch, capsys)
    assert code == 1 and "Stopped at " + OLD + "a.svg: " in out
    assert (root / OLD / "a.svg").read_text() == "<svg>a.svg</svg>\n"
    assert not os.path.lexists(root / NEW / "a.svg")


def test_a_file_replaced_while_it_is_linked_is_not_removed(tmp_path, monkeypatch, capsys):
    module, root = load_module(), project(tmp_path, names=("a.svg",))
    real = os.link

    def then_replace(*args, **kwargs):
        real(*args, **kwargs)
        put(root, "saved.svg", "newer\n").replace(root / OLD / "a.svg")

    monkeypatch.setattr(module.os, "link", then_replace)
    code, out = run_here(module, root, monkeypatch, capsys)
    assert code == 1 and "Stopped at " in out
    assert (root / OLD / "a.svg").read_text() == "newer\n"  # never removed: it is not the file that was shown
    assert (root / NEW / "a.svg").read_text() == "<svg>a.svg</svg>\n"  # the only name left of what was shown


# --- what stays, with its reason --------------------------------------------------------------------------------

def stays(root, path, reason):
    r = cli(root, "--list")
    assert f"{path}: {reason}" in r.stdout, r.stdout + r.stderr
    assert f"{path} -> " not in r.stdout
    return r


def test_two_files_for_one_place_stay(tmp_path):
    root = project(tmp_path, names=())
    for folder in ("product", "design"):
        put(root, f"docs/{folder}/business-model.md", owned_by("biz-business-model"))
    before = snapshot(root)
    for folder in ("product", "design"):
        stays(root, f"docs/{folder}/business-model.md", "the place is taken: docs/business/business-model.md")
    code, out, err, asked = typed(root)
    assert (code, asked) == (0, False), (out, err)
    assert snapshot(root) == before


def test_a_place_that_is_taken_stays(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    put(root, NEW + "a.svg", "theirs\n")
    stays(root, OLD + "a.svg", "the place is taken: " + NEW + "a.svg")
    os.unlink(root / NEW / "a.svg")
    os.link(root / OLD / "a.svg", root / NEW / "a.svg")  # a move that stopped between its two steps
    stays(root, OLD + "a.svg", "the place is taken: " + NEW + "a.svg")


def test_a_place_with_a_part_to_be_chosen_stays(tmp_path):
    root = project(tmp_path, names=())
    put(root, "docs/design/note.md", owned_by("mkt-social-copy"))
    stays(root, "docs/design/note.md", "its place has a part to be chosen: docs/marketing/content/<post>.md")


def test_a_difference_in_letter_case_stays(tmp_path):
    root = project(tmp_path, names=())
    put(root, "docs/Brand/pieces/a.svg")
    stays(root, "docs/Brand/pieces/a.svg", "differs from its place in letter case only: docs/brand/pieces/a.svg")


def test_a_registered_document_keeps_its_slot(tmp_path):
    rows = "| docs/business/business-model.md (at PLAN.md) | existing | approved | 2026-01-01 |\n"
    root = project(tmp_path, rows=rows, names=())
    put(root, "PLAN.md", owned_by("biz-business-model"))
    put(root, "docs/product/business-model.md", owned_by("biz-business-model"))
    r = stays(root, "docs/product/business-model.md", "the place is taken: docs/business/business-model.md")
    assert "PLAN.md ->" not in r.stdout


def test_a_place_inside_another_project_stays(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    (root / "docs/brand").mkdir(parents=True)
    git(root / "docs/brand", "init", "-q")
    stays(root, OLD + "a.svg", "its place is in a project inside this one: " + NEW + "a.svg")


# --- the notes under a file -------------------------------------------------------------------------------------

def under(out, path):
    """The note lines of one file of the list."""
    lines = out.splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith(path + " -> "))
    notes = []
    for line in lines[at + 1:]:
        if not line.startswith("    "):
            break
        notes.append(line.strip())
    return notes


def test_what_git_would_do_with_the_new_place(tmp_path):
    root = project(tmp_path, docs="code", names=())
    put(root, "docs/product/business-model.md", owned_by("biz-business-model"))  # kept today, ignored there
    put(root, "docs/business/prd.md", owned_by("product-prd"))  # ignored today, kept there
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")
    out = cli(root, "--list").stdout
    assert under(out, "docs/product/business-model.md") == [NOW_IGNORED]
    assert under(out, "docs/business/prd.md") == [NOW_KEPT]


def test_changes_that_are_not_committed(tmp_path):
    root = project(tmp_path)
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")
    (root / OLD / "a.svg").write_text("changed\n", encoding="utf-8")
    (root / OLD / "b.svg").write_text("staged\n", encoding="utf-8")
    git(root, "add", OLD + "b.svg")
    put(root, OLD + "d.svg", "new\n")
    out = cli(root, "--list").stdout
    for name in ("a.svg", "b.svg", "d.svg"):
        assert under(out, OLD + name) == [UNCOMMITTED], name
    assert under(out, OLD + "c.svg") == []


def test_the_project_git_configuration_starts_no_program(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")
    mark = tmp_path / "ran"
    git(root, "config", "filter.x.clean", f"touch '{mark}'; cat")
    git(root, "config", "core.fsmonitor", f"touch '{mark}'")
    put(root, ".gitattributes", "*.svg filter=x\n")
    (root / OLD / "a.svg").write_text("<svg>a.svg</svg>\n", encoding="utf-8")
    assert cli(root, "--list").returncode == 1
    assert not mark.exists()


def test_the_files_that_mention_the_old_place(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    put(root, "docs/marketing/plan.md", f"See {OLD}a.svg.\n")
    put(root, "README.md", f"![x](./{OLD}a.svg)\n")
    put(root, "other.md", f"See {OLD}a.svg.bak and x{OLD}a.svg\n")
    out = cli(root, "--list").stdout
    assert under(out, OLD + "a.svg") == [MENTIONS + "README.md, docs/marketing/plan.md"]
    for n in range(25):
        put(root, f"notes/{n:02d}.txt", f"{OLD}a.svg\n")
    line, = under(cli(root, "--list").stdout, OLD + "a.svg")
    assert line.count(".txt") + line.count(".md") == 20 and line.endswith(" and 7 more")


def test_a_name_with_a_line_break_cannot_write_a_line_of_the_list(tmp_path):
    root = project(tmp_path, names=())
    put(root, "docs/product/a\nmoved: x/business-model.md", owned_by("biz-business-model"))
    out = cli(root, "--list").stdout
    assert '"docs/product/a\\nmoved: x/business-model.md" -> docs/business/business-model.md' in out
    assert not [line for line in out.splitlines() if line.startswith("moved: ")]


# --- what the folder and its state file must be ----------------------------------------------------------------

RELATIVE = "this file has links that will not work from there"


def test_a_folder_with_no_state_file_moves_nothing(tmp_path):
    root = project(tmp_path, names=())
    put(root, "docs/product/prd.md", owned_by("product-prd"))
    before = snapshot(root)
    for folder in (root / "docs", root / "docs/product"):
        r = cli(folder)
        assert r.returncode == 2 and "docs/workbench/state.md" in r.stderr and r.stdout == "", r.stdout + r.stderr
    assert snapshot(root) == before


def test_a_state_file_that_cannot_be_read_moves_nothing(tmp_path):
    rows = "| docs/design/design-system.md (at docs/marketing/pieces/a.svg) | existing | approved | 2026-01-01 |\n"
    root = project(tmp_path, rows=rows)
    state = root / "docs/workbench/state.md"
    state.replace(tmp_path / "state.md")
    state.symlink_to(tmp_path / "state.md")
    before = snapshot(root)
    r = cli(root)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "docs/workbench/state.md could not be read" in r.stderr and r.stdout.strip() == NOTHING
    assert " -> " not in r.stdout and snapshot(root) == before


# --- the notes ---------------------------------------------------------------------------------------------------

def test_relative_links_to_the_old_place_are_found(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    put(root, "docs/marketing/plan.md", "![x](pieces/a.svg)\n")
    put(root, "docs/marketing/pieces/page.html", "<img src='./a.svg?v=2#x'>\n")
    put(root, "docs/marketing/content/ref.md", "[x][r]\n\n[r]: <../pieces/a.svg> \"T\"\n")
    put(root, ".github/note.md", "[a](../docs/marketing/pieces/a.svg)\n")
    put(root, "docs/marketing/other.md", "[no](a.svg) [web](https://x.example/pieces/a.svg) [up](../../../a.svg)\n")
    git(root, "init", "-q")
    named = [n for n in under(cli(root, "--list").stdout, OLD + "a.svg") if n != UNCOMMITTED]
    assert named == [MENTIONS + ".github/note.md, docs/marketing/content/ref.md, docs/marketing/pieces/page.html, "
                     "docs/marketing/plan.md"]


def test_an_encoded_space_in_a_link_is_read_as_a_space(tmp_path):
    root = project(tmp_path, names=("a b.svg",))
    put(root, "docs/marketing/plan.md", "![x](pieces/a%20b.svg)\n")
    assert under(cli(root, "--list").stdout, OLD + "a b.svg") == [MENTIONS + "docs/marketing/plan.md"]


def test_a_hidden_folder_that_git_ignores_is_not_searched(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    git(root, "init", "-q")
    (root / ".git/info/exclude").write_text(".cache/\n", encoding="utf-8")
    put(root, ".cache/x.md", f"{OLD}a.svg\n")
    assert not [n for n in under(cli(root, "--list").stdout, OLD + "a.svg") if n.startswith(MENTIONS)]


def test_a_moved_file_with_links_that_break_says_so(tmp_path):
    root = project(tmp_path, names=())
    put(root, "docs/design/note.md", owned_by("product-prd"))
    put(root, "docs/product/business-model.md", owned_by("biz-business-model", "[t](../engineering/a.md)\n"))
    put(root, "docs/marketing/pieces/page.html", '<a href="https://x.example/">w</a> <a href="#top">t</a>\n')
    put(root, "docs/marketing/pieces/rel.html", '<link href="../style.css">\n<img src="b.svg">\n')
    put(root, "docs/marketing/pieces/b.svg", "<svg/>\n")  # moves with rel.html, so that link still works
    put(root, "docs/marketing/pieces/pair.html", '<img src="b.svg">\n')
    out = cli(root, "--list").stdout
    assert RELATIVE not in under(out, "docs/product/business-model.md")  # it resolves to the same file from there
    assert RELATIVE not in under(out, OLD + "page.html") + under(out, OLD + "pair.html")
    assert RELATIVE in under(out, OLD + "rel.html")


def test_how_to_register_is_said_when_something_would_move(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    hint = "A document kept where it is on purpose is registered in docs/workbench/state.md with core-project-init."
    assert hint in cli(root, "--list").stdout
    (root / OLD / "a.svg").unlink()
    assert hint not in cli(root, "--list").stdout


def committed(root):
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")


def test_line_ends_of_a_checkout_are_not_a_change(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    committed(root)
    (root / OLD / "a.svg").write_bytes(b"<svg>a.svg</svg>\r\n")
    assert under(cli(root, "--list").stdout, OLD + "a.svg") == []


def test_a_name_with_pattern_characters_is_read_as_a_name(tmp_path):
    root = project(tmp_path, names=("a.svg", "[a].svg"))
    committed(root)
    (root / OLD / "a.svg").write_text("changed\n", encoding="utf-8")
    out = cli(root, "--list").stdout
    assert under(out, OLD + "[a].svg") == [] and under(out, OLD + "a.svg") == [UNCOMMITTED]


def test_a_file_with_a_filter_gets_no_note_of_changes(tmp_path):
    root = project(tmp_path, names=("a.svg",))
    put(root, ".gitattributes", "*.svg filter=x\n")
    assert under(cli(root, "--list").stdout, OLD + "a.svg") == []
    committed(root)
    (root / OLD / "a.svg").write_text("changed\n", encoding="utf-8")
    assert under(cli(root, "--list").stdout, OLD + "a.svg") == []


def test_what_could_not_be_read_is_under_stays(tmp_path, monkeypatch, capsys):
    module, root = load_module(), project(tmp_path, names=())
    put(root, "docs/design/locked.md", "x\n")
    real = module.lc.owner_of

    def refuse(base, rel, known):
        if rel == "docs/design/locked.md":
            raise OSError(errno.EACCES, "denied")
        return real(base, rel, known)

    monkeypatch.setattr(module.lc, "owner_of", refuse)
    assert module.main([str(root), "--list"]) == 0
    assert "stays:\n  docs/design/locked.md: it could not be read" in capsys.readouterr().out


# --- an ending that is said as it is -----------------------------------------------------------------------------

@pytest.mark.parametrize("after,line,count", [(False, "both names", 0), (True, "moved", 1)])
def test_an_interrupt_says_what_is_true(tmp_path, monkeypatch, capsys, after, line, count):
    module, root = load_module(), project(tmp_path, names=("a.svg", "b.svg"))
    real = os.unlink

    def stopped(*args, **kwargs):
        if after:
            real(*args, **kwargs)
        raise KeyboardInterrupt

    monkeypatch.setattr(module.os, "unlink", stopped)
    code, out = run_here(module, root, monkeypatch, capsys)
    assert code == 1
    assert f"{line}: {OLD}a.svg -> {NEW}a.svg" in out and f"not moved: {OLD}b.svg" in out
    reason = "you stopped it" if after else "you stopped it; the file now has both names"
    assert STOPPED.format(file=OLD + "a.svg", reason=reason, n=count) in out
    assert os.path.lexists(root / NEW / "a.svg") and os.path.lexists(root / OLD / "a.svg") is not after


def test_both_names_is_said_when_neither_can_be_removed(tmp_path, monkeypatch, capsys):
    module, root = load_module(), project(tmp_path, names=("a.svg",))

    def refuse(*args, **kwargs):
        raise OSError(errno.EACCES, os.strerror(errno.EACCES))

    monkeypatch.setattr(module.os, "unlink", refuse)
    code, out = run_here(module, root, monkeypatch, capsys)
    assert code == 1 and out.count("; the file now has both names") == 1
    assert f"both names: {OLD}a.svg -> {NEW}a.svg" in out
