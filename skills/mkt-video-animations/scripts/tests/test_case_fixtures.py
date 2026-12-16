"""The eval cases' recordings are valid transcripts and prosody files of the transcriber, by the provider's own checks (the checks of
transcript.schema.json and prosody.schema.json, without a schema library)."""
import importlib.util
import json
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[2]
TRANSCRIBER = SKILL.parents[1] / "providers" / "transcriber"
FILES = SKILL / "evals" / "files"
RECORDINGS = sorted(p.name for p in FILES.glob("rec-*"))
REC = ".workbench-local/video/recording/"


def provider():
    spec = importlib.util.spec_from_file_location("transcriber_under_test", TRANSCRIBER / "whispercpp.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load(name, what):
    return json.loads((FILES / name / REC / what).read_text(encoding="utf-8"))


def test_the_case_recordings_exist():
    assert RECORDINGS == ["rec-mentor", "rec-pendentes", "rec-planilha"]


@pytest.mark.parametrize("name", RECORDINGS)
def test_the_transcript_is_valid(name):
    provider().check_transcript(load(name, "transcript.json"))


@pytest.mark.parametrize("name", RECORDINGS)
def test_the_prosody_is_valid_for_its_transcript(name):
    wc = provider()
    _, digest = wc.prosody_rules().load_thresholds(str(TRANSCRIBER / "prosody-thresholds.json"))
    wc.check_prosody(load(name, "prosody.json"), load(name, "transcript.json"), digest)


@pytest.mark.parametrize("name", RECORDINGS)
def test_the_prosody_keys_are_the_real_ones(name):
    doc = load(name, "prosody.json")
    assert list(doc) == ["schema_version", "words", "facts"]
    assert list(doc["words"][0]) == ["i", "pitch", "pitch_st", "loud", "loud_db", "rate", "pause_after_ms", "emphasis"]
    assert any(r["emphasis"] for r in doc["words"]) and any(r["pause_after_ms"] >= 300 for r in doc["words"])
