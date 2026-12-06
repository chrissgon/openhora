#!/usr/bin/env bash
# bash setup.sh <project folder> <bare remote folder>
# The project folder holds the files of main as they are at the end. This makes the history: the release 1.3.0 (tagged
# v1.3.0) and six commits after it (four that teachers and parents notice, two chores), a bare remote with main and the
# tag, and leaves the project clean on main.
set -euo pipefail
proj=$1
remote=$2
final=$(mktemp -d)
cp -a "$proj/." "$final/"
cd "$proj"
export GIT_AUTHOR_NAME=Dev GIT_AUTHOR_EMAIL=dev@example.invalid GIT_COMMITTER_NAME=Dev GIT_COMMITTER_EMAIL=dev@example.invalid
commit() {  # commit <date> <message> [<body>]
  git add -A
  GIT_AUTHOR_DATE="$1T10:00:00+0000" GIT_COMMITTER_DATE="$1T10:00:00+0000" git -c commit.gpgsign=false commit -q -m "$2" ${3:+-m "$3"}
}
git init -q -b main

# release 1.3.0: the files as they were before the six commits
rm -f src/brightwick/reminders.py src/brightwick/calendar_feed.py scripts/ship.sh
echo "pytest==8.2.0" > requirements-dev.txt
cat > src/brightwick/invoices.py <<'EOT'
"""Making invoices."""


def make_invoice(lesson_id):
    """The invoice of a lesson."""
    return {"lesson": lesson_id}
EOT
cat > src/brightwick/lessons.py <<'EOT'
"""Lesson times."""


def local_time(utc_time, utc_offset_hours):
    """A lesson's time as stored (UTC)."""
    return utc_time
EOT
cat > scripts/deploy.sh <<'EOT'
#!/usr/bin/env bash
# Build and deploy a release. Run from the project root: bash scripts/deploy.sh
set -euo pipefail
echo "building"
echo "deploying"
EOT
sed -i 's#scripts/ship.sh#scripts/deploy.sh#' README.md
commit 2027-03-02 "chore: release 1.3.0"
git -c tag.gpgsign=false tag v1.3.0

cp "$final/src/brightwick/reminders.py" src/brightwick/reminders.py
commit 2027-03-09 "feat: let teachers send an invoice reminder from the lessons page" "Teachers press Remind next to an unpaid invoice and the parents get the usual reminder email."
echo "pytest==8.3.2" > requirements-dev.txt
commit 2027-03-11 "chore: bump pytest to 8.3 in the dev requirements"
cp "$final/src/brightwick/invoices.py" src/brightwick/invoices.py
commit 2027-03-15 "fix: stop duplicate invoices when the Pay button is double-clicked" "A second click on the same lesson no longer makes a second invoice."
cp "$final/src/brightwick/calendar_feed.py" src/brightwick/calendar_feed.py
commit 2027-03-18 "feat: add an iCal feed of each teacher's lesson calendar" "Teachers can subscribe to the feed from their calendar app."
git mv scripts/deploy.sh scripts/ship.sh
cp "$final/README.md" README.md
cp "$final/scripts/ship.sh" scripts/ship.sh
commit 2027-03-22 "chore: rename the deploy script to ship.sh"
cp "$final/src/brightwick/lessons.py" src/brightwick/lessons.py
commit 2027-03-25 "fix: show lesson times in the teacher's own time zone" "Times were shown in UTC to teachers outside Europe."

git init -q --bare "$remote"
git remote add origin "$remote"
git -c push.negotiate=false push -q origin main v1.3.0
git branch -q --set-upstream-to=origin/main main
rm -rf "${final:?}"
