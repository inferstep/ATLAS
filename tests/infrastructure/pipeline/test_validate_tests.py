"""The four rules of tests/validate_tests.py, each on a small test file with one planted fault.

A fault whose rule reads one line is split over two lines here. The check also reads this file, and it must not
find the planted text.
"""

from tests.validate_tests import validate_tests


def test_a_success_code_beside_an_error_code_is_found(tmp_path):
    (tmp_path / "test_planted.py").write_text(
        "def test_reply(reply):\n"
        "    assert reply.status_code in "
        "[200, 500]\n"
    )

    assert validate_tests(tmp_path) == [
        "test_planted.py:2 - Mixes 200 with error codes: assert reply.status_code in "
        "[200, 500]"
    ]


def test_an_assertion_that_is_always_true_is_found(tmp_path):
    (tmp_path / "test_planted.py").write_text("def test_nothing():\n    assert True  # later\n")

    assert validate_tests(tmp_path) == ["test_planted.py:2 - assert True: assert True  # later"]


def test_a_failed_state_that_counts_as_success_is_found(tmp_path):
    (tmp_path / "test_planted.py").write_text(
        "def test_job(job):\n"
        "    if job.status in "
        "['completed', 'failed']:\n"
        "        return\n"
    )

    assert validate_tests(tmp_path) == [
        "test_planted.py:2 - Accepts failed as success: if job.status in "
        "['completed', 'failed']:"
    ]


def test_a_swallowed_exception_is_found(tmp_path):
    (tmp_path / "test_planted.py").write_text(
        "def test_call(call):\n    try:\n        call()\n    except ValueError:\n        # not important\n        pass\n"
    )

    assert validate_tests(tmp_path) == ["test_planted.py:4 - Exception swallowed with pass"]


def test_a_clean_file_gives_no_message(tmp_path):
    (tmp_path / "test_clean.py").write_text(
        "def test_reply(reply, call):\n"
        "    assert reply.status_code in [200, 201]\n"
        "    assert reply.ok is True\n"
        "    if reply.status in ['completed', 'skipped']:\n"
        "        return\n"
        "    try:\n"
        "        call()\n"
        "    except ValueError:\n"
        "        reply.close()\n"
        "        raise\n"
        "    pass\n"
    )

    assert validate_tests(tmp_path) == []
