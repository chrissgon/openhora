"""Tests of the effect kind `push` (runtime/effect_commit.py, CONS-3): the commit of files to a branch that a handler
hands to ops.execute_under_policy under a standing approval. The module answers five questions about a document and
has no gate-path function, since no skill's confirmation gate names this word. Offline; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_effect_commit.py
"""
from __future__ import annotations

import hashlib

import pytest

import standin_tree as st

effects = st.load("effects")
effect_commit = st.load("effect_commit")

DOC = {"policy": "published-posts", "kind": "push", "target": "example-owner/example-profile@main",
       "files": ["data/posts.json", "assets/posts/one.png"], "items": 2, "idempotency_key": "published-posts-2026-W42",
       "files_sha256": {"data/posts.json": "ab" * 32, "assets/posts/one.png": "cd" * 32}, "message_sha256": "ef" * 32,
       "payload_sha256": hashlib.sha256(('{"files":{"assets/posts/one.png":"' + "cd" * 32 + '","data/posts.json":"' + "ab" * 32
                                         + '"},"message":"' + "ef" * 32 + '"}').encode("ascii")).hexdigest(),
       "args": ["--repo", "example-owner/example-profile", "--branch", "main", "--message-file", "/work/message.txt",
                "--file", "data/posts.json=/work/target.json", "--file", "assets/posts/one.png=/work/one.png"]}
REPO, BRANCH, MESSAGE, POSTS, PICTURE = (DOC["args"][i:i + 2] for i in range(0, 10, 2))


def test_the_kind_runs_under_a_policy_with_the_code_provider_and_no_platform():
    assert effect_commit.POLICY is True
    assert effect_commit.PROVIDER_CLASS == "integration:vcs"
    assert effect_commit.policy_platform(DOC) is None


def test_the_effect_the_approval_is_checked_against_is_the_four_fields_of_the_document():
    assert effect_commit.policy_effect(DOC) == {"kind": "push", "target": "example-owner/example-profile@main",
                                                 "files": ["data/posts.json", "assets/posts/one.png"], "items": 2}


def test_the_argv_is_the_verb_and_the_documents_args_and_nothing_else():
    argv = effect_commit.policy_argv(DOC)
    assert argv == ["commit-files", *DOC["args"]]
    argv.append("--changed")
    assert DOC["args"][-1] == "assets/posts/one.png=/work/one.png"  # a copy: the document is not changed through it


def test_the_one_line_says_how_many_files_go_to_which_target():
    assert effect_commit.describe(DOC) == "commit 2 files to example-owner/example-profile@main"


def test_the_registry_loads_the_module_for_the_word_push_and_its_describe_serves_the_state_file_row():
    kind = effects.module_for("push")
    assert kind is effect_commit
    row = effects.approval_row({"scope": "standing", "payload_sha256": "cd" * 32, "approved_at": "2026-10-09T10:00:00Z",
                                "expires_at": None, "status": "executed"}, {**DOC, "effect": "push"})
    assert row[1] == "commit 2 files to example-owner/example-profile@main" and row[2] == "sha256:" + "cd" * 32


def test_the_module_has_no_gate_path_function_since_no_skill_gate_names_this_word():
    for name in ("parse", "verify", "execute", "document", "body", "prepare", "head", "refusal", "mismatch", "title",
                 "summary", "unconfigured"):
        assert not hasattr(effect_commit, name), name


@pytest.mark.parametrize("changes, words", [
    ({"args": [*REPO, *BRANCH, *MESSAGE, *POSTS]}, "files is not the list"),                       # a file named, not handed
    ({"files": ["data/posts.json"]}, "files is not the list"),                                     # a file handed, not named
    ({"files": [*DOC["files"], "data/posts.json"]}, "files is not the list"),                      # named twice
    ({"args": [*DOC["args"], "--file", "data/posts.json=/work/other.json"]}, "data/posts.json is given twice"),
    ({"files_sha256": {"data/posts.json": "ab" * 32}}, "no hash of assets/posts/one.png"),
    ({"files_sha256": {**DOC["files_sha256"], "data/more.json": "ab" * 32}}, "a hash of data/more.json, which is not"),
    ({"files_sha256": [["data/posts.json", "ab" * 32]]}, "files_sha256 is an object"),
    ({"files_sha256": {**DOC["files_sha256"], "data/posts.json": "AB" * 32}}, "the hash of data/posts.json is not 64"),
    ({"message_sha256": None}, "the hash of the message is not 64"),
    ({"payload_sha256": "ab" * 32}, "payload_sha256 is not the hash of"),
    ({"target": "example-owner/another@main"}, "the target of a commit is <repo>@<branch>"),
    ({"args": [*REPO, *BRANCH, *MESSAGE, *POSTS, "--file", "assets/posts/one.png=one.png"]}, "<absolute local path>"),
    ({"args": [*REPO, *BRANCH, "--message-file", "message.txt", *POSTS, *PICTURE]}, "--message-file is an absolute"),
    ({"args": [*REPO, *BRANCH, *POSTS, *PICTURE]}, "the arguments of a commit are"),               # no message
    ({"args": [*REPO, *BRANCH, *MESSAGE]}, "the arguments of a commit are"),                       # no file
    ({"args": [*DOC["args"], *REPO]}, "the arguments of a commit are"),                            # the repository twice
    ({"args": [*DOC["args"], "--file"]}, "the arguments of a commit are"),                         # a flag with no value
    ({"args": [*DOC["args"], "--mode", "data/posts.json=755"]}, "the arguments of a commit are"),  # another flag
    ({"args": [*REPO, *BRANCH, "--mode", MESSAGE[1], *POSTS, *PICTURE]}, "the arguments of a commit are"),  # in a flag's place
    ({"args": [*REPO, "--branch", "-main", *MESSAGE, *POSTS, *PICTURE],                            # a value that is a flag's
      "target": "example-owner/example-profile@-main"}, "the arguments of a commit are"),
    ({"args": [*REPO, "--branch", " ", *MESSAGE, *POSTS, *PICTURE],                                # a blank value
      "target": "example-owner/example-profile@ "}, "the arguments of a commit are"),
    ({"args": [*DOC["args"], *(w for n in range(49) for w in ("--file", f"data/{n}=/work/{n}"))]}, "at most 50 files"),
])
def test_a_document_that_does_not_name_and_hash_each_file_once_does_not_fit_the_kind(changes, words):
    with pytest.raises(effects.EffectError) as refused:
        effect_commit.policy_argv({**DOC, **changes})
    assert refused.value.kind == "usage" and words in refused.value.reason


def test_the_hash_of_the_whole_content_changes_with_a_path_a_file_or_the_message():
    files, about = DOC["files_sha256"], DOC["message_sha256"]
    assert effect_commit.content_sha256(dict(reversed(list(files.items()))), about) == DOC["payload_sha256"]  # not the order
    others = [({**files, "data/posts.json": "00" * 32}, about), ({"data/x.json": "ab" * 32, "assets/posts/one.png": "cd" * 32}, about),
              (files, "00" * 32)]
    assert len({DOC["payload_sha256"], *(effect_commit.content_sha256(*other) for other in others)}) == 4


def test_the_kinds_own_keys_are_two_and_a_kind_without_any_has_the_common_ones():
    assert effects.policy_keys(effect_commit) == (*effects.EFFECT_KEYS, "files_sha256", "message_sha256")
    assert effects.policy_keys(effects.module_for("publish")) == effects.EFFECT_KEYS


def test_the_judged_values_replace_a_flag_given_once_or_as_many_times_as_there_are_values():
    argv = ["verb", "--file", "a", "--file", "b", "--text", "c"]
    assert effects.with_copies(argv, {"--file": ["1", "2"], "--text": "3"}) == ["verb", "--file", "1", "--file", "2", "--text", "3"]
    assert argv[2] == "a" and effects.with_copies(argv, {}) == argv
    for copies in ({"--file": "1"}, {"--file": ["1"]}, {"--file": ["1", "2", "3"]}, {"--other": "1"}, {"--other": []}):
        with pytest.raises(effects.EffectError):
            effects.with_copies(argv, copies)
    with pytest.raises(effects.EffectError):
        effects.with_copies(["verb", "--text"], {"--text": "3"})
