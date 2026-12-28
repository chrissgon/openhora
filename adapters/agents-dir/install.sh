#!/usr/bin/env bash
# Install openhora skills into the cross-tool skills directory.
#
# Usage: bash adapters/agents-dir/install.sh [--pack <name>] [--project <dir>] [--copy] [--dry-run] [--uninstall]
#
# Default target is ~/.agents/skills (read by Codex, Cursor, Cline, OpenCode, OpenClaw and others).
# --pack <name>    which skills to install (packs/<name>.txt); default: default
# --project <dir>  target <dir>/.agents/skills instead of the user-level directory
# --copy           copy folders instead of symlinking (for filesystems without symlinks)
# --uninstall      remove everything this installer made in the target, whatever pack installed it
# WORKBENCH_ROOT, the folder that holds skills/, shared/ and providers/ (the parent of the target), is
# printed on stderr as WORKBENCH_ROOT=<path> and given as "workbench_root" in the JSON; the installer
# sets it nowhere: the person sets it, so that providers/resolve.py finds the installed providers. It
# serves the providers only: it holds no scripts/. Nothing is printed, and "workbench_root" is null,
# when the providers folder there is not one this installer made.
# The providers go beside the skills too, in <target>/../providers: a real folder holding the marker,
# with links to the checkout's entries or, with --copy, the files git tracks in providers/ without its
# tests folders. A providers folder this installer did not make is left alone and reported. A checkout
# that lacks providers/resolve.py, or a file git tracks there, installs no providers (exit 1).
# --copy takes only the files git tracks, of the skills and the shared references too (an untracked
# file is never copied: it can hold a secret), so it needs a git clone of the workbench. Where git
# lists no file (a ZIP, say), it changes nothing and exits 1: run it without --copy, or from a clone.
# A folder is built under a temporary name (.openhora-tmp.*) and renamed, so that a run that stops
# midway leaves nothing this installer would not recognise; the next run removes what was left.
# The shared references go beside the skills, in <target>/../shared/references, so that a skill's
# ../../shared/references/<file> resolves by the installed path. A pack that selects no skill is
# reported and changes nothing (exit 0). Installing a pack removes what an earlier pack installed
# and this one does not select, a dangling link to a renamed or removed skill included.
# Replaces or removes only what it made (its symlinks, or copies holding its marker file; the
# shared and providers folders hold the marker in both modes). A folder of the same
# name that is not its own, one that holds only the marker of before the rename included, is skipped and reported, and the run exits 1. Exit 2 on a usage error.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
SKILLS="$ROOT/skills"
TARGET="$HOME/.agents/skills"
PACK="default" DRY=0 UNINSTALL=0 COPY=0
need() { [[ $# -ge 2 ]] || { echo "Error: $1 needs a value. See --help." >&2; exit 2; }; }
while [[ $# -gt 0 ]]; do
  case "$1" in
    --pack) need "$@"; PACK="$2"; shift 2 ;;
    --project) need "$@"; TARGET="$2/.agents/skills"; shift 2 ;;
    --copy) COPY=1; shift ;;
    --dry-run) DRY=1; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    --help|-h) sed -n '2,31p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Error: unknown option '$1'. See --help." >&2; exit 2 ;;
  esac
done
TARGET="$(python3 -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$TARGET")"
WBROOT="$(dirname "$TARGET")"
SHARED="$WBROOT/shared"
PROVIDERS="$WBROOT/providers"
names=()
selected="$(python3 "$ROOT/scripts/select_skills.py" --pack "$PACK" --lines)" || exit 2
while IFS= read -r n; do [[ -n "$n" ]] && names+=("$n"); done <<< "$selected"
# One JSON line on stdout, built by a JSON writer so that a path holding a quote or a backslash
# stays valid JSON. Arguments: key=value (a string), key:=value (a number or true/false),
# key@=a line-separated list.
emit() {
  python3 - "$@" <<'PY'
import json, sys
out = {}
for arg in sys.argv[1:]:
    key, sep, value = arg.partition("=")
    if key.endswith(":"):
        out[key[:-1]] = json.loads(value)
    elif key.endswith("@"):
        out[key[:-1]] = [v for v in value.split("\n") if v]
    else:
        out[key] = value
print(json.dumps(out))
PY
}
joined() { local IFS=$'\n'; echo "$*"; }
MODE="$([[ $COPY -eq 1 ]] && echo copy || echo symlink)"
MARK=".installed-by-openhora"
TMPNAME=".openhora-tmp"
marked() { [[ -f "$1/$MARK" ]]; }
foreign_folder() { [[ -e "$1" || -L "$1" ]] && { [[ -L "$1" ]] || ! marked "$1"; }; }
# The workbench root, printed and put in the JSON only where the providers folder is not someone else's.
root_field="workbench_root:=null"
say_root() {
  if foreign_folder "$PROVIDERS" || { [[ $1 == done ]] && ! marked "$PROVIDERS"; }; then
    echo "No WORKBENCH_ROOT to set: $PROVIDERS does not hold the providers of this install." >&2
    return 0
  fi
  echo "WORKBENCH_ROOT=$WBROOT" >&2
  root_field="workbench_root=$WBROOT"
}
if [[ $DRY -eq 1 ]]; then
  say_root planned
  emit "target=$TARGET" "shared=$SHARED" "providers=$PROVIDERS" "$root_field" "pack=$PACK" "mode=$MODE" "uninstall:=$UNINSTALL" \
    "skills@=$(joined ${names[@]+"${names[@]}"})"
  exit 0
fi
if [[ $UNINSTALL -eq 0 && ${#names[@]} -eq 0 ]]; then
  echo "Pack '$PACK' selects no skill: nothing was installed and nothing was changed in $TARGET." >&2
  say_root done
  emit "target=$TARGET" "$root_field" "pack=$PACK" "installed:=0" "skipped@=" "uninstall:=0"
  exit 0
fi
# Only what this script made is replaced or removed: a symlink into this checkout's skills, or a
# folder holding the marker file. Anything else with the same name is the user's; it is skipped and
# reported, never deleted.
ours() {
  if [[ -L "$1" ]]; then [[ "$(readlink -- "$1")" == "$SKILLS/"* ]]; return; fi
  [[ -d "$1" ]] && marked "$1"
}
# The temporary sibling of a folder: where it is built ($2 new), and where it goes to be removed (old).
beside() { echo "${1%/*}/$TMPNAME.$2.${1##*/}.$$"; }
# Remove a folder of ours that has a temporary name, the marker last: a run that stops here leaves it
# marked, or empty, and the next run removes it.
drop() {
  local e inside=()
  for e in "$1"/* "$1"/.[!.]* "$1"/..?*; do
    [[ ( -e "$e" || -L "$e" ) && "${e##*/}" != "$MARK" ]] || continue
    inside+=("${e:?}")
  done
  if [[ ${#inside[@]} -gt 0 ]]; then rm -rf -- "${inside[@]}"; fi  # security-scan: allow rm-unguarded -- the list is not empty here and each entry is checked with :? when added
  rm -f -- "$1/$MARK"
  rmdir -- "$1"
}
remove_folder() {
  local aside
  aside="$(beside "$1" old)"
  mv -- "$1" "$aside"
  drop "$aside"
}
# What a stopped run left under a temporary name: ours when marked, or empty.
clean_leftovers() {
  local d
  for d in "$1/$TMPNAME".*; do
    [[ -d "$d" && ! -L "$d" ]] || continue
    if marked "$d"; then drop "$d"; continue; fi
    rmdir -- "$d" 2>/dev/null ||
      echo "Left in place: $d is not empty and holds no marker of this installer; remove it yourself if you do not need it." >&2
  done
}
# An empty, marked folder under the temporary name of $1; printed.
build_beside() {
  local tmp
  tmp="$(beside "$1" new)"
  mkdir -- "$tmp"
  : > "$tmp/$MARK"
  echo "$tmp"
}
remove_ours() {
  if [[ -L "$1" ]]; then rm -f -- "$1"; elif [[ -d "$1" ]]; then remove_folder "$1"; fi
}
selects() {
  local n
  for n in ${names[@]+"${names[@]}"}; do [[ "$n" == "$1" ]] && return 0; done
  return 1
}
# The files git tracks, read once, before anything is removed. GIT_DIR and its like are unset, so
# that git reads the repository the checkout is in. Empty where there is no git, or where git lists
# nothing (a folder with no git of its own inside another repository). git's own words are shown only
# where the checkout has a .git, since then something is wrong with it.
TRACKED=""
if [[ $UNINSTALL -eq 0 ]]; then
  list() { env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE git -C "$ROOT" ls-files -z -- skills shared/references providers | tr '\0' '\n'; }
  if [[ $COPY -eq 1 && -e "$ROOT/.git" ]]; then TRACKED="$(list)" || TRACKED=""; else TRACKED="$(list 2>/dev/null)" || TRACKED=""; fi
fi
if [[ $UNINSTALL -eq 0 && $COPY -eq 1 && -z "$TRACKED" ]]; then
  echo "Nothing was installed or changed: --copy copies only the files git tracks, and git lists none in $ROOT. Run it again without --copy (links, which work from a ZIP), or install from a git clone of the workbench." >&2
  if marked "$PROVIDERS" && ! foreign_folder "$PROVIDERS"; then say_root done; fi
  emit "target=$TARGET" "$root_field" "pack=$PACK" "installed:=0" "skipped@=" "uninstall:=0"
  exit 1
fi
tracks() { grep -qxF -- "$1" <<< "$TRACKED"; }
# The tracked files of the folder $1; with $2, without those in a folder of that name. The names of
# the folders asked for hold no character that grep reads as a pattern.
listed() {
  if [[ -n "${2:-}" ]]; then
    { grep -- "^$1/" <<< "$TRACKED" || true; } | { grep -v -- "/$2/" || true; }
  else
    grep -- "^$1/" <<< "$TRACKED" || true
  fi
}
# The first file of the list $1 that is not on disk.
first_missing() {
  local f
  while IFS= read -r f; do
    [[ -z "$f" || -e "$ROOT/$f" || -L "$ROOT/$f" ]] || { printf '%s\n' "$f"; return 0; }
  done <<< "$1"
}
# Copy the files of the list $2, all below the folder $1, into $3: the folders made in one call, then
# one cp for each run of files of the same folder.
copy_listed() {
  local f rel dir at="" batch=() dirs=() seen=$'\n'
  while IFS= read -r f; do
    rel="${f#"$1"/}"
    [[ "$rel" == */* ]] || continue
    dir="${rel%/*}"
    [[ "$seen" == *$'\n'"$dir"$'\n'* ]] && continue
    seen+="$dir"$'\n'
    dirs+=("$3/$dir")
  done <<< "$2"
  mkdir -p -- "$3" ${dirs[@]+"${dirs[@]}"}
  while IFS= read -r f; do
    [[ -n "$f" ]] || continue
    rel="${f#"$1"/}"
    if [[ "$rel" == */* ]]; then dir="$3/${rel%/*}"; else dir="$3"; fi
    if [[ "$dir" != "$at" && ${#batch[@]} -gt 0 ]]; then cp -P "${batch[@]}" "$at/"; batch=(); fi
    at="$dir"
    batch+=("$ROOT/$f")
  done <<< "$2"
  if [[ ${#batch[@]} -gt 0 ]]; then cp -P "${batch[@]}" "$at/"; fi
}
NOT_TRACKED="and --copy copies only the files git tracks. Install from a git clone of the workbench, or without --copy."
done_count=0 skipped=()
[[ $UNINSTALL -eq 1 ]] || mkdir -p "$TARGET"
clean_leftovers "$WBROOT"
clean_leftovers "$TARGET"
# What an earlier run left and this one does not want: on an install, everything of ours outside the
# pack; on an uninstall, everything of ours.
stale=0
if [[ -d "$TARGET" ]]; then
  for dest in "$TARGET"/*; do
    [[ -e "$dest" || -L "$dest" ]] || continue
    ours "$dest" || continue
    if [[ $UNINSTALL -eq 0 ]] && selects "$(basename "$dest")"; then continue; fi
    remove_ours "$dest"
    if [[ $UNINSTALL -eq 1 ]]; then done_count=$((done_count + 1)); else stale=$((stale + 1)); fi
  done
fi
for n in ${names[@]+"${names[@]}"}; do
  dest="$TARGET/$n" src="$SKILLS/$n"
  if [[ -e "$dest" || -L "$dest" ]] && ! ours "$dest"; then
    echo "Skipped $dest: it exists and this installer did not create it. Move it away and run again." >&2
    skipped+=("$n")
    continue
  fi
  [[ $UNINSTALL -eq 1 ]] && continue
  if [[ $COPY -eq 1 ]]; then
    why=""
    files="$(listed "skills/$n")"
    if [[ $'\n'"$files"$'\n' != *$'\n'"skills/$n/SKILL.md"$'\n'* ]]; then
      why="git does not list skills/$n/SKILL.md among the files it tracks in $ROOT, $NOT_TRACKED"
    else
      missing="$(first_missing "$files")"
      [[ -z "$missing" ]] || why="$ROOT/$missing is missing, though git tracks it. Restore it and run again."
    fi
    if [[ -n "$why" ]]; then
      echo "Skipped $dest: $why" >&2
      skipped+=("$n")
      continue
    fi
    tmp="$(build_beside "$dest")"
    copy_listed "skills/$n" "$files" "$tmp"
    remove_ours "$dest"
    mv -- "$tmp" "$dest"
  else
    remove_ours "$dest"
    ln -s "$src" "$dest"
  fi
  done_count=$((done_count + 1))
done
# The shared folder: a real folder holding the marker in both modes, with `references` inside it
# (a link into the checkout, or a copy with --copy). A `shared` this installer did not make is the
# user's or another tool's: it is left alone and reported.
shared_state="absent"
if foreign_folder "$SHARED"; then
  echo "Skipped $SHARED: it exists and this installer did not create it, so the shared references were not installed. Move it away and run again." >&2
  skipped+=("shared")
  shared_state="skipped"
elif [[ $UNINSTALL -eq 1 ]]; then
  [[ -d "$SHARED" ]] && { remove_folder "$SHARED"; shared_state="removed"; }
else
  why=""
  if [[ $COPY -eq 1 ]]; then
    files="$(listed shared/references)"
    if [[ -z "$files" ]]; then
      why="git does not list shared/references among the files it tracks in $ROOT, $NOT_TRACKED"
    else
      missing="$(first_missing "$files")"
      [[ -z "$missing" ]] || why="$ROOT/$missing is missing, though git tracks it. Restore it and run again."
    fi
  fi
  if [[ -n "$why" ]]; then
    echo "Skipped $SHARED: $why A shared folder already there was left as it was." >&2
    skipped+=("shared")
    shared_state="skipped"
  else
    tmp="$(build_beside "$SHARED")"
    if [[ $COPY -eq 1 ]]; then copy_listed shared/references "$files" "$tmp/references"; else ln -s "$ROOT/shared/references" "$tmp/references"; fi
    [[ -d "$SHARED" ]] && remove_folder "$SHARED"
    mv -- "$tmp" "$SHARED"
    shared_state="installed"
  fi
fi
# The providers folder, the same way: a real folder holding the marker, with one link per entry of the
# checkout's providers/ or, with --copy, the files git tracks there outside the folders named tests.
providers_state="absent"
if foreign_folder "$PROVIDERS"; then
  if [[ $UNINSTALL -eq 1 ]]; then
    echo "Skipped $PROVIDERS: left in place: this installer did not create it." >&2
  else
    echo "Skipped $PROVIDERS: it exists and this installer did not create it, so the providers were not installed. Move it away and run again." >&2
  fi
  skipped+=("providers")
  providers_state="skipped"
elif [[ $UNINSTALL -eq 1 ]]; then
  [[ -d "$PROVIDERS" ]] && { remove_folder "$PROVIDERS"; providers_state="removed"; }
else
  why=""
  if [[ ! -f "$ROOT/providers/resolve.py" ]]; then
    why="$ROOT holds no providers/resolve.py. Restore it and run again."
  elif [[ $COPY -eq 1 ]] && ! tracks providers/resolve.py; then
    why="git does not list providers/resolve.py among the files it tracks in $ROOT, $NOT_TRACKED"
  else
    missing="$(first_missing "$(listed providers tests)")"
    [[ -z "$missing" ]] || why="$ROOT/$missing is missing, though git tracks it. Restore it and run again."
  fi
  if [[ -n "$why" ]]; then
    echo "Skipped $PROVIDERS: $why A providers folder already there was left as it was." >&2
    skipped+=("providers")
    providers_state="skipped"
  else
    tmp="$(build_beside "$PROVIDERS")"
    if [[ $COPY -eq 1 ]]; then
      copy_listed providers "$(listed providers tests)" "$tmp"
    else
      for e in "$ROOT/providers"/* "$ROOT/providers"/.[!.]*; do
        [[ -e "$e" || -L "$e" ]] || continue
        ln -s "$e" "$tmp/$(basename "$e")"
      done
    fi
    [[ -d "$PROVIDERS" ]] && remove_folder "$PROVIDERS"
    mv -- "$tmp" "$PROVIDERS"
    providers_state="installed"
  fi
fi
if [[ $UNINSTALL -eq 0 ]]; then say_root done
elif ! foreign_folder "$PROVIDERS"; then root_field="workbench_root=$WBROOT"
fi
emit "target=$TARGET" "$root_field" "pack=$PACK" "$([[ $UNINSTALL -eq 1 ]] && echo removed || echo installed):=$done_count" \
  "stale_removed:=$stale" "shared=$shared_state" "providers=$providers_state" "skipped@=$(joined ${skipped[@]+"${skipped[@]}"})" \
  "uninstall:=$UNINSTALL"
if [[ $UNINSTALL -eq 0 && $done_count -gt 0 ]]; then
  echo "If you use Codex CLI: by default it shows its model only the names of the skills, not when to use each one. To change that, see \"The list of skills\" in $HERE/README.md." >&2
fi
[[ ${#skipped[@]} -eq 0 ]] || exit 1
