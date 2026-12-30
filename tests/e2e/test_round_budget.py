"""scripts/eval/round_budget.py, on made-up records. The hours and the run counts of GF-1587 come from its real round."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "eval" / "round_budget.py"
sys.path.insert(0, str(SCRIPT.parent))

import round_budget


def write_block(folder, hours):
    folder.mkdir(parents=True)
    (folder / "requested-minutes").write_text("360\n")
    (folder / "start").write_text("1000000\n")
    (folder / "end").write_text(f"{1000000 + round(hours * 3600)}\n")


def write_rows(file, count, gpu_s=0):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"gpu_s": gpu_s}) + "\n")
    file.write_text(file.read_text() * count)


def write_limits(round_folder, planned_runs, cap_hours, shortest_block_minutes=45):
    round_folder.mkdir(exist_ok=True)
    (round_folder / "limits.json").write_text(json.dumps({
        "planned_runs": planned_runs, "cap_hours": cap_hours,
        "shortest_block_minutes": shortest_block_minutes, "seconds_per_run": 300}))


def run_script(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["round_budget.py", *map(str, arguments)])
    round_budget.main()


@pytest.fixture(autouse=True)
def temporary_folder(tmp_path, monkeypatch):
    """The folder of a test is itself in /tmp, so a folder in it takes the place of /tmp."""
    folder = tmp_path / "temporary"
    folder.mkdir()
    monkeypatch.setattr(round_budget, "TEMPORARY_FOLDER", folder)
    return folder


def test_check_refuses_the_round_that_fits_only_by_the_time_of_its_model_calls(tmp_path, monkeypatch):
    round_folder = tmp_path / "round"
    round_folder.mkdir()
    write_block(tmp_path / "earlier/bookings/b1", hours=72.46)
    write_rows(tmp_path / "earlier/bare/runs.jsonl", 831, gpu_s=61.98 * 3600 / 831)
    forecast_from_model_calls = 885 * (61.98 / 831) * 1.1
    assert forecast_from_model_calls < 75

    with pytest.raises(SystemExit, match=r"does not fit its cap: 885 runs .* = 84\.89 hours, and the cap is 75 hours"):
        run_script(monkeypatch, "check", round_folder, "--planned-runs", 885, "--cap-hours", 75,
                   "--shortest-block-minutes", 45, "--earlier-bookings", tmp_path / "earlier/bookings",
                   "--earlier-rows", tmp_path / "earlier/bare/runs.jsonl", "--needs", SCRIPT)

    assert not (round_folder / "limits.json").exists()


def test_next_gives_an_alert_after_the_second_block(tmp_path, monkeypatch, capsys):
    round_folder = tmp_path / "round"
    rows = round_folder / "bare/runs.jsonl"
    write_limits(round_folder, planned_runs=885, cap_hours=74)
    write_block(round_folder / "smoke-1/bookings/s1", hours=0.89)

    write_block(round_folder / "bookings/b1", hours=5.29)
    write_rows(rows, 72)
    run_script(monkeypatch, "next", round_folder, "--rows", rows)
    after_first_block = capsys.readouterr().out

    write_block(round_folder / "bookings/b2", hours=5.42)
    write_rows(rows, 132)
    run_script(monkeypatch, "next", round_folder, "--rows", rows)
    after_second_block = capsys.readouterr().out

    assert "runs=72 planned=885 used_hours=6.18 hours_left=67.82 projected_hours=71.89" in after_first_block
    assert "ALERT" not in after_first_block
    assert "runs=132 planned=885 used_hours=11.60 hours_left=62.40 projected_hours=78.81 ALERT" in after_second_block
    assert (round_folder / "budget.log").read_text() == after_first_block + after_second_block


def test_the_loop_stops_after_one_block_with_no_run_and_can_start_again(tmp_path):
    round_folder = tmp_path / "round"
    rows = round_folder / "bare/runs.jsonl"
    write_limits(round_folder, planned_runs=885, cap_hours=74)
    write_block(round_folder / "bookings/b1", hours=5)
    write_rows(rows, 72)
    # The block makes its records and gives no run. The limit of ten blocks ends a loop that does not stop.
    loop = """
        blocks=0
        while "$1" "$2" next "$3" --rows "$4"; do
            blocks=$((blocks + 1))
            [ "$blocks" -lt 10 ] || break
            mkdir "$3/bookings/empty-$blocks"
            echo 1000 > "$3/bookings/empty-$blocks/start"
            echo 1056 > "$3/bookings/empty-$blocks/end"
        done
    """

    result = subprocess.run(["bash", "-c", loop, "loop", sys.executable, SCRIPT, round_folder, rows],
                            capture_output=True, text=True, timeout=60)

    assert [block.name for block in round_folder.glob("bookings/empty-*")] == ["empty-1"]
    assert "the last block gave no new run" in result.stderr
    after_the_repair = subprocess.run([sys.executable, SCRIPT, "next", round_folder, "--rows", rows], timeout=60)
    assert after_the_repair.returncode == 0


def test_next_starts_no_block_that_is_too_short(tmp_path, monkeypatch):
    round_folder = tmp_path / "round"
    rows = round_folder / "bare/runs.jsonl"
    write_limits(round_folder, planned_runs=100, cap_hours=10, shortest_block_minutes=45)
    write_block(round_folder / "bookings/b1", hours=9.5)
    write_rows(rows, 90)

    with pytest.raises(SystemExit, match="the hours that are left are less than 45 minutes"):
        run_script(monkeypatch, "next", round_folder, "--rows", rows)


def test_next_starts_no_block_after_the_last_run(tmp_path, monkeypatch):
    round_folder = tmp_path / "round"
    write_limits(round_folder, planned_runs=100, cap_hours=10)
    write_block(round_folder / "bookings/b1", hours=5)
    write_rows(round_folder / "bare/runs.jsonl", 50)
    write_rows(round_folder / "endpoint/runs.jsonl", 50)

    with pytest.raises(SystemExit, match="all planned runs are complete"):
        run_script(monkeypatch, "next", round_folder,
                   "--rows", round_folder / "bare/runs.jsonl", round_folder / "endpoint/runs.jsonl")


def test_check_refuses_a_needed_file_in_the_temporary_folder(tmp_path, monkeypatch, temporary_folder):
    round_folder = tmp_path / "round"
    round_folder.mkdir()
    write_block(tmp_path / "earlier/bookings/b1", hours=1)
    write_rows(tmp_path / "earlier/bare/runs.jsonl", 10)
    (temporary_folder / "suite.json").write_text("{}")
    (round_folder / "link.json").symlink_to(temporary_folder / "suite.json")
    (round_folder / "suite.json").write_text("{}")
    arguments = ["check", round_folder, "--planned-runs", 10, "--cap-hours", 5, "--shortest-block-minutes", 45,
                 "--earlier-bookings", tmp_path / "earlier/bookings",
                 "--earlier-rows", tmp_path / "earlier/bare/runs.jsonl", "--needs"]

    with pytest.raises(SystemExit, match="a cleanup can delete it"):
        run_script(monkeypatch, *arguments, temporary_folder / "suite.json")
    with pytest.raises(SystemExit, match="a cleanup can delete it"):
        run_script(monkeypatch, *arguments, round_folder / "link.json")
    assert not (round_folder / "limits.json").exists()

    run_script(monkeypatch, *arguments, round_folder / "suite.json")
    assert (round_folder / "limits.json").exists()


def test_a_block_with_no_end_counts_with_its_requested_minutes(tmp_path):
    write_block(tmp_path / "b1", hours=2)
    write_block(tmp_path / "b2", hours=2)
    (tmp_path / "b2/end").unlink()

    assert round_budget.block_seconds([tmp_path / "b1", tmp_path / "b2"]) == 2 * 3600 + 360 * 60


def test_check_refuses_a_changed_cap(tmp_path, monkeypatch):
    round_folder = tmp_path / "round"
    round_folder.mkdir()
    write_block(tmp_path / "earlier/bookings/b1", hours=1)
    write_rows(tmp_path / "earlier/bare/runs.jsonl", 10)
    arguments = ["check", round_folder, "--planned-runs", 10, "--shortest-block-minutes", 45,
                 "--earlier-bookings", tmp_path / "earlier/bookings",
                 "--earlier-rows", tmp_path / "earlier/bare/runs.jsonl", "--needs", SCRIPT, "--cap-hours"]
    run_script(monkeypatch, *arguments, 5)
    registered = (round_folder / "limits.json").read_text()

    with pytest.raises(SystemExit, match="a registered limit does not change"):
        run_script(monkeypatch, *arguments, 6)

    assert (round_folder / "limits.json").read_text() == registered


def test_next_refuses_a_round_with_no_check(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match="run the command check first"):
        run_script(monkeypatch, "next", tmp_path, "--rows", tmp_path / "bare/runs.jsonl")
