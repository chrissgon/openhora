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
    """What the container writes as prosody.json: one steady row for each word of the transcript, and its own facts."""
    transcript = transcript or pk.transcript()
    pauses = [max(0, round((transcript["words"][k + 1]["start"] - w["end"]) * 1000)) if k + 1 < len(transcript["words"]) else 0
              for k, w in enumerate(transcript["words"])]
    rows = [{"i": k, "pitch": "flat", "pitch_st": 0.0, "loud": "at", "loud_db": 0.0, "rate": "normal", "pause_after_ms": pauses[k],
             "emphasis": False} for k in range(len(transcript["words"]))]
    facts = {"provider": "librosa-pyin", "librosa_version": "1.0.1", "numpy_version": "2.5.5", "python_version": "3.13.5",
             "thresholds_sha256": kit.load_provider().thresholds_sha256(), "audio_seconds": 7.21, "words": len(rows), "voiced_words": len(rows),
             "unvoiced_words": 0, "emphasis_words": 0, "speaker_median_f0_hz": 120.0, "speaker_median_loudness_dbfs": -25.2,
             "speaker_median_syllables_per_second": 3.33}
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
    argv = provider.prosody_container_argv("openhora-whisper-x", ID, "/data/in.mp4", "/data/work2/transcript.json", "/data/work", max_seconds=300,
                                           memory_mb=2048, cpus=2, run_seconds=585, deadline=1_800_000_000, platform="linux")
    mounts = [argv[i + 1] for i, a in enumerate(argv) if a == "-v"]
    assert mounts == ["/data/in.mp4:/in/input:ro", "/data/work2/transcript.json:/in/transcript.json:ro", "/data/work:/out:rw"]
    assert argv[-4:] == [ID, "prosody", "300", "585"] and option(argv, "--network") == "none" and "--read-only" in argv
    assert option(argv, "--memory") == option(argv, "--memory-swap") == "2048m" and option(argv, "--cpus") == "2"
    assert option(argv, "--cap-drop") == "ALL" and option(argv, "--security-opt") == "no-new-privileges" and option(argv, "--pull") == "never"
    for forbidden in ("-e", "--env", "--env-file", "--privileged", "--network=host", "-p", "--publish", "--volumes-from", "--device", "--cap-add"):
        assert forbidden not in argv
    assert not [m for m in mounts if "model" in m]                          # no model: nothing of whisper is mounted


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


def test_a_transcript_with_a_word_out_of_order_is_refused(given, capsys):
    doc = pk.transcript()
    doc["words"][2]["start"], doc["words"][2]["end"] = 3.0, 2.0
    given.transcript.write_text(json.dumps(doc))
    assert prosody(given) == 2 and "not a transcript of this provider" in capsys.readouterr().err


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
