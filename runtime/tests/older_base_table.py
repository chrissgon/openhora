"""The table both rules of an older base are run through (issue #1455): runtime/changeset.py (the next task) and
providers/vcs/github.py (the approval). Each row is what a later commit does to a change that changed src/app.py,
removed src/old.py and created src/new.py. Invented names."""
from __future__ import annotations

# name: (the commits, each a list of (operation, path, text or new name)), the paths of the change that stop it
ROWS = {
    "same":   ([[("write", "src/app.py", "v2\n")]], ["src/app.py"]),
    "rename": ([[("move", "src/app.py", "src/moved.py")]], ["src/app.py"]),
    "delete": ([[("remove", "src/app.py", None)]], ["src/app.py"]),
    "new":    ([[("write", "src/new.py", "theirs\n")]], ["src/new.py"]),
    "folder": ([[("write", "src/new.py/inner.txt", "theirs\n")]], ["src/new.py"]),
    "case":   ([[("write", "src/New.py", "theirs\n")]], ["src/new.py"]),
    "undone": ([[("write", "src/app.py", "other\n")], [("write", "src/app.py", "v1\n")]], []),
    "unread": ([[("write", "docs-read.txt", "theirs\n")]], []),
}
PAIRS = [("a/b", "a/b", True), ("A/b", "a/B", True), ("a", "a/b", True), ("a/b/c", "a/b", True), ("a/b", "a/bc", False),
         ("a/b", "c/b", False), ("straße.txt", "STRASSE.TXT", True), ("a.txt", "a.tx", False),
         ("relat\u00f3rio.txt", "relato\u0301rio.txt", True), ("a\u00e7\u00e3o", "A\u00c7\u00c3O/x", True)]


def commit(git, folder, operations) -> None:
    """Make one commit of `operations` in the repository `folder`; git(folder, *args) runs git there."""
    for operation, rel, value in operations:
        if operation == "write":
            target = folder / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(value)
        elif operation == "move":
            git(folder, "mv", rel, value)
        else:
            git(folder, "rm", "-q", rel)
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "later")
