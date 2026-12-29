"""Tests of the browser kit of the page's end-to-end tests (runtime/tests/page_browser_kit.py) that need no browser: how it finds
Chromium, and what a machine without one does (skip, or fail when CI says the browser is required). Offline.

Run: .venv/bin/python -m pytest runtime/tests/test_page_browser_kit.py
"""
from __future__ import annotations

import stat

import pytest

import page_browser_kit as bk


@pytest.fixture
def no_browser(monkeypatch, tmp_path):
    monkeypatch.setenv("WB_E2E_CHROMIUM", str(tmp_path / "missing-chromium"))
    monkeypatch.delenv("WB_E2E_REQUIRED", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)


def test_a_named_browser_that_is_not_there_is_no_browser(no_browser):
    assert bk.chromium_path() is None


def test_a_named_executable_is_the_browser(monkeypatch, tmp_path):
    fake = tmp_path / "chromium"
    fake.write_text("#!/bin/sh\n")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("WB_E2E_CHROMIUM", str(fake))
    assert bk.chromium_path() == str(fake)


def test_a_machine_with_no_browser_skips_the_end_to_end_tests(no_browser):
    with pytest.raises(pytest.skip.Exception, match="WB_E2E_CHROMIUM"):
        bk.require_browser()


def test_ci_that_requires_the_browser_fails_instead_of_skipping(no_browser, monkeypatch):
    monkeypatch.setenv("WB_E2E_REQUIRED", "1")
    with pytest.raises(pytest.fail.Exception, match="WB_E2E_REQUIRED=1"):
        bk.require_browser()


def test_only_the_value_one_makes_the_browser_required(no_browser, monkeypatch):
    monkeypatch.setenv("WB_E2E_REQUIRED", "0")
    with pytest.raises(pytest.skip.Exception):
        bk.require_browser()


def test_a_run_of_github_actions_requires_the_browser_with_no_variable_set(no_browser, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    with pytest.raises(pytest.fail.Exception, match="GITHUB_ACTIONS"):
        bk.require_browser()
