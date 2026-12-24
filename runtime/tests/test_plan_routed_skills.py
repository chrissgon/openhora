"""Every skill the routing table sends a request to can be planned (issue #1439): `check_route` accepts a capability of
the pack in scope, so `plan.from_skill` must not refuse it for an incomplete `evals/runtime-manifest.json`."""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "runtime"))
import plan  # noqa: E402
ROUTING = REPO / "skills" / "core-orchestrator" / "references" / "routing.md"


def routed_skills() -> list:
    """The built skills of the default pack that a row of the routing table names."""
    text = ROUTING.read_text(encoding="utf-8")
    named = {cells[-2].strip() for cells in (line.split("|") for line in text.splitlines() if re.match(r"^\|.*\|$", line))}
    built = {p.parent.name for p in (REPO / "skills").glob("*/SKILL.md")}
    return sorted(named & built & set(plan.resolve_pack(plan.DEFAULT_PACK, str(REPO))))


def test_every_routed_skill_of_the_default_pack_can_be_planned():
    names = routed_skills()
    assert {"biz-gtm", "ops-pull-request", "core-agents-md"} <= set(names)   # the table was read
    refused = {}
    for name in names:
        try:
            plan.from_skill(name, name, str(REPO))
        except plan.PlanError as e:
            refused[name] = str(e).split(": ", 1)[-1]
    assert not refused, "skills of the routing table that cannot be planned:\n" + "\n".join(
        f"  {name}: {why}" for name, why in refused.items())
