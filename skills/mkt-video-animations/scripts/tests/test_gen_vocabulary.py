"""Tests of gen_vocabulary.py: the committed vocabulary equals the generator's output, and --check says so."""
import json
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2]
ROOT = SKILL.parents[1]
SCRIPT = SKILL / "scripts" / "gen_vocabulary.py"
SOURCES = ["--catalogue", str(ROOT / "providers/renderer/blocks/catalogue.json"), "--presets", str(ROOT / "shared/references/video-presets.json"),
           "--renderer-presets", str(ROOT / "providers/renderer/renderer-presets.json"), "--captions", str(ROOT / "runtime/captions.py"),
           "--edl", str(ROOT / "providers/renderer/_edl.py")]


def run(out_dir, *extra):
    return subprocess.run([sys.executable, str(SCRIPT), *SOURCES, "--out-dir", str(out_dir), *extra], capture_output=True, text=True)


def test_committed_files_equal_the_generators_output():
    done = run(SKILL / "references", "--check")
    assert done.returncode == 0, done.stdout
    assert json.loads(done.stdout) == {"ok": True, "differs": []}


def test_check_exits_1_when_a_file_differs(tmp_path):
    assert run(tmp_path).returncode == 0
    (tmp_path / "vocabulary.md").write_text("changed\n", encoding="utf-8")
    done = run(tmp_path, "--check")
    assert done.returncode == 1
    assert json.loads(done.stdout)["differs"] == ["vocabulary.md"]


def test_check_exits_1_when_a_file_is_missing(tmp_path):
    done = run(tmp_path, "--check")
    assert done.returncode == 1
    assert sorted(json.loads(done.stdout)["differs"]) == ["vocabulary.json", "vocabulary.md"]


def test_unreadable_source_exits_2(tmp_path):
    bad = [a if a != str(ROOT / "runtime/captions.py") else str(tmp_path / "missing.py") for a in SOURCES]
    done = subprocess.run([sys.executable, str(SCRIPT), *bad, "--out-dir", str(tmp_path)], capture_output=True, text=True)
    assert done.returncode == 2


def test_the_vocabulary_holds_the_closed_lists(tmp_path):
    v = json.loads((SKILL / "references/vocabulary.json").read_text(encoding="utf-8"))
    assert {"edit", "delete", "merge", "split", "retake"} <= set(v["ops"]["refused"]) | set(v["ops"]["word_ops"])
    assert not set(v["ops"]["allowed"]) & set(v["ops"]["word_ops"])
    assert "oh:aside" in v["script_only"] and "oh:aside" not in v["addable"]
    assert all("remove" not in keys and "clear" not in keys and "id" not in keys or op == "font" or op == "audio_sfx_add" for op, keys in v["ops"]["allowed"].items())
    for op in v["ops"]["allowed"]:
        assert "why" in v["ops"]["allowed"][op]
    assert "oh:caption" in v["caption_blocks"]


def test_the_markdown_names_every_addable_block():
    v = json.loads((SKILL / "references/vocabulary.json").read_text(encoding="utf-8"))
    text = (SKILL / "references/vocabulary.md").read_text(encoding="utf-8")
    for name in v["addable"]:
        assert f"`{name}`" in text
