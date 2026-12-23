"""scripts/layout_check.py: where a project's files are against contracts/project-layout.md, and whether a lab run
wrote only what its skill declares."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "layout_check.py"
INIT = ROOT / "skills" / "core-project-init" / "scripts" / "init_project.py"
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lc = load("layout_check_under_test", SCRIPT)


def env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "PYTHONDONTWRITEBYTECODE"}


def cli(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, env=env())


def git(root, *args):
    subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@t.example", *args],
                   cwd=root, check=True, capture_output=True, env=env())


def init(root, docs):
    subprocess.run([sys.executable, str(INIT), "--root", str(root), "--apply", "--autonomy", "end",
                    "--name", "Lumen Ledger", "--docs", docs], check=True, capture_output=True, env=env())


def put(root, rel, text="x\n"):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def owned_by(skill):
    return f"# Note\n\n- Owner: {skill}\n- Status: draft\n"


def project(root, rows=""):
    put(root, "docs/workbench/state.md", "# Workbench state\n\n## Artifacts\n\n" + rows)
    return root


def report(root, code):
    r = cli("project", root, "--json")
    assert r.returncode == code, (r.returncode, r.stdout, r.stderr)
    return json.loads(r.stdout)


def places(data):
    return {f["path"]: f["place"] for f in data["out_of_place"]}


def notes(data):
    return {n["path"]: n["files"] for n in data["no_slot"]}


# --- 1: the tree of the contract -------------------------------------------------------------------------------

def test_tree_slots_of_the_real_contract():
    areas, slots = lc.tree_slots((ROOT / "contracts" / "project-layout.md").read_text(encoding="utf-8"))
    assert areas == {"workbench", "business", "product", "brand", "design", "engineering", "ai", "delivery",
                     "marketing", "security", "outputs"}
    for rel in ("docs/business/business-plan.md", "docs/delivery/runbooks/", "docs/design/briefs/<artifact>.lint.json",
                "docs/engineering/plans/handoff.md", "docs/outputs/<name>.xlsx", "docs/outputs/<name>.pdf",
                "docs/workbench/state.md", "docs/security/vetting-<skill>-<date>.md"):
        assert rel in slots, rel
    assert "docs/engineering/handoff.md" not in slots
    assert not [s for s in slots if s.endswith(".py")]
    every, owned = lc.contract()["slots"], lc.contract()["owned"]
    assert owned and all(p.startswith("docs/") and p in every for p in owned)


# --- 2: a project that keeps the contract ----------------------------------------------------------------------

def filled(slot):
    for name, value in (("<date>", "2026-10-12"), ("<post>", "2026-10-12-launch"), ("<NNNN>", "0003")):
        slot = slot.replace(name, value)
    slot = re.sub(r"<[^<>/]*>", "sample", slot)
    return slot + "file.md" if slot.endswith("/") else slot


@pytest.mark.parametrize("docs", ["all", "code", "none"])
def test_a_file_in_every_slot_of_an_initialised_project(tmp_path, docs):
    git(tmp_path, "init", "-q")
    init(tmp_path, docs)
    for slot in lc.contract()["slots"]:
        if not (tmp_path / filled(slot)).exists():
            put(tmp_path, filled(slot))
    data = report(tmp_path, 0)
    assert data["out_of_place"] == [] and data["no_slot"] == [] and data["not_read"] == []
    assert data["state"] is True and data["files"] >= len(lc.contract()["slots"])


# --- 3: every rule with its place ------------------------------------------------------------------------------

@pytest.mark.parametrize("rel, skill, place", [
    ("notes/calendar.md", "mkt-content-plan", "docs/marketing/calendar.md"),                  # a: the name
    ("terms/glossary.md", "core-clarify", "docs/product/glossary.md"),                        # a: one of two
    ("reports/audit-2026-10-04.md", "core-security-audit", "docs/security/audit-2026-10-04.md"),  # b
    ("cache-review.md", "core-critique", "docs/workbench/critiques/cache-review.md"),         # c: stem
    ("draft.md", "mkt-social-copy", "docs/marketing/content/<post>.md"),                      # c: no form
    ("thoughts.md", "biz-business-model", None),                                              # d
])
def test_owner_line(tmp_path, rel, skill, place):
    put(project(tmp_path), rel, owned_by(skill))
    found = report(tmp_path, 1)["out_of_place"]
    assert [(f["path"], f["place"], f["files"], f["taken"]) for f in found] == [(rel, place, 1, False)]
    assert skill in found[0]["reason"]
    if place is None:
        assert found[0]["candidates"] == ["docs/business/business-model.md", "docs/business/pricing.md"]


def test_owner_line_alone_makes_a_workbench_project(tmp_path):
    put(tmp_path, "notes/calendar.md", "- Owner: `mkt-content-plan`\n")
    data = report(tmp_path, 1)
    assert data["state"] is False and places(data) == {"notes/calendar.md": "docs/marketing/calendar.md"}
    other = tmp_path / "in-place"
    put(other, "docs/marketing/calendar.md", owned_by("mkt-content-plan"))
    assert report(other, 0)["out_of_place"] == []


@pytest.mark.parametrize("rel, place", [
    ("docs/Marketing/Calendar.md", "docs/marketing/calendar.md"),                              # E2
    ("docs/marketing/Content/2026-10-12-Launch.md", "docs/marketing/content/2026-10-12-Launch.md"),
    ("marketing/calendar.md", "docs/marketing/calendar.md"),                                   # E3 file
    ("brand/pieces/logo.png", "docs/brand/pieces/logo.png"),                                   # E3 folder
    ("docs/marketing/pieces/cover.png", "docs/brand/pieces/cover.png"),                        # E4 folder
    ("docs/product/adr/0003-cache.md", "docs/engineering/adr/0003-cache.md"),                  # E4 dated
    ("docs/brand/content/2026-10-12-launch.md", "docs/marketing/content/2026-10-12-launch.md"),
    ("docs/marketing/posts/2026-10-12-launch.md", "docs/marketing/content/2026-10-12-launch.md"),  # E5
])
def test_path_rules(tmp_path, rel, place):
    put(project(tmp_path), rel)
    if not rel.startswith("docs/"):  # a root folder is a second one only beside the contract's own
        put(tmp_path, "docs/" + rel.split("/")[0] + "/README.md")
    assert places(report(tmp_path, 1)) == {rel: place}


def test_taken_places_and_the_text_report(tmp_path):
    put(project(tmp_path, "| docs/design/design-system.md (at TOKENS.md) | existing | approved | 2026-01-01 |\n"),
        "TOKENS.md")
    put(tmp_path, "docs/marketing/content/2026-10-12-launch.md")
    put(tmp_path, "docs/marketing/posts/2026-10-12-launch.md")
    put(tmp_path, "design/design-system.md")
    put(tmp_path, "docs/design/flows.md")
    put(tmp_path, "marketing/calendar.md")
    found = report(tmp_path, 1)["out_of_place"]
    assert {f["path"]: f["taken"] for f in found} == {"docs/marketing/posts/2026-10-12-launch.md": True,
                                                      "design/design-system.md": True, "marketing/calendar.md": False}
    r = cli("project", tmp_path)
    assert r.returncode == 1
    assert ("OUT OF PLACE  design/design-system.md -> docs/design/design-system.md  "
            "(docs/ is missing; the place is taken)") in r.stdout
    assert "move" not in r.stdout.lower()
    assert r.stdout.rstrip().endswith("registered in docs/workbench/state.md with core-project-init.")


def test_files_of_one_folder_are_one_line(tmp_path):
    project(tmp_path)
    for day in (12, 13, 14):
        put(tmp_path, f"docs/marketing/posts/2026-10-{day}-launch.md")
    data = report(tmp_path, 1)
    assert [(f["path"], f["place"], f["files"]) for f in data["out_of_place"]] == [
        ("docs/marketing/posts/", "docs/marketing/content/", 3)]
    assert "docs/marketing/posts/ -> docs/marketing/content/ (3 files)" in cli("project", tmp_path).stdout


def test_owner_line_files_of_one_folder_are_one_line(tmp_path):
    project(tmp_path)
    for day in (12, 13):
        put(tmp_path, f"drafts/2026-10-{day}-launch.md", owned_by("mkt-social-copy"))
    assert [(f["path"], f["place"], f["files"]) for f in report(tmp_path, 1)["out_of_place"]] == [
        ("drafts/", "docs/marketing/content/", 2)]


# --- the drifts of issue #981, each with and without an Owner line ----------------------------------------------

POST = "2026-10-12-launch.md"
CONTENT = "docs/marketing/content/"
QUIET, NOTE = "quiet", "note"
# (the file, its Owner line or None, what it gives): a place is a finding. Only a .md file's Owner line is read.
DRIFTS = [
    # brand pieces under marketing
    ("docs/marketing/pieces/cover.png", None, "docs/brand/pieces/cover.png"),
    ("docs/marketing/pieces/cover.md", None, "docs/brand/pieces/cover.md"),
    ("docs/marketing/pieces/cover.md", "brand-identity", "docs/brand/pieces/cover.md"),
    ("docs/marketing/cover.png", None, NOTE),
    ("docs/marketing/cover.md", None, NOTE),
    ("docs/marketing/cover.md", "brand-identity", None),
    # a root marketing/ beside docs/marketing/
    ("marketing/calendar.md", None, "docs/marketing/calendar.md"),
    ("marketing/calendar.md", "mkt-content-plan", "docs/marketing/calendar.md"),
    ("marketing/ideas.md", None, NOTE),
    ("marketing/ideas.md", "mkt-content-plan", "docs/marketing/calendar.md"),
    ("marketing/banner.png", None, QUIET),
    # posts
    ("docs/marketing/posts/" + POST, None, CONTENT + POST),
    ("docs/marketing/posts/" + POST, "mkt-social-copy", CONTENT + POST),
    (CONTENT + POST, None, QUIET),
    (CONTENT + POST, "mkt-social-copy", QUIET),
    ("posts/" + POST, None, QUIET),
    ("posts/" + POST, "mkt-social-copy", CONTENT + POST),
    ("content/" + POST, None, QUIET),
    ("content/" + POST, "mkt-social-copy", CONTENT + POST),
    # folder names in another language
    ("docs/marketing/conteudo/" + POST, None, NOTE),
    ("docs/marketing/conteudo/" + POST, "mkt-social-copy", CONTENT + POST),
    ("docs/marca/voz.md", None, QUIET),
    ("docs/marca/voz.md", "brand-voice", "docs/brand/voice.md"),
    ("docs/negocio/mercado.md", None, QUIET),
    ("docs/negocio/mercado.md", "biz-market-analysis", "docs/business/market.md"),
    ("conteudo/" + POST, None, QUIET),
    ("conteudo/" + POST, "mkt-social-copy", CONTENT + POST),
]


@pytest.mark.parametrize("rel, skill, gives", DRIFTS)
def test_drifts_of_the_issue(tmp_path, rel, skill, gives):
    put(project(tmp_path), "docs/marketing/messaging.md")
    put(tmp_path, rel, owned_by(skill) if skill else "x\n")
    data = report(tmp_path, 0 if gives in (QUIET, NOTE) else 1)
    assert places(data) == ({} if gives in (QUIET, NOTE) else {rel: gives})
    assert notes(data) == ({rel: 1} if gives == NOTE else {})


# --- 4: what is quiet ------------------------------------------------------------------------------------------

def test_quiet(tmp_path):
    git(tmp_path, "init", "-q")
    project(tmp_path, "| docs/product/prd.md (at SPEC.md) | existing | approved | 2026-01-01 |\n"
                      "| docs/engineering/adr/ (at choices/) | existing | approved | 2026-01-01 |\n")
    put(tmp_path, ".gitignore", "build/\n")
    owned = owned_by("mkt-content-plan")
    for rel in ("src/app.py", "docs/guide.md", "docs/site/index.md", "posts/" + POST, "content/x.md",
                "docs/business/icp.md", "docs/business/icp-data.json", "ai/evals/run.py", "design/button.tsx",
                "outputs/report.pdf", "outputs/export.csv",
                "vendor/kit/docs/workbench/state.md", "vendor/kit/marketing/calendar.md", ".drafts/calendar.md",
                "node_modules/a/marketing/calendar.md", "docs/marketing/README.md", "CHANGELOG.md"):
        put(tmp_path, rel)
    for rel in ("SPEC.md", "choices/one.md", "build/calendar.md", "vendor/kit/calendar.md",
                "packages/shop/docs/marketing/calendar.md"):
        put(tmp_path, rel, owned)
    put(tmp_path, "plan.md", "# Plan\n\n- Owner: Rosa Quill\n")
    put(tmp_path, "role.md", "- Owner: rosa\n")
    put(tmp_path, "late.md", "\n" * 25 + owned)
    data = report(tmp_path, 0)
    assert data["out_of_place"] == [] and data["no_slot"] == [] and data["not_read"] == []


# --- 5: notes --------------------------------------------------------------------------------------------------

def test_notes_and_a_collapsed_folder(tmp_path):
    project(tmp_path)
    put(tmp_path, "docs/marketing/strategy.md")
    for n in range(12):
        put(tmp_path, f"docs/marketing/campaign-notes/n{n}.md")
    put(tmp_path, "marketing/ideas.md")
    put(tmp_path, "docs/brand/strategy.md")
    put(tmp_path, "docs/business/data.json")
    data = report(tmp_path, 0)
    assert data["out_of_place"] == []
    assert notes(data) == {"docs/marketing/strategy.md": 1, "docs/marketing/campaign-notes/": 12,
                           "marketing/ideas.md": 1, "docs/business/data.json": 1}
    out = cli("project", tmp_path).stdout
    assert "NO SLOT  docs/marketing/strategy.md  (no slot in the contract)" in out
    assert "docs/marketing/campaign-notes/ (12 files)" in out


# --- 6: the workbench's own ignore block -----------------------------------------------------------------------

def test_an_area_the_workbench_ignores_is_still_checked(tmp_path):
    git(tmp_path, "init", "-q")
    init(tmp_path, "code")
    with open(tmp_path / ".gitignore", "a", encoding="utf-8") as f:
        f.write("*.bak.md\ndocs/marketing/private/\ndocs/product/private/\n")
    drift = "docs/marketing/posts/" + POST
    put(tmp_path, drift)
    put(tmp_path, "docs/product/old.bak.md")                       # ignored by the project's own pattern: quiet
    put(tmp_path, "docs/product/private/content/" + POST)          # the same
    data = report(tmp_path, 1)
    assert places(data) == {drift: CONTENT + POST} and data["no_slot"] == []
    # Under a folder the block ignores, git names the folder's pattern, so a narrower pattern there has no effect.
    put(tmp_path, "docs/marketing/private/plan.md")
    assert notes(report(tmp_path, 1)) == {"docs/marketing/private/plan.md": 1}


def test_a_project_its_parent_repository_ignores_is_walked(tmp_path):
    git(tmp_path, "init", "-q")
    put(tmp_path, ".gitignore", "inner/\n")
    put(project(tmp_path / "inner"), "marketing/calendar.md")
    put(tmp_path / "inner", "docs/marketing/messaging.md")
    assert places(report(tmp_path / "inner", 1)) == {"marketing/calendar.md": "docs/marketing/calendar.md"}


def test_the_workbench_itself_is_not_a_project():
    r = cli("project", ROOT)
    assert r.returncode == 2 and r.stdout == "" and "checkout of the workbench" in r.stderr


def test_without_git_the_folder_is_walked(tmp_path):
    put(project(tmp_path), "marketing/calendar.md")
    put(tmp_path, "docs/marketing/messaging.md")
    r = cli("project", tmp_path)
    assert r.returncode == 1 and "ignored files" in r.stderr


def test_a_copy_beside_the_live_document_is_a_note(tmp_path):
    put(project(tmp_path), "docs/business/market.md", owned_by("biz-market-analysis"))
    put(tmp_path, "docs/archive/market-2025.md", owned_by("biz-market-analysis"))
    data = report(tmp_path, 0)
    assert notes(data) == {"docs/archive/market-2025.md": 1}
    put(tmp_path, "old/market.md", owned_by("biz-market-analysis"))  # the same name: a finding, and no hint to register it
    assert places(report(tmp_path, 1)) == {"old/market.md": "docs/business/market.md"}
    assert lc.HINT not in cli("project", tmp_path).stdout


def test_two_files_for_one_place(tmp_path):
    project(tmp_path)
    for rel in ("x/market-a.md", "y/market-b.md"):
        put(tmp_path, rel, owned_by("biz-market-analysis"))
    assert [f["taken"] for f in report(tmp_path, 1)["out_of_place"]] == [True, True]


def test_ordinary_code_is_quiet(tmp_path):
    project(tmp_path)
    for area in ("product", "design", "brand", "ai", "engineering", "business"):
        put(tmp_path, f"docs/{area}/README.md")
    for rel in ("design/results/run1/model.py", "design/results/run1/out.csv", "design/handoff/home/export/x.css",
                "brand/pieces/models.py", "ai/evals/run.py", "product/models.py"):
        put(tmp_path, rel)
    data = report(tmp_path, 0)
    assert data["no_slot"] == []
    for rel in ("product/metrics.md", "docs/product/pieces/knight.png"):  # a planned slot; another area's own pieces
        put(tmp_path, rel)
    assert notes(report(tmp_path, 0)) == {"product/metrics.md": 1, "docs/product/pieces/knight.png": 1}


def test_a_root_folder_alone_is_the_projects_own(tmp_path):
    put(project(tmp_path), "marketing/calendar.md")
    data = report(tmp_path, 0)
    assert data["out_of_place"] == [] and data["no_slot"] == []
    assert data["not_judged"] == [{"path": "marketing/", "files": 1}]


def test_folders_of_docs_the_contract_does_not_name_are_listed(tmp_path):
    put(project(tmp_path), "docs/marca/voz.md")
    put(tmp_path, "docs/negocio/a.md")
    put(tmp_path, "docs/negocio/b.md")
    put(tmp_path, "docs/assets/logo.png")
    data = report(tmp_path, 0)
    assert data["not_judged"] == [{"path": "docs/marca/", "files": 1}, {"path": "docs/negocio/", "files": 2}]
    assert "NOT JUDGED  folders the contract does not settle" in cli("project", tmp_path).stdout


@pytest.mark.parametrize("line", ["- **Owner:** brand-voice", "- Owner: **brand-voice**", "\ufeff- Owner: brand-voice"])
def test_forms_of_the_owner_line(tmp_path, line):
    put(project(tmp_path), "docs/marca/voz.md", line + "\n")
    assert places(report(tmp_path, 1)) == {"docs/marca/voz.md": "docs/brand/voice.md"}


def test_docs_in_a_repository_of_its_own(tmp_path):
    put(project(tmp_path), "docs/marketing/posts/" + POST)
    git(tmp_path, "init", "-q")
    git(tmp_path / "docs", "init", "-q")
    assert places(report(tmp_path, 1)) == {"docs/marketing/posts/" + POST: CONTENT + POST}
    git(tmp_path / "docs" / "marketing", "init", "-q")
    assert report(tmp_path, 0)["projects_skipped"] == ["docs/marketing"]
    assert "1 project(s) inside it skipped" in cli("project", tmp_path).stdout


@pytest.mark.parametrize("rel, skill, place", [
    ("2026-10-01-x.md", "eng-implement", None),                                    # a date is not an ADR's number
    ("0004-x.md", "eng-implement", "docs/engineering/adr/0004-x.md"),              # it declares updates only
    ("docs/marketing/posts/" + POST, "core-orchestrator", CONTENT + POST),         # it declares no document
])
def test_owner_lines_that_do_not_settle_alone(tmp_path, rel, skill, place):
    put(project(tmp_path), rel, owned_by(skill))
    assert places(report(tmp_path, 1)) == {rel: place}


# --- 7: hostile and broken input -------------------------------------------------------------------------------

@pytest.mark.parametrize("repo", [True, False])
def test_links_and_special_files(tmp_path, repo):
    root, outside = tmp_path / "p", tmp_path / "outside"
    project(root)
    put(outside, POST, owned_by("mkt-content-plan"))
    if repo:
        git(root, "init", "-q")
    (root / "marketing").mkdir()
    (root / "marketing" / "calendar.md").symlink_to(outside / POST)
    (root / "docs" / "marketing").mkdir()
    (root / "docs" / "marketing" / "posts").symlink_to(outside, target_is_directory=True)
    os.mkfifo(root / "docs" / "marketing" / "pipe.md")
    data = report(root, 0)
    assert data["out_of_place"] == [] and data["no_slot"] == [] and data["links_skipped"] == 2


def test_docs_itself_a_link(tmp_path):
    root, outside = tmp_path / "p", tmp_path / "outside"
    project(outside)
    put(outside, "docs/marketing/posts/" + POST)
    put(root, "notes/calendar.md", owned_by("mkt-content-plan"))
    (root / "docs").symlink_to(outside / "docs", target_is_directory=True)
    data = report(root, 1)
    assert places(data) == {"notes/calendar.md": "docs/marketing/calendar.md"}
    assert data["state"] is False and data["links_skipped"] == 1


def test_unreadable_file_and_file_limit(tmp_path, monkeypatch, capsys):
    project(tmp_path)
    put(tmp_path, "locked.md")
    real = os.open

    def guarded(path, *args, **kwargs):
        if str(path).endswith("locked.md"):
            raise PermissionError(13, "denied")
        return real(path, *args, **kwargs)

    monkeypatch.setattr(lc.os, "open", guarded)
    assert lc.main(["project", str(tmp_path)]) == 3
    assert "NOT READ  locked.md" in capsys.readouterr().out
    put(tmp_path, "marketing/calendar.md")
    put(tmp_path, "docs/marketing/messaging.md")
    assert lc.main(["project", str(tmp_path)]) == 1
    monkeypatch.setattr(lc.os, "open", real)
    monkeypatch.setattr(lc, "MAX_FILES", 1)
    capsys.readouterr()
    assert lc.main(["project", str(tmp_path), "--json"]) in (1, 3)
    assert any("more than 1 files" in line for line in json.loads(capsys.readouterr().out)["not_read"])


def test_control_characters_and_no_content(tmp_path):
    project(tmp_path)
    marker = "PLANTED-CONTENT-7f3a"
    put(tmp_path, "docs/marketing/bad\x1b[31m\nname.md", marker)
    put(tmp_path, "notes/calendar.md", owned_by("mkt-content-plan") + marker)
    for extra in ([], ["--json"]):
        r = cli("project", tmp_path, *extra)
        assert r.returncode == 1 and marker not in r.stdout + r.stderr
        assert "\x1b" not in r.stdout and "\\u001b" in r.stdout


def test_the_projects_git_configuration_starts_nothing(tmp_path):
    root, ran = tmp_path / "p", tmp_path / "ran"
    evil = put(tmp_path, "evil.sh", f"#!/bin/sh\ntouch {ran}\n")
    evil.chmod(0o755)
    git(tmp_path, "init", "-q", "p")
    put(project(root), "keep/a.txt")
    put(root, "away/b.txt")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "one")
    git(root, "sparse-checkout", "set", "--cone", "--sparse-index", "keep", "docs")
    tree = subprocess.run(["git", "rev-parse", "HEAD:away"], cwd=root, check=True, capture_output=True, text=True,
                          env=env()).stdout.strip()
    (root / ".git" / "objects" / tree[:2] / tree[2:]).unlink()
    for key, value in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"),
                       ("remote.origin.promisor", "true"), ("remote.origin.url", f"ext::{evil} lazy"),
                       ("protocol.ext.allow", "always"), ("core.fsmonitor", str(evil))):
        git(root, "config", key, value)
    subprocess.run(["git", "-c", "core.fsmonitor=false", "ls-files", "-co"], cwd=root, capture_output=True, env=env())
    assert ran.exists(), "the fixture no longer makes git start the program"
    ran.unlink()
    cli("project", root)
    assert not ran.exists()


def test_a_file_of_spaces_is_read_at_once():
    began = time.monotonic()
    for _ in range(50):
        assert lc.OWNER_RE.match(" " * 4095) is None
    assert time.monotonic() - began < 1


def test_git_that_does_not_answer_is_asked_once(tmp_path, monkeypatch):
    asked = []

    def slow(command, **kwargs):
        asked.append(command)
        raise subprocess.TimeoutExpired(command, 1)

    put(project(tmp_path), "docs/marketing/posts/" + POST)
    monkeypatch.setattr(lc.subprocess, "run", slow)
    assert lc.main(["project", str(tmp_path)]) == 1 and len(asked) == 1


def test_output_that_is_not_utf8_and_a_folder_too_deep(tmp_path, monkeypatch):
    put(project(tmp_path), "docs/marketing/ol\u00e1.md")
    r = subprocess.run([sys.executable, str(SCRIPT), "project", str(tmp_path)], capture_output=True, text=True,
                       env={**env(), "PYTHONIOENCODING": "ascii"})
    assert r.returncode == 0 and "ol\\xe1.md" in r.stdout

    def deep(folder):
        raise RecursionError
    monkeypatch.setattr(lc, "check_project", deep)
    assert lc.main(["project", str(tmp_path)]) == 3


def test_a_work_tree_set_elsewhere_is_walked(tmp_path):
    root = tmp_path / "p"
    put(project(root), "marketing/calendar.md")
    put(root, "docs/marketing/messaging.md")
    git(root, "init", "-q")
    (tmp_path / "other").mkdir()
    git(root, "config", "core.worktree", str(tmp_path / "other"))
    assert places(report(root, 1)) == {"marketing/calendar.md": "docs/marketing/calendar.md"}


def test_a_state_file_that_cannot_be_read(tmp_path):
    (tmp_path / "docs" / "workbench").mkdir(parents=True)
    os.mkfifo(tmp_path / "docs" / "workbench" / "state.md")
    data = report(tmp_path, 3)
    assert data["state"] is True and data["not_read"] == ["docs/workbench/state.md"]


# --- 8: nothing is written -------------------------------------------------------------------------------------

def tree_hash(root):
    h = hashlib.sha256()
    for path in sorted(Path(root).rglob("*")):
        st = path.lstat()
        h.update(f"{path}\0{st.st_mode}\0{st.st_mtime_ns}\0".encode())
        if path.is_file() and not path.is_symlink():
            h.update(path.read_bytes())
    return h.hexdigest()


def test_writes_nothing(tmp_path):
    git(tmp_path, "init", "-q")
    project(tmp_path)
    put(tmp_path, ".gitignore", "/docs/marketing/\n")
    put(tmp_path, "docs/marketing/posts/" + POST)
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "one")
    scripts = tmp_path.parent / (tmp_path.name + "-bench")  # a copy with no __pycache__, whatever ran before
    for name in ("scripts", "runtime", "contracts", "skills"):
        shutil.copytree(ROOT / name, scripts / name, ignore=shutil.ignore_patterns(
            "__pycache__", "evals", "tests", "node_modules", ".pytest_cache"))
    before = tree_hash(tmp_path), sorted(scripts.rglob("*"))
    done = subprocess.run([sys.executable, str(scripts / "scripts" / "layout_check.py"), "project", str(tmp_path)],
                          capture_output=True, env=env())
    assert done.returncode == 1, done.stderr
    assert (tree_hash(tmp_path), sorted(scripts.rglob("*"))) == before


# --- 9: what a lab run left ------------------------------------------------------------------------------------

measure = load("measure_for_layout_test", ROOT / "evals" / "measure.py")


def facts(folder, created=(), modified=(), deleted=(), vcs="(not read)"):
    delta = {"created": list(created), "modified": list(modified), "deleted": list(deleted), "unchanged": []}
    put(folder, "facts.md", measure.facts_block(delta, vcs) + "\n")
    (folder / "cwd").mkdir(exist_ok=True)
    return folder


def run_report(code, *args):
    r = cli("run", *args, "--json")
    assert r.returncode == code, (r.returncode, r.stdout, r.stderr)
    return json.loads(r.stdout)


def found(data):
    return {(u["path"], u["change"], len(u["runs"])) for u in data["undeclared"]}


def test_a_clean_run(tmp_path):
    event = tmp_path / "mkt-content-plan" / "iteration-1"
    facts(event / "eval-1" / "with_skill",
          created=["docs/marketing/calendar.md", ".workbench-local/x.json", "src/app.py", "docs/guide.md"],
          modified=["docs/workbench/state.md"], vcs="created:\n- docs/brand/voice.md")
    facts(event / "eval-1" / "without_skill", created=["docs/brand/voice.md"])
    for kept in ("failed-1", "early-end-1", "paused-1", "before-resume-1", "scratch", "grading", "cwd", "outputs"):
        facts(event / "eval-1" / "with_skill" / kept, created=["docs/brand/voice.md"])
        facts(event / "eval-1" / "with_skill" / kept / "with_skill", created=["docs/brand/voice.md"])
    data = run_report(0, tmp_path / "mkt-content-plan")
    assert data == {"undeclared": [], "not_read": [], "runs": 1,
                    "not_judged": [{"skill": "mkt-content-plan", "path": "docs/guide.md", "runs": 1}]}


def test_undeclared_paths(tmp_path):
    event = tmp_path / "mkt-content-plan" / "iteration-2"
    for folder in ("with_skill/run-1", "with_skill/run-2", "with_skill.m2"):
        facts(event / "eval-1" / folder, created=["docs/brand/voice.md", "posts.md", "marketing/messaging.md"],
              modified=["AGENTS.md"], deleted=["docs/marketing/notes.md"])
    put(event, "event.json", json.dumps({"version": "0.0.1"}))
    data = run_report(1, event)
    assert data["runs"] == 3
    assert found(data) == {("docs/brand/voice.md", "created", 3), ("marketing/messaging.md", "created", 3),
                           ("AGENTS.md", "modified", 3), ("docs/marketing/notes.md", "deleted", 3)}
    r = cli("run", event / "eval-1" / "with_skill" / "run-2")
    assert r.returncode == 1 and "current version" in r.stderr
    assert "UNDECLARED  mkt-content-plan: AGENTS.md  (modified in 1 run(s): " in r.stdout


def test_a_name_with_line_breaks_does_not_end_the_facts(tmp_path):
    facts(tmp_path / "mkt-content-plan" / "iteration-1" / "eval-1" / "with_skill",
          created=["a\nmodified:\ndeleted:\nunchanged inputs:", "docs/brand/voice.md"])
    assert run_report(3, tmp_path)["runs"] == 0


def test_a_run_that_registers_its_own_path_is_said(tmp_path):
    run = facts(tmp_path / "mkt-content-plan" / "iteration-1" / "eval-1" / "with_skill",
                created=["docs/plans/p.md"], modified=["docs/workbench/state.md"])
    put(run / "cwd", "docs/workbench/state.md",
        "| docs/marketing/calendar.md (at docs/plans/p.md) | existing | approved | 2026-01-01 |\n")
    r = cli("run", tmp_path)
    assert r.returncode == 0 and "changed the state file whose registrations" in r.stderr


def test_registered_modified_and_local_paths(tmp_path):
    run = facts(tmp_path / "mkt-content-plan" / "iteration-1" / "eval-1" / "with_skill",
                created=[".workbench-local/video/edit-proposal.json", "docs/conteudo/plan.md", "docs/Marketing/ideas.md"],
                modified=["ARCHITECTURE.md", "marketing/messaging.md", "src/app.py"])
    put(run / "cwd", "docs/workbench/state.md",
        "| docs/engineering/architecture.md (at ARCHITECTURE.md) | existing | approved | 2026-01-01 |\n")
    data = run_report(1, tmp_path)
    assert found(data) == {(".workbench-local/video/edit-proposal.json", "created", 1), ("ARCHITECTURE.md", "modified", 1),
                           ("docs/Marketing/ideas.md", "created", 1), ("marketing/messaging.md", "modified", 1)}
    assert [o["path"] for o in data["not_judged"]] == ["docs/conteudo/plan.md"]


def test_the_other_skills_of_the_case_and_an_unknown_skill(tmp_path):
    cases = json.loads((ROOT / "skills" / "core-orchestrator" / "evals" / "evals.json").read_text(encoding="utf-8"))["evals"]
    case, path = next((c["id"], out) for c in cases for n in c.get("skills") or [] if n != "core-orchestrator"
                      for out in lc.skill_meta.declared(str(ROOT / "skills" / n))["outputs"] if "<" not in out)
    facts(tmp_path / "core-orchestrator" / "iteration-1" / f"eval-{case}" / "with_skill", created=[path])
    assert run_report(0, tmp_path)["runs"] == 1
    lost = facts(tmp_path / "no-such-skill" / "iteration-1" / "eval-1" / "with_skill", created=["docs/brand/voice.md"])
    data = run_report(3, tmp_path)
    assert data["runs"] == 1 and data["not_read"] == [str(lost)]


def test_missing_facts_registered_slot_and_skill_option(tmp_path):
    run = tmp_path / "loose" / "with_skill"
    (run / "outputs").mkdir(parents=True)
    assert run_report(3, run, "--skill", "mkt-content-plan")["not_read"] == [str(run)]
    facts(run, created=["plans/next.md", "docs/brand/voice.md"])
    put(run / "cwd", "docs/workbench/state.md",
        "| docs/marketing/calendar.md (at plans/) | existing | approved | 2026-01-01 |\n"
        "| docs/brand/voice.md (at docs/brand/voice.md) | existing | approved | 2026-01-01 |\n")
    assert found(run_report(1, run, "--skill", "mkt-content-plan")) == {("docs/brand/voice.md", "created", 1)}
    put(run, "facts.md", "something else\n")
    assert run_report(3, run, "--skill", "mkt-content-plan")["runs"] == 0


def test_recorded_runs_of_the_corpus_keep_the_rule(tmp_path):
    lines = (ROOT / "runtime" / "tests" / "corpus" / "endings.jsonl").read_text(encoding="utf-8").splitlines()
    for n, line in enumerate(lines):
        row = json.loads(line)
        facts(tmp_path / row["skill"] / "iteration-1" / f"eval-{n}" / "with_skill",
              created=row.get("created") or [], modified=row.get("modified") or [], deleted=row.get("deleted") or [])
    data = run_report(0, tmp_path)
    assert data["undeclared"] == [] and data["runs"] == len(lines)


# --- 10: the command line --------------------------------------------------------------------------------------

def test_exit_codes_and_usage(tmp_path):
    help_text = cli("--help")
    assert help_text.returncode == 0 and "project" in help_text.stdout and "run" in help_text.stdout
    plain = tmp_path / "plain"
    put(plain, "README.md")
    put(plain, "src/app.py")
    unknown = tmp_path / "no-such-skill" / "iteration-1" / "eval-1" / "with_skill"
    facts(unknown)
    for args in ((), ("project",), ("nothing", tmp_path), ("project", tmp_path / "absent"), ("project", plain),
                 ("run", plain), ("run", unknown), ("run", tmp_path / "absent")):
        r = cli(*args)
        assert r.returncode == 2 and r.stdout == "" and r.stderr, args
