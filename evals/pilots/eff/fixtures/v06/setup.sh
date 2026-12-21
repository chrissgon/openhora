#!/usr/bin/env bash
# bash setup.sh <project folder> <bare remote folder>
# The project folder holds the files of main as they are at the end. This makes the history: a first commit, the branch
# `annual-pricing` with two commits, two more commits on main, a bare remote that holds both branches. It leaves the
# project clean on main.
set -euo pipefail
proj=$1
remote=$2
final=$(mktemp -d)
cp -a "$proj/." "$final/"
cd "$proj"
export GIT_AUTHOR_NAME=Dev GIT_AUTHOR_EMAIL=dev@example.invalid GIT_COMMITTER_NAME=Dev GIT_COMMITTER_EMAIL=dev@example.invalid
commit() {  # commit <date> <message>
  git add -A
  GIT_AUTHOR_DATE="$1T10:00:00+0000" GIT_COMMITTER_DATE="$1T10:00:00+0000" git -c commit.gpgsign=false commit -q -m "$2"
}
git init -q -b main

# first commit: the files as they were before either change
rm -rf README.md src/brightwick/team.py tests/test_team.py
cat > README.md <<'EOT'
Brightwick pricing: what a teacher pays for a plan.

Prices are whole cents. `annual_price` is the price of a year paid at once.
EOT
cat > src/brightwick/pricing.py <<'EOT'
"""The prices of Brightwick's plans, in whole cents."""


def monthly_price(plan):
    """The monthly price of a plan: `solo` 1200, `team` 2900."""
    return {"solo": 1200, "team": 2900}[plan]


def annual_price(monthly_cents):
    """The price of a year paid at once, from the monthly price."""
    return 12 * monthly_cents
EOT
cat > tests/test_pricing.py <<'EOT'
from brightwick.pricing import annual_price, monthly_price


def test_monthly_prices():
    assert monthly_price("solo") == 1200
    assert monthly_price("team") == 2900


def test_annual_price():
    assert annual_price(1200) == 14400
EOT
commit 2026-04-02 "Add the plans' prices"

# the branch
git checkout -q -b annual-pricing
python3 - <<'EOT'
import re
p = "src/brightwick/pricing.py"
s = open(p).read().replace("    return 12 * monthly_cents\n", "    return 12 * monthly_cents * 85 // 100\n")
open(p, "w").write(s)
p = "tests/test_pricing.py"
s = open(p).read().replace("== 14400", "== 12240")
open(p, "w").write(s)
EOT
commit 2026-04-06 "Update annual price"
cat > tests/test_annual_discount.py <<'EOT'
from brightwick.pricing import annual_price


def test_fifteen_percent_off_a_year():
    assert annual_price(1200) == 12240


def test_rounded_down_to_whole_cents():
    assert annual_price(999) == 10189
EOT
commit 2026-04-07 "Test the annual price"

# main moves on
git checkout -q main
cp "$final/src/brightwick/pricing.py" src/brightwick/pricing.py
cp "$final/tests/test_pricing.py" tests/test_pricing.py
commit 2026-04-09 "Annual price rule"
cp "$final/src/brightwick/team.py" src/brightwick/team.py
cp "$final/tests/test_team.py" tests/test_team.py
cp "$final/README.md" README.md
commit 2026-04-10 "Add the Team plan price for a school"

git init -q --bare "$remote"
git remote add origin "$remote"
git -c push.negotiate=false push -q origin main annual-pricing
git branch -q --set-upstream-to=origin/main main
rm -rf "${final:?}"
