"""The verb `prosody` of providers/transcriber/whispercpp.py, offline: docker is a fake binary on PATH (transcriber_kit.Fake), the voice and the transcript are
fictional, and no test starts a container or reaches a network. What the container writes is what a test puts in the fake's scenario; the provider's own checks are
what is under test: the command, the mounts, the refusals, the checks of the output, the file it writes."""
import copy
import json
import os
import re
import stat
import subprocess
import sys

import pytest

import prosody_kit as pk
import transcriber_kit as kit
from transcriber_kit import provider, world  # noqa: F401  (fixtures)

ID = "sha256:" + "b" * 64
CPU_ARM = "-DGGML_CPU_ARM_ARCH=armv8.2-a+dotprod+fp16"


def option(argv, flag):
    return argv[argv.index(flag) + 1]


def built(world, image_id=ID):
    p = world.provider
    tag_, commit = p.dockerfile_pins()
    image = {"id": image_id, "arch": "arm64",
             "labels": {p.LABEL_DEFINITION: p.definition_hash(), p.LABEL_TAG: tag_, p.LABEL_COMMIT: commit,
                        p.LABEL_CPU + "arm64": CPU_ARM, p.LABEL_CPU + "amd64": "-DGGML_AVX2=ON"}}
    world.fake.update(images={p.image_tag(): image})
    folder = world.state / "transcriber"
    folder.mkdir(mode=0o700, exist_ok=True)
    (folder / p.BUILD_RECORD).write_text(json.dumps({"image_id": image_id}))


@pytest.fixture
def given(world):
    """The transcript of the fictional voice, a recording, and the paths the verb takes."""
    world.transcript = world.tmp / "transcript.json"
    pk.write_transcript(world.transcript)
    world.prosody_out = world.tmp / "out" / "prosody.json"
    return world


def container_doc(transcript=None, **facts_over):
    """What the container writes as prosody.json: one row for each word of the transcript (steady pitch and loudness, the rate the rules of _prosody.py
    give the word's text and times against the median of the words'), and its own facts."""
    transcript = transcript or pk.transcript()
    rules = kit.load_provider().prosody_rules()
    th, _ = rules.load_thresholds(str(kit.PROVIDER_DIR / "prosody-thresholds.json"))
    language = transcript.get("language") if isinstance(transcript.get("language"), str) else ""
    rates = [rules.word_rate(w["text"], w["start"], w["end"], language, th) for w in transcript["words"]]
    found = sorted(r for r in rates if r is not None)
    median = None if not found else round(found[len(found) // 2] if len(found) % 2 else (found[len(found) // 2 - 1] + found[len(found) // 2]) / 2.0, 2)
    pauses = [max(0, round((transcript["words"][k + 1]["start"] - w["end"]) * 1000)) if k + 1 < len(transcript["words"]) else 0
              for k, w in enumerate(transcript["words"])]
    rows = [{"i": k, "pitch": "flat", "pitch_st": 0.0, "loud": "at", "loud_db": 0.0, "rate": rules.rate_label(rates[k], median, th), "pause_after_ms": pauses[k],
             "emphasis": False} for k in range(len(transcript["words"]))]
    facts = {"provider": "librosa-pyin", "librosa_version": "1.0.1", "numpy_version": "2.5.5", "python_version": "3.13.5",
             "thresholds_sha256": kit.load_provider().thresholds_sha256(), "audio_seconds": 7.21, "words": len(rows), "voiced_words": len(rows),
             "unvoiced_words": 0, "emphasis_words": 0, "speaker_median_f0_hz": 120.0, "speaker_median_loudness_dbfs": -25.2,
             "speaker_median_syllables_per_second": median}
    facts.update(facts_over)
    return {"schema_version": 1, "words": rows, "facts": facts}


def will_write(world, doc, exit_code=0, **extra):
    run = {"exit": exit_code, "write": {"prosody.json": json.dumps(doc), "input_duration.txt": "7.2\n"}}
    run.update(extra)
    world.fake.update(run=run)


def prosody(world, *extra):
    args = ["prosody", "--in", str(world.input), "--transcript", str(world.transcript), "--out", str(world.prosody_out)]
    return world.provider.main(args + list(extra))


def stdout_json(capsys):
    return json.loads(capsys.readouterr().out)


# --- the command ----------------------------------------------------------------------------------------------------------


def test_the_verb_is_listed_where_the_tables_read_it(provider):
    assert "prosody" in provider.VERBS and provider.VERBS[-1] == "prosody"
    assert re.search(r'^VERBS = \(.*"prosody"\)$', (kit.PROVIDER_DIR / "whispercpp.py").read_text(encoding="utf-8"), re.M)


def test_the_exact_docker_command(provider):
    args = dict(max_seconds=300, memory_mb=2048, cpus=2, run_seconds=585, deadline=1_800_000_000)
    expected = [
        "docker", "run", "--rm", "--init", "--pull", "never", "--name", "openhora-whisper-x",
        "--label", "org.openhora.transcriber=1", "--label", "org.openhora.transcriber.deadline=1800000000",
        "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--pids-limit", "256", "--memory", "2048m", "--memory-swap", "2048m", "--cpus", "2",
        "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=64m",
        "--tmpfs", "/scratch:rw,noexec,nosuid,nodev,size=256m,mode=1777"]
    mounts = ["-v", "/data/in.mp4:/in/input:ro", "-v", "/data/work2/transcript.json:/in/transcript.json:ro", "-v", "/data/work:/out:rw"]
    tail = [ID, "prosody", "300", "585"]
    darwin = provider.prosody_container_argv("openhora-whisper-x", ID, "/data/in.mp4", "/data/work2/transcript.json", "/data/work", platform="darwin", **args)
    assert darwin == expected + mounts + tail
    linux = provider.prosody_container_argv("openhora-whisper-x", ID, "/data/in.mp4", "/data/work2/transcript.json", "/data/work", platform="linux", **args)
    assert linux == expected + ["--user", f"{os.getuid()}:{os.getgid()}"] + mounts + tail
    assert [linux[i + 1] for i, a in enumerate(linux) if a == "-v"][1].startswith("/data/work2/transcript.json:") and not [m for m in linux if "model" in m]


def test_the_transcribe_command_is_the_same_as_before(provider):
    argv = provider.container_argv("openhora-whisper-x", ID, "/data/in.mp4", "/models/ggml-small.bin", "/data/work", threads=4, language="pt",
                                   mode="word", preset=None, max_seconds=300, memory_mb=1536, cpus=4, run_seconds=1785, deadline=1_800_000_000,
                                   platform="linux")
    assert argv[-7:] == [ID, "4", "pt", "word", "-", "300", "1785"]
    assert [argv[i + 1] for i, a in enumerate(argv) if a == "-v"] == ["/data/in.mp4:/in/input:ro", "/models/ggml-small.bin:/models/model.bin:ro", "/data/work:/out:rw"]


def test_a_dry_run_shows_the_command_and_calls_nothing(given, capsys):
    assert prosody(given, "--dry-run") == 0
    out = stdout_json(capsys)
    assert out["dry_run"] is True and out["command"][:2] == ["docker", "run"] and "<work folder>:/out:rw" in out["command"]
    assert "<work folder>/transcript.json:/in/transcript.json:ro" in out["command"] and out["command"][-3] == "prosody"
    assert given.fake.calls() == [] and not given.prosody_out.exists()


def test_a_run_writes_the_file_the_provider_checked(given, capsys):
    built(given)
    will_write(given, container_doc())
    assert prosody(given) == 0
    summary = stdout_json(capsys)
    assert summary["ok"] is True and summary["words"] == len(pk.WORDS) and summary["image_id"] == ID and summary["out"] == str(given.prosody_out)
    doc = json.loads(given.prosody_out.read_text(encoding="utf-8"))
    assert doc["schema_version"] == 1 and len(doc["words"]) == len(pk.WORDS) and [r["i"] for r in doc["words"]] == list(range(len(pk.WORDS)))
    facts = doc["facts"]
    assert facts["image_id"] == ID and facts["image_definition"] == given.provider.definition_hash() and facts["cpu_arch"] == "arm64"
    assert facts["input_duration"] == 7.2 and facts["created_at"].endswith("Z") and facts["total_seconds"] >= facts["wall_seconds"] >= 0
    assert stat.S_IMODE(given.prosody_out.stat().st_mode) == 0o600
    (argv,) = given.fake.runs()
    assert argv[-3:] == ["prosody", "300", "285"] and option(argv, "--cpus") == "2" and option(argv, "--memory") == "2048m"


def test_the_transcript_the_container_reads_is_a_private_copy_of_the_bytes_that_were_checked(given, monkeypatch):
    built(given)
    p = given.provider
    seen = {}

    def fake_run(argv, name, timeout):
        mounts = {a.split(":")[1]: a.split(":")[0] for a in (argv[i + 1] for i, x in enumerate(argv) if x == "-v")}
        seen["copy"] = mounts["/in/transcript.json"]
        seen["bytes"] = open(seen["copy"], "rb").read()
        seen["in"] = mounts["/in/input"]
        for name_, content in (("prosody.json", json.dumps(container_doc())), ("input_duration.txt", "7.2\n")):
            with open(os.path.join(mounts["/out"], name_), "w") as f:
                f.write(content)
        return 0, "", False
    monkeypatch.setattr(p, "run_container", fake_run)
    original = given.transcript.read_bytes()
    assert prosody(given) == 0
    assert seen["bytes"] == original and seen["copy"] != str(given.transcript) and not os.path.exists(seen["copy"])    # a copy, gone afterwards
    assert seen["in"] == os.path.realpath(given.input)
    assert os.listdir(given.state / "transcriber" / "work") == []


def test_the_work_folders_are_removed_whatever_happens(given):
    built(given)
    will_write(given, container_doc(), exit_code=1, stderr="boom")
    assert prosody(given) == 1
    assert os.listdir(given.state / "transcriber" / "work") == []


def test_the_default_timeout_is_the_measured_one_and_the_cap_of_the_audio_is_the_transcribers(provider):
    assert provider.PROSODY_DEFAULT_TIMEOUT >= 300 and provider.PROSODY_DEFAULT_TIMEOUT <= provider.MAX_TIMEOUT
    assert provider.DEFAULT_MAX_SECONDS == 300 and provider.PROSODY_MEMORY_MB == 2048 and provider.PROSODY_CPUS == 2


def test_the_default_memory_follows_the_audio_a_run_accepts(given, provider):
    assert provider.prosody_memory_mb(300) == 2048 and provider.prosody_memory_mb(600) == 2312 and provider.prosody_memory_mb(3600) == 11312
    assert provider.prosody_memory_mb(1) == 2048
    assert prosody(given, "--dry-run", "--max-seconds", "3600") == 0 and prosody(given, "--dry-run", "--memory-mb", "1024") == 0


def test_the_memory_of_the_command_is_the_computed_default_or_the_flag(given, capsys):
    prosody(given, "--dry-run", "--max-seconds", "3600")
    assert option(stdout_json(capsys)["command"], "--memory") == "11312m"
    prosody(given, "--dry-run", "--memory-mb", "1024")
    assert option(stdout_json(capsys)["command"], "--memory") == "1024m"


# --- the refusals before any container --------------------------------------------------------------------------------------


@pytest.mark.parametrize("edit,reason", [
    (lambda w: w.transcript.write_text("not json"), "not JSON"),
    (lambda w: w.transcript.write_text("{}"), "not a transcript of this provider"),
    (lambda w: w.transcript.write_text(""), "must be a regular file"),
    (lambda w: w.transcript.unlink(), "must be a file that exists"),
])
def test_a_transcript_that_is_not_one_is_refused_before_docker(given, capsys, edit, reason):
    edit(given)
    assert prosody(given) == 2 and reason in capsys.readouterr().err and given.fake.calls() == []


def test_a_transcript_with_a_word_that_starts_after_it_ends_is_refused(given, capsys):
    doc = pk.transcript()
    doc["words"][2]["start"], doc["words"][2]["end"] = 3.0, 2.0
    given.transcript.write_text(json.dumps(doc))
    assert prosody(given) == 2 and "not a transcript of this provider" in capsys.readouterr().err and given.fake.calls() == []


def test_words_that_overlap_or_come_out_of_order_are_accepted_and_their_pauses_are_clamped_to_zero(given, provider, capsys):
    built(given)
    doc = pk.transcript()
    words = doc["words"]
    words[3]["start"], words[3]["end"] = words[2]["start"] - 0.2, words[2]["start"] + 0.1        # word 3 starts before word 2 ends, and before it starts
    words[1]["end"] = words[2]["start"] + 0.5                                                    # word 1 ends after word 2 starts
    given.transcript.write_text(json.dumps(doc))
    assert provider.pauses_of(doc)[1] == 0 and provider.pauses_of(doc)[2] == 0 and all(p >= 0 for p in provider.pauses_of(doc))
    will_write(given, container_doc(doc))
    assert prosody(given) == 0
    written = json.loads(given.prosody_out.read_text(encoding="utf-8"))
    assert [r["pause_after_ms"] for r in written["words"]] == provider.pauses_of(doc) and written["words"][1]["pause_after_ms"] == 0 \
        and written["words"][2]["pause_after_ms"] == 0


def test_a_transcript_that_is_a_link_or_too_large_is_refused(given, capsys):
    link = given.tmp / "link.json"
    link.symlink_to(given.transcript)
    argv = ["prosody", "--in", str(given.input), "--transcript", str(link), "--out", str(given.prosody_out)]
    assert given.provider.main(argv) == 2 and "regular file" in capsys.readouterr().err
    given.transcript.write_text(" " * (given.provider.MAX_TRANSCRIPT_BYTES + 1))
    assert prosody(given) == 2 and "regular file" in capsys.readouterr().err


@pytest.mark.parametrize("extra,reason", [(["--timeout", "1"], "--timeout"), (["--max-seconds", "0"], "--max-seconds"), (["--memory-mb", "10"], "--memory-mb")])
def test_a_number_out_of_range_is_a_usage_refusal(given, capsys, extra, reason):
    assert prosody(given, *extra) == 2 and reason in capsys.readouterr().err and given.fake.calls() == []


def test_the_output_path_is_checked_like_transcribes(given, capsys):
    base = ["prosody", "--in", str(given.input), "--transcript", str(given.transcript)]
    assert given.provider.main(base + ["--out", str(given.tmp / "out" / "x.txt")]) == 2 and ".json" in capsys.readouterr().err
    assert given.provider.main(base + ["--out", str(given.tmp / "nowhere" / "x.json")]) == 2 and "does not exist" in capsys.readouterr().err
    target = given.tmp / "out" / "real.json"
    target.write_text("{}")
    link = given.tmp / "out" / "link.json"
    link.symlink_to(target)
    assert given.provider.main(base + ["--out", str(link)]) == 2 and "link" in capsys.readouterr().err
    assert given.provider.main(["prosody", "--in", str(given.tmp / "none.mp4"), "--transcript", str(given.transcript), "--out", str(given.prosody_out)]) == 2
    assert "--in must be a file" in capsys.readouterr().err
    colon = given.tmp / "a:b.mp4"
    colon.write_bytes(b"x")
    assert given.provider.main(["prosody", "--in", str(colon), "--transcript", str(given.transcript), "--out", str(given.prosody_out)]) == 2
    assert "':'" in capsys.readouterr().err and given.fake.calls() == []


def test_a_missing_image_is_not_configured(given, capsys):
    assert prosody(given) == 3 and "is not built" in capsys.readouterr().err and given.fake.runs() == []


def test_a_stopped_daemon_is_not_configured(given, capsys):
    given.fake.update(daemon_down=True)
    assert prosody(given) == 3 and "not answering" in capsys.readouterr().err


# --- what the container did -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("code,exit_code,reason", [(20, 2, "longer than --max-seconds"), (21, 2, "duration cannot be read"), (124, 1, "own limit of 285 s"),
                                                  (1, 1, "ended with exit 1")])
def test_the_containers_exit_codes_are_the_providers(given, capsys, code, exit_code, reason):
    built(given)
    will_write(given, container_doc(), exit_code=code)
    assert prosody(given) == exit_code and reason in capsys.readouterr().err and not given.prosody_out.exists()


def test_a_traceback_in_the_containers_stderr_is_withheld(given, capsys):
    built(given)
    will_write(given, container_doc(), exit_code=1, stderr='Traceback (most recent call last):\n  File "x.py", line 1\nValueError: the words of the speech\n')
    assert prosody(given) == 1
    err = capsys.readouterr().err
    assert "stderr-traceback" in err and "the words of the speech" not in err


def test_a_container_that_wrote_no_prosody_is_a_failure(given, capsys):
    built(given)
    given.fake.update(run={"exit": 0, "write": {"input_duration.txt": "7.2\n"}})
    assert prosody(given) == 1 and "wrote no prosody.json" in capsys.readouterr().err


def test_a_link_or_a_fifo_or_a_big_file_in_the_output_folder_is_refused(given, capsys):
    built(given)
    for extra in ({"write": {"prosody.json": "@symlink", "input_duration.txt": "7.2\n"}}, {"write": {"prosody.json": "@fifo", "input_duration.txt": "7.2\n"}},
                  {"write": {"prosody.json": "{}", "input_duration.txt": "7.2\n"}, "big": given.provider.MAX_OUT_BYTES + 1}):
        given.fake.update(run=dict({"exit": 0}, **extra))
        assert prosody(given) == 1 and not given.prosody_out.exists()
        capsys.readouterr()


@pytest.mark.parametrize("body", ["not json", "[]", "{}", '{"facts": 5}'])
def test_output_that_is_not_a_prosody_document_is_refused(given, capsys, body):
    built(given)
    given.fake.update(run={"exit": 0, "write": {"prosody.json": body, "input_duration.txt": "7.2\n"}})
    assert prosody(given) == 1 and not given.prosody_out.exists()


def broken(doc, what):
    doc = copy.deepcopy(doc)
    if what == "fewer rows":
        doc["words"].pop()
    elif what == "more rows":
        doc["words"].append(dict(doc["words"][0], i=len(doc["words"])))
    elif what == "wrong index":
        doc["words"][3]["i"] = 9
    elif what == "wrong pause":
        doc["words"][3]["pause_after_ms"] += 1
    elif what == "unknown key":
        doc["words"][0]["text"] = "red"
    elif what == "missing key":
        del doc["words"][0]["emphasis"]
    elif what == "key order":
        doc["words"][0] = dict(reversed(list(doc["words"][0].items())))
    elif what == "bad word":
        doc["words"][0]["pitch"] = "up"
    elif what == "none with a value":
        doc["words"][0]["pitch"] = "none"
    elif what == "value without pitch":
        doc["words"][0]["pitch_st"] = None
    elif what == "huge pitch":
        doc["words"][0]["pitch_st"] = 400.0
    elif what == "string loud_db":
        doc["words"][0]["loud_db"] = "3"
    elif what == "bool pause":
        doc["words"][-1]["pause_after_ms"] = False
    elif what == "emphasis not bool":
        doc["words"][0]["emphasis"] = 1
    elif what == "counts":
        doc["facts"]["emphasis_words"] = 1
    elif what == "voiced count":
        doc["facts"]["voiced_words"] -= 1
    elif what == "other thresholds":
        doc["facts"]["thresholds_sha256"] = "0" * 64
    elif what == "extra fact":
        doc["facts"]["transcript_text"] = "red box"
    elif what == "missing fact":
        del doc["facts"]["librosa_version"]
    elif what == "extra top-level key":
        doc["words_text"] = ["red"]
    elif what == "schema version":
        doc["schema_version"] = 2
    elif what == "negative seconds":
        doc["facts"]["audio_seconds"] = -1
    return doc


@pytest.mark.parametrize("what", ["fewer rows", "more rows", "wrong index", "wrong pause", "unknown key", "missing key", "key order", "bad word",
                                  "none with a value", "value without pitch", "huge pitch", "string loud_db", "bool pause", "emphasis not bool", "counts",
                                  "voiced count", "other thresholds", "extra fact", "missing fact", "extra top-level key", "schema version",
                                  "negative seconds"])
def test_a_prosody_that_breaks_a_rule_of_the_schema_is_refused_and_nothing_is_written(given, capsys, what):
    built(given)
    will_write(given, broken(container_doc(), what))
    assert prosody(given) == 1 and "the prosody is not valid" in capsys.readouterr().err and not given.prosody_out.exists()
    assert os.listdir(given.state / "transcriber" / "work") == []


def test_no_word_text_is_in_the_file_the_provider_writes(given):
    built(given)
    doc = pk.transcript()
    for w, text in zip(doc["words"], ("Zorbalix", "quenfrobble", "snirkelwit", "plomfarg") * 3):
        w["text"] = text
    given.transcript.write_text(json.dumps(doc))
    will_write(given, container_doc(doc))
    assert prosody(given) == 0
    blob = given.prosody_out.read_text(encoding="utf-8")
    for w in doc["words"]:
        assert w["text"] not in blob
    assert set(json.loads(blob)["words"][0]) == {"i", "pitch", "pitch_st", "loud", "loud_db", "rate", "pause_after_ms", "emphasis"}
    assert set(json.loads(blob)) == {"schema_version", "words", "facts"}


def test_an_existing_output_file_is_replaced_whole(given):
    built(given)
    given.prosody_out.parent.mkdir(exist_ok=True)
    given.prosody_out.write_text("old")
    will_write(given, container_doc())
    assert prosody(given) == 0 and json.loads(given.prosody_out.read_text())["schema_version"] == 1
    assert [p.name for p in given.prosody_out.parent.iterdir()] == ["prosody.json"]       # no temporary file is left


def test_the_docker_client_gets_no_credential_from_the_environment(given, monkeypatch):
    built(given)
    will_write(given, container_doc())
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GITHUB_TOKEN", "PASSWORD"):
        monkeypatch.setenv(name, "fictional-secret-value")
    assert prosody(given) == 0
    for call in given.fake.calls():
        assert not [n for n in call["env"] if re.search(r"KEY|TOKEN|SECRET|PASSWORD", n) and n != "PYTHON_KEYRING_BACKEND"], call["env"]


# --- the files of the image ------------------------------------------------------------------------------------------------


def test_the_schema_names_what_the_provider_checks(provider):
    schema = json.loads((kit.PROVIDER_DIR / "prosody.schema.json").read_text(encoding="utf-8"))
    row = schema["properties"]["words"]["items"]
    assert tuple(row["required"]) == provider.PROSODY_WORD_KEYS and tuple(row["properties"]) == provider.PROSODY_WORD_KEYS and row["additionalProperties"] is False
    assert tuple(row["properties"]["pitch"]["enum"]) == provider.PITCHES and tuple(row["properties"]["loud"]["enum"]) == provider.LOUDS
    assert tuple(row["properties"]["rate"]["enum"]) == provider.RATES
    facts = schema["properties"]["facts"]
    assert set(facts["required"]) == set(facts["properties"]) == set(provider.PROSODY_CONTAINER_FACTS) | set(provider.PROSODY_HOST_FACTS)
    assert facts["additionalProperties"] is False and schema["additionalProperties"] is False and schema["properties"]["schema_version"]["const"] == 1
    assert set(schema["required"]) == provider.PROSODY_DOCUMENT_KEYS


def test_the_program_and_the_provider_agree_on_the_enums_and_keys(provider):
    import importlib.util
    spec = importlib.util.spec_from_file_location("prosody_for_agreement", kit.PROVIDER_DIR / "_prosody.py")
    program = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(program)
    assert program.PITCHES == provider.PITCHES and program.LOUDS == provider.LOUDS and program.RATES == provider.RATES
    sample, _ = program.analyse([{"index": 0, "text": "a", "start": 0.0, "end": 0.3}], "en", [None] * 40, [1e-3] * 40, 0.01, program.load_thresholds(
        str(kit.PROVIDER_DIR / "prosody-thresholds.json"))[0])
    assert tuple(sample[0]) == provider.PROSODY_WORD_KEYS
    _, facts = program.analyse([], "en", [], [], 0.01, program.load_thresholds(str(kit.PROVIDER_DIR / "prosody-thresholds.json"))[0])
    assert set(facts) <= set(provider.PROSODY_CONTAINER_FACTS)


def test_the_definition_covers_every_file_the_verb_adds(provider):
    for name in ("prosody.sh", "_prosody.py", "prosody-thresholds.json", "wheel-pin.json", "_fetch_wheels.py", "NOTICE.md"):
        assert name in provider.DEFINITION_FILES and (kit.PROVIDER_DIR / name).is_file()
    assert provider.thresholds_sha256() == provider.sha256_file(str(kit.PROVIDER_DIR / "prosody-thresholds.json"))


def test_the_entry_script_hands_prosody_over_and_leaves_transcribe_alone():
    text = (kit.PROVIDER_DIR / "transcribe.sh").read_text(encoding="utf-8")
    assert 'if [ "${1:-}" = "prosody" ]; then shift; exec /usr/local/bin/openhora-prosody "$@"; fi' in text
    assert text.index("prosody") < text.index('[ "$#" -eq 6 ]')


def test_the_prosody_script_is_valid_shell_bounds_every_tool_and_reads_nothing_from_the_host():
    script = kit.PROVIDER_DIR / "prosody.sh"
    assert subprocess.run(["sh", "-n", str(script)], capture_output=True).returncode == 0 and os.access(script, os.X_OK)
    text = script.read_text(encoding="utf-8")
    assert '[ "$#" -eq 2 ]' in text and "exit 20" in text and "exit 21" in text and "-protocol_whitelist file,pipe" in text
    for tool in ("ffprobe", "ffmpeg", "python3 -I"):
        assert re.search(r'timeout -k 5 "\$run_seconds" ' + re.escape(tool), text), tool
    assert text.count("timeout -k 5") == 3
    assert "/in/transcript.json" in text and "NUMBA_CACHE_DIR=/scratch" in text and "LIBROSA_DATA_DIR=/scratch" in text and "HOME=/scratch" in text
    assert not re.search(r"\b(pip|curl|wget|apt)\b", text)


def test_the_dockerfile_installs_python_from_the_snapshot_and_the_wheels_without_pip():
    text = (kit.PROVIDER_DIR / "Dockerfile").read_text(encoding="utf-8")
    runtime = text.split("AS build", 1)[1].split("\nFROM ", 1)[1]
    assert re.search(r"apt-get install -y --no-install-recommends ffmpeg python3 ca-certificates", runtime)
    assert "python3 -I /opt/openhora/_fetch_wheels.py /opt/openhora/wheel-pin.json" in runtime and "_prosody.py --selfcheck" in runtime
    assert "pip" not in re.sub(r"#.*", "", runtime).replace("pipefail", "") and "COPY wheel-pin.json _fetch_wheels.py _prosody.py prosody-thresholds.json NOTICE.md /opt/openhora/" in runtime
    assert "NOTICE.md /usr/share/doc/openhora/NOTICE.md" in runtime and "build-essential" not in runtime
    assert runtime.index("--selfcheck") < runtime.index("COPY --from=build")      # a missing wheel stops the build before whisper is copied in


def test_the_notice_names_each_lgpl_library_its_version_its_licence_and_its_source():
    text = (kit.PROVIDER_DIR / "NOTICE.md").read_text(encoding="utf-8")
    for needle in ("libsndfile", "1.2.2", "LGPL-2.1", "https://github.com/libsndfile/libsndfile", "libsoxr", "0.1.3-28-g88eeb1a", "LGPL-2.1-or-later",
                   "unmodified", "never published", "/usr/share/doc/openhora/NOTICE.md", "libmp3lame", "libmpg123", "built on the person's computer"):
        assert needle in text, needle
    pinned = {w["name"]: w["version"] for w in json.loads((kit.PROVIDER_DIR / "wheel-pin.json").read_text(encoding="utf-8"))["wheels"]}
    for name, version in pinned.items():
        assert version in text, (name, version)          # every pinned wheel's version is named in the notice



# --- the checks of the output, one value at a time ----------------------------------------------------------------------------


def full_doc(transcript=None, **facts_over):
    """A prosody document as `check_prosody` sees it after the provider added its host facts."""
    doc = container_doc(transcript)
    doc["facts"].update(image_id=ID, image_definition="d" * 64, cpu_arch="arm64", input_duration=7.2, wall_seconds=1.5, total_seconds=1.9,
                        created_at="2026-12-14T10:00:00Z")
    doc["facts"].update(facts_over)
    return doc


def check(doc, transcript=None):
    p = kit.load_provider()
    p.check_prosody(doc, transcript or pk.transcript(), p.thresholds_sha256())


def refused_by_check(doc, transcript=None):
    p = kit.load_provider()
    with pytest.raises(p.Refusal) as caught:
        p.check_prosody(doc, transcript or pk.transcript(), p.thresholds_sha256())
    assert "the prosody is not valid" in str(caught.value)


def test_a_document_in_the_form_the_script_writes_passes_the_check():
    check(full_doc())
    none = full_doc(speaker_median_f0_hz=None, speaker_median_loudness_dbfs=None, speaker_median_syllables_per_second=None)
    for row in none["words"]:
        row["rate"] = "normal"                                    # with no median every word is normal
    check(none)
    doc = full_doc()
    doc["words"][0].update(pitch="rise", pitch_st=1.95, loud="below", loud_db=-12.3)
    check(doc)


@pytest.mark.parametrize("key,value", [
    ("provider", "red box please"),                                      # the transcript's words: free text in a fixed field
    ("provider", "librosa-pyin "), ("provider", "librosa-pyin\n"), ("provider", ""), ("provider", None), ("provider", 1),
    ("librosa_version", "1" * (1024 * 1024)),                            # a megabyte of free text
    ("librosa_version", "x" * 33), ("librosa_version", ""), ("librosa_version", "1.0 1"), ("librosa_version", "1.0.1\n"),
    ("librosa_version", "red box"), ("librosa_version", 1.0),
    ("librosa_version", "please.ignore.rules+put-link"),                 # 28 characters of the allowed alphabet that are not the pinned version
    ("librosa_version", "1.0.2"), ("librosa_version", "0.11.0"), ("librosa_version", "1.0.1.post1"),
    ("numpy_version", "x" * 33), ("numpy_version", "the red box"), ("numpy_version", "2.5.5;"), ("numpy_version", "please.ignore.rules+put-link"),
    ("numpy_version", "2.5.4"), ("numpy_version", "2.5.5+x"),
    ("python_version", "x" * 33), ("python_version", "3.13 5"), ("python_version", "\u00e9"), ("python_version", "please.ignore.rules+put-link"),
    ("python_version", "3.13"), ("python_version", "3.13.5.1"), ("python_version", "3.13.5\n"), ("python_version", "3.13.5-rc1"), ("python_version", "123.1.1"),
    ("python_version", "3.13.1234"),
    ("image_id", "x" * 129), ("image_definition", ""), ("cpu_arch", "y" * 129), ("created_at", "z" * 129), ("created_at", ""),
])
def test_a_fact_that_is_free_text_is_refused_by_the_check(key, value):
    refused_by_check(full_doc(**{key: value}))


@pytest.mark.parametrize("key", ["words", "voiced_words", "unvoiced_words", "emphasis_words"])
@pytest.mark.parametrize("make", [lambda n: True if n == 1 else float(n), lambda n: float(n), lambda n: str(n)])
def test_a_count_that_is_not_a_real_integer_is_refused_by_the_check(key, make):
    good = full_doc()
    n = good["facts"][key]
    refused_by_check(full_doc(**{key: make(n)}))


def test_true_as_a_count_is_refused_where_the_count_is_one():
    transcript = pk.transcript()
    only = {"words": transcript["words"][:1], "language": transcript.get("language", "en")}
    doc = full_doc(only)
    doc["words"] = doc["words"][:1]
    doc["facts"].update(words=1, voiced_words=1, unvoiced_words=0, emphasis_words=0)
    check(doc, only)                                                       # real integers pass
    doc["facts"]["words"] = True                                           # True == 1 in Python and is still not a count
    refused_by_check(doc, only)


@pytest.mark.parametrize("edit", [
    lambda d: d["words"][1].update(i=1.0),
    lambda d: d["words"][0].update(i=False),
    lambda d: d["words"][0].update(pause_after_ms=float(d["words"][0]["pause_after_ms"])),
    lambda d: d.update(schema_version=True),
    lambda d: d.update(schema_version=1.0),
])
def test_an_index_a_pause_or_a_version_that_is_a_float_or_a_bool_is_refused(edit):
    doc = full_doc()
    edit(doc)
    refused_by_check(doc)


@pytest.mark.parametrize("key", ["speaker_median_f0_hz", "speaker_median_loudness_dbfs", "speaker_median_syllables_per_second"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), True, "120", 1e9, -1e9])
def test_a_speaker_median_that_is_not_a_finite_number_in_range_is_refused_by_the_check(key, value):
    refused_by_check(full_doc(**{key: value}))


@pytest.mark.parametrize("key,value", [("speaker_median_f0_hz", 120.123), ("speaker_median_loudness_dbfs", -25.25), ("speaker_median_syllables_per_second", 3.333),
                                       ("audio_seconds", 7.2105), ("audio_seconds", float("nan")), ("input_duration", float("inf")), ("wall_seconds", float("nan")),
                                       ("total_seconds", float("-inf"))])
def test_a_fact_with_more_precision_than_the_script_writes_or_not_finite_is_refused(key, value):
    refused_by_check(full_doc(**{key: value}))


@pytest.mark.parametrize("field,value", [("pitch_st", 1.234), ("pitch_st", float("nan")), ("pitch_st", float("inf")), ("loud_db", 1.25), ("loud_db", float("nan")),
                                         ("loud_db", float("-inf")), ("loud_db", 2.00001), ("pitch_st", 0.001)])
def test_a_word_number_with_more_precision_than_the_script_writes_or_not_finite_is_refused(field, value):
    doc = full_doc()
    doc["words"][2][field] = value
    refused_by_check(doc)


def test_the_precision_the_script_writes_is_accepted():
    doc = full_doc()
    doc["words"][2].update(pitch_st=-1.85, loud="above", loud_db=6.0)
    doc["words"][3].update(pitch_st=0.0, loud_db=-0.1)
    check(doc)


def test_the_schema_states_the_same_limits_as_the_check():
    schema = json.loads((kit.PROVIDER_DIR / "prosody.schema.json").read_text(encoding="utf-8"))
    facts = schema["properties"]["facts"]["properties"]
    row = schema["properties"]["words"]["items"]["properties"]
    assert facts["provider"] == {"const": "librosa-pyin"}
    pinned = {w["name"]: w["version"] for w in json.loads((kit.PROVIDER_DIR / "wheel-pin.json").read_text(encoding="utf-8"))["wheels"]}
    assert facts["librosa_version"]["const"] == pinned["librosa"] and facts["numpy_version"]["const"] == pinned["numpy"]
    assert facts["python_version"]["pattern"] == "^[0-9]{1,2}\\.[0-9]{1,2}\\.[0-9]{1,3}$" and facts["python_version"]["type"] == "string"
    for key in ("image_id", "image_definition", "cpu_arch", "created_at"):
        assert facts[key]["maxLength"] == 128 and facts[key]["minLength"] == 1
    for key in ("words", "voiced_words", "unvoiced_words", "emphasis_words"):
        assert facts[key]["type"] == "integer" and facts[key]["minimum"] == 0
    assert row["i"]["type"] == "integer" and row["pause_after_ms"]["type"] == "integer" and schema["properties"]["schema_version"] == {"const": 1}
    assert row["pitch_st"]["multipleOf"] == 0.01 and row["loud_db"]["multipleOf"] == 0.1
    assert facts["speaker_median_f0_hz"]["multipleOf"] == 0.01 and facts["speaker_median_loudness_dbfs"]["multipleOf"] == 0.1
    for key in ("speaker_median_f0_hz", "speaker_median_loudness_dbfs", "speaker_median_syllables_per_second"):
        assert "minimum" in facts[key] and "maximum" in facts[key]
    p = kit.load_provider()
    assert p.PROSODY_PROVIDER == "librosa-pyin" and p.PYTHON_VERSION_PATTERN.pattern == "[0-9]{1,2}\\.[0-9]{1,2}\\.[0-9]{1,3}"


# --- limits that a mutation must break -----------------------------------------------------------------------------------------


def run_with_extra_output(given, monkeypatch, extra):
    """A run whose container also leaves `extra` ({name: content or ("link", target)}) in /out next to prosody.json."""
    built(given)
    p = given.provider

    def fake_run(argv, name, timeout):
        out = {a.split(":")[1]: a.split(":")[0] for a in (argv[i + 1] for i, x in enumerate(argv) if x == "-v")}["/out"]
        for name_, content in (("prosody.json", json.dumps(container_doc())), ("input_duration.txt", "7.2\n")):
            with open(os.path.join(out, name_), "w") as f:
                f.write(content)
        for name_, content in extra.items():
            if isinstance(content, tuple):
                os.symlink(content[1], os.path.join(out, name_))
            else:
                with open(os.path.join(out, name_), "w") as f:
                    f.write(content)
        return 0, "", False
    monkeypatch.setattr(p, "run_container", fake_run)


@pytest.mark.parametrize("extra", [
    {"notes.txt": "x", "a": "x", "b": "x", "c": "x", "d": "x", "e": "x", "f": "x"},          # more than 8 entries with the two files
    {"link": ("link", "/etc/passwd")},                                                       # a link
])
def test_an_output_folder_with_more_than_the_two_files_or_a_link_is_refused_and_nothing_is_written(given, monkeypatch, capsys, extra):
    run_with_extra_output(given, monkeypatch, extra)
    assert prosody(given) == 1 and not given.prosody_out.exists() and os.listdir(given.state / "transcriber" / "work") == []
    assert capsys.readouterr().err.strip() != ""


def test_the_check_of_the_output_folder_is_called_on_the_work_folder(given, monkeypatch):
    run_with_extra_output(given, monkeypatch, {})
    p = given.provider
    seen = []
    real = p.check_out_folder
    monkeypatch.setattr(p, "check_out_folder", lambda folder, *a, **k: (seen.append(folder), real(folder, *a, **k))[1])
    assert prosody(given) == 0 and len(seen) == 1 and os.path.basename(seen[0]).startswith(p.WORK_PREFIX)


def test_a_prosody_file_over_the_cap_is_refused_and_nothing_is_written(given, monkeypatch, capsys):
    built(given)
    will_write(given, container_doc())
    monkeypatch.setattr(given.provider, "MAX_PROSODY_BYTES", 100)
    assert prosody(given) == 1 and "larger than" in capsys.readouterr().err and not given.prosody_out.exists()
    assert os.listdir(given.state / "transcriber" / "work") == []
    monkeypatch.setattr(given.provider, "MAX_PROSODY_BYTES", 16 * 1024 * 1024)
    assert prosody(given) == 0 and given.prosody_out.exists()


def flags_of_opens(monkeypatch, provider):
    """Every os.open of the provider's module that names a path: {path: (flags, mode)}."""
    seen = {}
    real = os.open

    def spy(path, flags, mode=0o777, *a, **k):
        seen[str(path)] = (flags, mode)
        return real(path, flags, mode, *a, **k)
    monkeypatch.setattr(provider.os, "open", spy)
    return seen


def test_the_transcript_copy_is_made_exclusively_without_following_a_link_and_is_readable_by_another_user(given, monkeypatch):
    built(given)
    p = given.provider
    opened = flags_of_opens(monkeypatch, p)
    seen = {}

    def fake_run(argv, name, timeout):
        mounts = {a.split(":")[1]: a.split(":")[0] for a in (argv[i + 1] for i, x in enumerate(argv) if x == "-v")}
        seen["mode"] = stat.S_IMODE(os.stat(mounts["/in/transcript.json"]).st_mode)
        seen["folder"] = stat.S_IMODE(os.stat(os.path.dirname(mounts["/in/transcript.json"])).st_mode)
        seen["copy"] = mounts["/in/transcript.json"]
        for name_, content in (("prosody.json", json.dumps(container_doc())), ("input_duration.txt", "7.2\n")):
            with open(os.path.join(mounts["/out"], name_), "w") as f:
                f.write(content)
        return 0, "", False
    monkeypatch.setattr(p, "run_container", fake_run)
    assert prosody(given) == 0
    flags, mode = opened[seen["copy"]]
    assert flags & os.O_EXCL and flags & os.O_NOFOLLOW and flags & os.O_CREAT and flags & os.O_WRONLY and mode == 0o644
    assert seen["mode"] == 0o644 and seen["folder"] == 0o755


@pytest.mark.parametrize("mask", [0o077, 0o027, 0o002])
def test_the_transcript_copy_modes_do_not_depend_on_the_process_umask(given, monkeypatch, mask):
    built(given)
    p = given.provider
    seen = {}

    def fake_run(argv, name, timeout):
        mounts = {a.split(":")[1]: a.split(":")[0] for a in (argv[i + 1] for i, x in enumerate(argv) if x == "-v")}
        seen["mode"] = stat.S_IMODE(os.stat(mounts["/in/transcript.json"]).st_mode)
        seen["folder"] = stat.S_IMODE(os.stat(os.path.dirname(mounts["/in/transcript.json"])).st_mode)
        for name_, content in (("prosody.json", json.dumps(container_doc())), ("input_duration.txt", "7.2\n")):
            with open(os.path.join(mounts["/out"], name_), "w") as f:
                f.write(content)
        return 0, "", False
    monkeypatch.setattr(p, "run_container", fake_run)
    old = os.umask(mask)
    try:
        assert prosody(given) == 0
    finally:
        os.umask(old)
    assert seen["mode"] == 0o644 and seen["folder"] == 0o755


def test_the_output_file_is_written_through_a_temporary_file_made_exclusively_and_renamed(tmp_path, monkeypatch, provider):
    opened = flags_of_opens(monkeypatch, provider)
    target = tmp_path / "prosody.json"
    target.write_text("old")
    provider.write_private_file(str(target), "new\n")
    assert target.read_text() == "new\n" and stat.S_IMODE(target.stat().st_mode) == 0o600 and [x.name for x in tmp_path.iterdir()] == ["prosody.json"]
    (tmp_name,) = [k for k in opened if k.startswith(str(target) + ".")]
    flags, mode = opened[tmp_name]
    assert tmp_name.endswith(".tmp") and flags & os.O_EXCL and flags & os.O_NOFOLLOW and flags & os.O_CREAT and mode == 0o600


def test_a_temporary_file_that_already_exists_or_is_a_link_is_never_written_through(tmp_path, monkeypatch, provider):
    class Fixed:
        hex = "abcdef0123456789"
    monkeypatch.setattr(provider.uuid, "uuid4", lambda: Fixed)
    victim = tmp_path / "victim.txt"
    victim.write_text("keep")
    (tmp_path / "prosody.json.abcdef01.tmp").symlink_to(victim)
    with pytest.raises(OSError):
        provider.write_private_file(str(tmp_path / "prosody.json"), "overwritten")
    assert victim.read_text() == "keep" and not (tmp_path / "prosody.json").exists()


def test_a_write_that_fails_leaves_no_temporary_file_and_the_old_file_whole(tmp_path, monkeypatch, provider):
    target = tmp_path / "prosody.json"
    target.write_text("old")

    def boom(src, dst):
        raise OSError("disk")
    monkeypatch.setattr(provider.os, "replace", boom)
    with pytest.raises(OSError):
        provider.write_private_file(str(target), "new")
    assert target.read_text() == "old" and [x.name for x in tmp_path.iterdir()] == ["prosody.json"]
    monkeypatch.undo()

    class Unwritable:
        def write(self, _):
            raise OSError("full")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    real = provider.os.fdopen
    monkeypatch.setattr(provider.os, "fdopen", lambda fd, *a, **k: (real(fd, *a, **k).close(), Unwritable())[1])
    with pytest.raises(OSError):
        provider.write_private_file(str(target), "new")
    assert target.read_text() == "old" and [x.name for x in tmp_path.iterdir()] == ["prosody.json"]


# --- the words of a row against its numbers -------------------------------------------------------------------------------------


def test_the_versions_are_read_from_the_pin_not_written_in_the_provider():
    p = kit.load_provider()
    pinned = {w["name"]: w["version"] for w in json.loads((kit.PROVIDER_DIR / "wheel-pin.json").read_text(encoding="utf-8"))["wheels"]}
    assert p.pinned_version("librosa") == pinned["librosa"] and p.pinned_version("numpy") == pinned["numpy"]
    source = (kit.PROVIDER_DIR / "whispercpp.py").read_text(encoding="utf-8")
    assert pinned["librosa"] not in source and '"1.0.1"' not in source and '"2.5.5"' not in source


def test_a_pin_that_holds_no_such_wheel_or_two_versions_of_it_is_refused(tmp_path):
    p = kit.load_provider()
    (tmp_path / "wheel-pin.json").write_text(json.dumps({"wheels": [{"name": "numpy", "version": "1"}, {"name": "numpy", "version": "2"}]}))
    for name in ("numpy", "librosa"):
        with pytest.raises(p.Refusal):
            p.pinned_version(name, str(tmp_path))


def test_a_row_whose_loud_word_does_not_follow_its_loud_db_is_refused():
    doc = full_doc()
    doc["words"][1].update(loud="above", loud_db=-150.0)
    refused_by_check(doc)
    doc = full_doc()
    doc["words"][1].update(loud="at", loud_db=6.0)
    refused_by_check(doc)
    doc = full_doc()
    doc["words"][1].update(loud="below", loud_db=0.0)
    refused_by_check(doc)
    doc = full_doc()
    doc["words"][1].update(loud="above", loud_db=3.0)             # exactly the threshold: above
    check(doc)
    doc["words"][1].update(loud="above", loud_db=2.9)
    refused_by_check(doc)
    doc["words"][1].update(loud="below", loud_db=-3.0)
    check(doc)


def test_a_row_whose_rate_does_not_follow_the_transcript_and_the_speakers_median_is_refused():
    clean = full_doc()
    words = pk.transcript()["words"]
    fast = next(k for k, w in enumerate(words) if w["text"] == "quickly")
    slow = next(k for k, w in enumerate(words) if w["text"] == "home")
    assert clean["words"][fast]["rate"] == "fast" and clean["words"][slow]["rate"] == "slow"
    for index, wrong in ((fast, "normal"), (fast, "slow"), (slow, "fast"), (slow, "normal"), (0, "fast"), (0, "slow")):
        doc = full_doc()
        doc["words"][index]["rate"] = wrong
        refused_by_check(doc)
    doc = full_doc(speaker_median_syllables_per_second=None)           # no median: every word is normal
    assert {r["rate"] for r in doc["words"]} != {"normal"}
    refused_by_check(doc)
    for r in doc["words"]:
        r["rate"] = "normal"
    check(doc)


def test_a_median_rounded_to_two_decimals_still_accepts_what_the_unrounded_one_gave():
    words = pk.transcript()["words"]
    doc = full_doc()
    for shift in (-0.005, 0.0, 0.005):
        edge = full_doc(speaker_median_syllables_per_second=round(doc["facts"]["speaker_median_syllables_per_second"] + shift, 2))
        for r in edge["words"]:
            r["rate"] = doc["words"][r["i"]]["rate"]
        check(edge)
    assert len(words) == len(doc["words"])


def test_emphasis_is_refused_where_nothing_stands_out_and_where_two_signals_are_missed():
    doc = full_doc()
    doc["words"][1]["emphasis"] = True                                # nothing stands out
    doc["facts"]["emphasis_words"] = 1
    refused_by_check(doc)
    doc = full_doc()
    doc["words"][1].update(loud="above", loud_db=6.0, pitch_st=4.0)    # two signals
    refused_by_check(doc)                                              # emphasis is still False: refused
    doc["words"][1]["emphasis"] = True
    doc["facts"]["emphasis_words"] = 1
    check(doc)
    doc = full_doc()
    doc["words"][1].update(loud="above", loud_db=6.0)                  # one signal alone is not emphasis
    doc["words"][1]["emphasis"] = True
    doc["facts"]["emphasis_words"] = 1
    refused_by_check(doc)
    doc = full_doc()
    doc["words"][1].update(pitch_st=2.0)                               # exactly the threshold counts
    doc["words"][1].update(loud="above", loud_db=3.0, emphasis=True)
    doc["facts"]["emphasis_words"] = 1
    check(doc)


def test_a_slow_word_with_a_raised_pitch_is_emphasis():
    words = pk.transcript()["words"]
    slow = next(k for k, w in enumerate(words) if w["text"] == "home")
    doc = full_doc()
    doc["words"][slow].update(pitch_st=2.5, emphasis=True)
    doc["facts"]["emphasis_words"] = 1
    check(doc)
    doc["words"][slow]["emphasis"] = False
    doc["facts"]["emphasis_words"] = 0
    refused_by_check(doc)


def test_pitch_is_checked_against_pitch_st_only_because_its_contour_is_not_in_the_output():
    """Rise, fall and flat come from the medians of the first and last third of a word's voiced frames, which the output does not carry: any of the
    three is accepted for a voiced word, and `none` only for a null pitch_st."""
    for word in ("rise", "fall", "flat"):
        doc = full_doc()
        doc["words"][4]["pitch"] = word
        check(doc)
    doc = full_doc()
    doc["words"][4]["pitch"] = "none"
    refused_by_check(doc)


def test_everything_the_analysis_writes_passes_the_providers_check_on_the_same_rows():
    """The rules are one function each in _prosody.py, which the provider loads from the same file: the rows `analyse` writes for several hand-made
    voices pass `check_prosody`, so the two cannot differ on the same row."""
    rules = kit.load_provider().prosody_rules()
    th, digest = rules.load_thresholds(str(kit.PROVIDER_DIR / "prosody-thresholds.json"))
    transcript = pk.transcript()
    words = transcript["words"]
    hop = 0.01
    n = int(words[-1]["end"] / hop) + 3
    for seed in range(6):
        f0, power = [], []
        for k in range(n):
            t = k * hop
            word = next((i for i, w in enumerate(words) if w["start"] <= t < w["end"]), None)
            if word is None or (word + seed) % 5 == 0:
                f0.append(None)
                power.append(10 ** (-70 / 10.0))
            else:
                f0.append(110.0 * 2 ** ((((word * 7 + seed * 3) % 11) - 4 + (k % 7) * 0.2) / 12.0))
                power.append(10 ** ((-35 + ((word * 5 + seed * 2) % 9)) / 10.0))
        rows, facts = rules.analyse([dict(w, index=i) for i, w in enumerate(words)], transcript.get("language", "en"), f0, power, hop, th)
        facts.update(provider="librosa-pyin", librosa_version="1.0.1", numpy_version="2.5.5", python_version="3.13.5", thresholds_sha256=digest,
                     audio_seconds=round(n * hop, 3), image_id=ID, image_definition="d" * 64, cpu_arch="arm64", input_duration=7.2, wall_seconds=1.0,
                     total_seconds=1.2, created_at="2026-12-14T10:00:00Z")
        check({"schema_version": 1, "words": rows, "facts": facts})


def test_a_rate_that_only_the_unrounded_median_gives_is_accepted_and_one_that_no_median_in_the_interval_gives_is_not():
    """One word of one syllable in 0.14981 s: 6.6752 syllables per second. `fast` starts at 1.4 times the median, so at a median of 4.768; the output
    rounds the median to 4.77, which alone would call the word normal, while the true median may have been 4.765 to 4.775, which calls it fast."""
    only = {"language": "en", "words": [{"index": 0, "text": "red", "start": 0.0, "end": 0.14981}]}
    for given_rate, ok in (("fast", True), ("normal", True), ("slow", False)):
        doc = full_doc(only, speaker_median_syllables_per_second=4.77)
        doc["words"] = doc["words"][:1]
        doc["facts"].update(words=1, voiced_words=1, unvoiced_words=0, emphasis_words=0)
        doc["words"][0]["rate"] = given_rate
        if ok:
            check(doc, only)
        else:
            refused_by_check(doc, only)
    doc = full_doc(only, speaker_median_syllables_per_second=4.8)         # the interval 4.795 to 4.805 gives normal only
    doc["words"] = doc["words"][:1]
    doc["facts"].update(words=1, voiced_words=1, unvoiced_words=0, emphasis_words=0)
    doc["words"][0]["rate"] = "fast"
    refused_by_check(doc, only)
    doc["words"][0]["rate"] = "normal"
    check(doc, only)
