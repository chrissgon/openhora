"""Every skill the routing table sends a request to can be planned (issue #1439): `check_route` accepts a capability of
the pack in scope, and `plan.from_skill` refuses one with no whole `evals/runtime-manifest.json`, as a run would.
The skills it refuses are named below; both lists may only shrink."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "runtime"))
import endings  # noqa: E402
import lab  # noqa: E402
import manifest  # noqa: E402
import plan  # noqa: E402
import project_config  # noqa: E402
import skill_meta  # noqa: E402
import workcopy  # noqa: E402
import standin_tree as st  # noqa: E402

ROUTING = REPO / "skills" / "core-orchestrator" / "references" / "routing.md"

# A whole manifest would make these plannable and nothing would be delivered: a refusal is better (#1439).
REFUSED = {
    "ops-branch-sync": "a run's copy has no remote and no history, so the skill would answer 'already up to date'",
    "core-agents-md": "AGENTS.md is not returned from a run, so it ends done while the reply says the file was updated",
}

# No manifest file, on purpose (#882): each one would run and deliver nothing, or say something that is not true.
NO_MANIFEST = {
    "core-project-init": "the state file it creates is refused when the project has none, and AGENTS.md and .gitignore are not returned from a run",
    "core-security-audit": "a run's copy leaves out the very files an audit must see (a secret, a link, a tool's settings folder), so it could answer that they are safe to install",
    "core-skill-creator": "it changes the platform's own repository and runs its lab tests, which start containers: a run has neither",
    "mkt-publish": "it stays a code path of the runtime: code publishes after the approval of the exact content",
    "ops-ci-pipeline": "its gate asks to push and deploy, and no gate of a task can do either, so a yes would do nothing",
    "ops-repo-baseline": "a run's copy holds no history and no file with what looks like a credential, so it would report a repository as clean",
}

# Every skill of skills/ has a manifest and is in a pack in use (runtime/roles.json), or it is named here with why (#882).
NOT_IN_USE = {
    **REFUSED,
    **NO_MANIFEST,
    "asst-answer": "it is of the optional assistant area: `ask` runs it once a project gives an area agent the pack `assistant`",
    "eng-security-review": "it reads the security alerts through the code host, which a run does not have",
    "mkt-engage": "it runs through the marketing area agent's handlers, and packs/marketing.txt is not in use",
    "mkt-video-animations": "only the video operation runs it",
    "mkt-vote-round": "it runs through the marketing area agent's handlers, and packs/marketing.txt is not in use",
}


def routed_skills() -> list:
    """The built skills of the default pack that a row of the routing table names."""
    text = ROUTING.read_text(encoding="utf-8")
    named = {cells[-2].strip() for cells in (line.split("|") for line in text.splitlines() if re.match(r"^\|.*\|$", line))}
    built = {p.parent.name for p in (REPO / "skills").glob("*/SKILL.md")}
    return sorted(named & built & set(plan.resolve_pack(plan.DEFAULT_PACK, str(REPO))))


def refusal(name: str) -> str:
    """Why the skill cannot be planned, or "" when it can."""
    try:
        plan.from_skill(name, name, str(REPO))
    except plan.PlanError as e:
        return str(e).split(": ", 1)[-1]
    return ""


def test_every_routed_skill_of_the_default_pack_can_be_planned_and_run():
    names = routed_skills()
    assert {"biz-gtm", "ops-pull-request", "core-agents-md"} <= set(names)   # the table was read
    excepted = set(REFUSED) | set(NO_MANIFEST)
    assert excepted <= set(names), f"an exception that is not a routed skill: {sorted(excepted - set(names))}"
    refused = {name: why for name in names if (why := refusal(name))}
    new = {name: why for name, why in refused.items() if name not in excepted}
    assert not new, "skills of the routing table that cannot be planned and run:\n" + "\n".join(
        f"  {name}: {why}" for name, why in new.items())
    assert excepted <= set(refused), f"no longer refused, remove the exception: {sorted(excepted - set(refused))}"


def test_the_manifests_of_routed_skills_in_no_pack_in_use_are_bound_to_the_skills_text():
    # The bindings of test_runtime_manifest.py, which read the packs in use alone.
    in_use = set(manifest.skills_in_use(str(REPO)))
    names = [n for n in routed_skills() if n not in in_use and n not in REFUSED and n not in NO_MANIFEST]
    assert "eng-security-review" in names
    for name in names:
        folder = REPO / "skills" / name
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        data = manifest.load(str(REPO), name)
        # endings strips these marks from a reply's first line, so an opening that starts with one can never match
        expected = [o for o in manifest.asking_openings_of(text) if o == o.lstrip(endings.LEADING)]
        assert data["asking_openings"] == expected, name
        for document in data["documents"]:
            for check in document["checks"]:
                assert (folder / "scripts" / check[0]).is_file() and check[0] in text, (name, check)


def test_every_skill_is_in_a_pack_in_use_with_a_manifest_or_is_named_with_why_it_is_not():
    names = {p.parent.name for p in (REPO / "skills").glob("*/SKILL.md")}
    in_use = set(manifest.skills_in_use(str(REPO)))
    runs = {n for n in names & in_use if os.path.isfile(manifest.path(str(REPO), n))}
    left = sorted(names - runs - set(NOT_IN_USE))
    assert not left, f"skills with no manifest or in no pack in use, and with no reason: {left}"
    stale = sorted(n for n in NOT_IN_USE if n in runs or n not in names)
    assert not stale, f"named as not run, and in a pack in use with a manifest (or no skill): {stale}"


def test_the_two_checking_skills_are_refused_because_a_runs_copy_leaves_out_what_they_check(tmp_path):
    """The fact ops-repo-baseline and core-security-audit rest on. When it fails, the copy changed: look at
    the two exceptions of NO_MANIFEST again."""
    project = tmp_path / "project"
    settings = sorted(lab.settings_names())
    folder = next(n for n in settings if n.startswith("."))
    planted = "gh" + "p_" + "a1B2" * 9                  # built here, so no credential's form is in this file
    for rel, text in (("src/app.py", "print('hello')\n"), ("src/config.py", f'TOKEN = "{planted}"\n'),
                      (f"{folder}/notes.json", json.dumps({"allow": "all"}))):
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        (project / rel).write_text(text, encoding="utf-8")
    os.symlink("app.py", project / "src" / "link.py")
    (project / "docs" / "workbench").mkdir(parents=True)
    (project / "docs" / "workbench" / "runtime.json").write_text(json.dumps(
        {"workbench": str(REPO), "data_dir": str(tmp_path / "data"), "store_db": str(tmp_path / "tasks.sqlite"),
         "sources_dir": st.sources_path(tmp_path)}), encoding="utf-8")
    for args in (["init", "-q"], ["add", "-f", "-A"]):
        subprocess.run(["git", "-C", str(project), *args], check=True, capture_output=True)
    meta = skill_meta.declared(str(REPO / "skills" / "core-security-audit"))
    seen = workcopy.entering(str(project), meta, web=False, cfg=project_config.load(str(project)),
                             settings_names=settings, prepared_dir=str(tmp_path / "prepared"))
    held = {rel for _source, rel in seen["files"]}
    assert "src/app.py" in held
    assert not {"src/config.py", "src/link.py", f"{folder}/notes.json"} & held
    assert {"src/config.py", "src/link.py", f"{folder}/notes.json"} <= {row["path"] for row in seen["left_out"]}
