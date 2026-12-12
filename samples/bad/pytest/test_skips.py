import unittest

import pytest


@pytest.mark.skip
def test_skip_mark() -> None:
    assert True


@pytest.mark.skipif(condition=True, reason="slow")
def test_skipif_mark() -> None:
    assert True


@pytest.mark.xfail
def test_xfail_mark() -> None:
    raise AssertionError


@pytest.mark.xfail
def test_xpass_mark() -> None:
    assert True


def test_skip_call() -> None:
    pytest.skip("not ready")


def test_xfail_call() -> None:
    pytest.xfail("not ready")


def test_importorskip_call() -> None:
    pytest.importorskip("not_a_real_module")


def test_unittest_skip() -> None:
    raise unittest.SkipTest


def test_runs() -> None:
    assert True
