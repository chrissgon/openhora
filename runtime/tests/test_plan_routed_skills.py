"""Every skill the routing table sends a request to can be planned (issue #1439): `check_route` accepts a capability of
the pack in scope, so `plan.from_skill` must not refuse it, and a run needs a whole `evals/runtime-manifest.json`.
The skills that do not meet this are named below; both lists may only shrink."""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "runtime"))
import endings  # noqa: E402
import manifest  # noqa: E402
import plan  # noqa: E402

ROUTING = REPO / "skills" / "core-orchestrator" / "references" / "routing.md"

# A whole manifest would make these plannable and nothing would be delivered: a refusal is better (#1439).
REFUSED = {
    "ops-branch-sync": "a run's copy has no remote and no history, so the skill would answer 'already up to date'",
    "core-agents-md": "AGENTS.md is not returned from a run, so it ends done while the reply says the file was updated",
}

# No manifest file: `plan.from_skill` accepts them (`plan.mandatory` reads an absent one as False), a run refuses them.
NO_MANIFEST = {"brand-profile", "brand-video-identity", "core-critique", "core-project-init", "core-research",
               "core-security-audit", "core-skill-creator", "eng-codebase-map", "mkt-publish", "ops-ci-pipeline",
               "ops-repo-baseline"}


def routed_skills() -> list:
    """The built skills of the default pack that a row of the routing table names."""
    text = ROUTING.read_text(encoding="utf-8")
    named = {cells[-2].strip() for cells in (line.split("|") for line in text.splitlines() if re.match(r"^\|.*\|$", line))}
    built = {p.parent.name for p in (REPO / "skills").glob("*/SKILL.md")}
    return sorted(named & built & set(plan.resolve_pack(plan.DEFAULT_PACK, str(REPO))))


def refusal(name: str) -> str:
    """Why the skill cannot be planned and run, or "" when it can."""
    try:
        plan.from_skill(name, name, str(REPO))
        manifest.load(str(REPO), name)
    except (plan.PlanError, manifest.ManifestError) as e:
        return str(e).split(": ", 1)[-1]
    return ""


def test_every_routed_skill_of_the_default_pack_can_be_planned_and_run():
    names = routed_skills()
    assert {"biz-gtm", "ops-pull-request", "core-agents-md"} <= set(names)   # the table was read
    excepted = set(REFUSED) | NO_MANIFEST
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
    assert {"product-roadmap", "eng-security-review"} <= set(names)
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
