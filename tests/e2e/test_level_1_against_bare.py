"""scripts/research/level_1_against_bare.py on made-up records. No test uses a model or a private record."""
import sys
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import level_1_against_bare as comparison


def run_of(loss, gpu_s=10):
    """A finished run with one model call: 8 seconds to generate text, 1 second to read the prompt."""
    call = comparison.Call(end="stop", tools=True, seconds=gpu_s, generate_s=8, read_s=1, generated=400, prompt=900,
                           read=100, actions=frozenset())
    row = {"gpu_s": gpu_s, "wall_s": 12, "generated_tokens": 400}
    return comparison.Run(row, loss, [2.0], [call], Counter(), [], [], set(), False)


def test_the_bootstrap_draws_tasks_and_keeps_both_arms_of_a_task_together():
    # In each task, the new arm delivers one run more and uses half of the GPU seconds.
    small = ({"runs": 5, "delivered": 1, "gpu_s": 100}, {"runs": 5, "delivered": 2, "gpu_s": 50})
    large = ({"runs": 5, "delivered": 3, "gpu_s": 800}, {"runs": 5, "delivered": 4, "gpu_s": 400})

    values = comparison.bootstrap([small, large], ["Delivery rate, difference", "GPU seconds, change"])

    # A draw that mixed the arms of the two tasks would give other values.
    assert len(values["GPU seconds, change"]) == 10_000
    assert set(values["GPU seconds, change"]) == {-0.5}
    assert comparison.middle_95(values["Delivery rate, difference"]) == pytest.approx((0.2, 0.2))


def test_the_interval_leaves_out_the_lowest_and_the_highest_two_and_a_half_percent():
    assert comparison.middle_95(range(1000)) == (25, 974)


def test_the_parts_of_the_engine_time_add_up_to_the_gpu_seconds():
    timings = '"timings":{"prompt_n":30,"prompt_ms":500,"predicted_ms":2000}'
    answered = {"body": {"tools": ["edit"]}, "finish_reason": "length", "elapsed_s": 3.0, "completion_tokens": 100,
                "reply": f'data: {{"choices":[]}}\n\ndata: {{"choices":[],{timings}}}\n\ndata: [DONE]\n\n'}
    refused = {"body": {"tools": ["edit"]}, "elapsed_s": 0.25, "reply": '{"error":{"message":"too long"}}'}
    run = run_of("error")
    run.calls = [comparison.read_call(answered, ()), comparison.read_call(refused, ())]

    assert comparison.engine_time([run]) == {"generate": 2.0, "read": 0.5, "rest": 0.75, "total": 3.25}
    assert [call.end for call in run.calls] == ["length", "no reply"]


def test_an_engine_call_belongs_to_the_last_client_request_before_it():
    first = {"request_id": "A", "calls_before": 0}
    second = {"request_id": "B", "calls_before": 2}

    owners = [comparison.client_request_of({"call": number}, [first, second])["request_id"] for number in (1, 2, 3)]

    assert owners == ["A", "A", "B"]


def test_the_log_gives_only_the_actions_that_changed_a_request(tmp_path):
    log = tmp_path / "endpoint.log"
    log.write_text("INFO chat request request_id=A stage=mask outcome=unchanged\n"
                   "INFO chat request request_id=B stage=mask outcome=masked\n"
                   "INFO chat request request_id=B stage=cut_reasoning pairs=1\n"
                   "INFO form check request_id=C check=empty call=1 repairs=0\n"
                   "INFO form repair request_id=D repairs=1\n", encoding="utf-8")

    assert comparison.read_log(log) == {"B": {"masking", "return of cut reasoning"}, "D": {"form repair"}}


def test_a_pair_with_an_error_of_the_base_arm_is_not_in_the_other_pairs():
    base = {("sky", 80): run_of("error"), ("sky", 81): run_of("delivered"), ("sea", 80): run_of("false claim")}
    new = {("sky", 80): run_of("delivered"), ("sky", 81): run_of("delivered"), ("sea", 80): run_of("error")}

    errors, others = comparison.error_pairs(base)

    assert errors == [("sky", 80)]
    assert others == [("sky", 81), ("sea", 80)]
    # With the error pair out, the two arms deliver the same work with the same GPU seconds.
    totals = comparison.add_tasks(comparison.task_totals(base, new, others))
    assert comparison.MEASURES["Delivered runs / GPU hour, change"](*totals) == 0


def test_the_first_difference_of_a_pair_is_at_an_action_or_before_each_action():
    # Each exchange is (request identifier, prompt, reply). Level 1 changed the request B.
    bare = run_of("delivered")
    bare.exchanges = [(None, 1, 10), (None, 2, 20)]
    level1 = run_of("delivered")
    level1.acted = {"B"}

    level1.exchanges = [("A", 1, 10), ("B", 2, 20)]
    assert comparison.place_of_difference(bare, level1) == "no difference in the common requests"
    level1.exchanges = [("A", 1, 10), ("B", 2, 21)]
    assert comparison.place_of_difference(bare, level1) == "at an action of Level 1, in the reply to an equal request"
    level1.exchanges = [("A", 1, 11), ("B", 3, 21)]
    assert comparison.place_of_difference(bare, level1) == "before each action, in the reply to an equal request"
    level1.exchanges = [("A", 3, 11), ("B", 4, 21)]
    assert comparison.place_of_difference(bare, level1) == "before each action, in the text of the client"


def test_cut_replies_count_only_in_sequence():
    assert comparison.longest_cut_sequence(["length", "tool_calls", "length", "length", "stop"]) == 2


def started_at(minute, task, seed, wall_s=30):
    return {"task": task, "seed": seed, "started_utc": f"2026-01-01T00:{minute:02}:00Z", "wall_s": wall_s}


def test_the_first_arm_of_each_triple_rotates_over_the_tasks_and_the_seeds():
    tasks = ["sea", "sky"]
    correct = [("bare", started_at(0, "sea", 80)), ("level1", started_at(1, "sea", 80)), ("chain", started_at(2, "sea", 80)),
               ("level1", started_at(3, "sky", 80)), ("chain", started_at(4, "sky", 80)), ("bare", started_at(5, "sky", 80)),
               ("level1", started_at(6, "sea", 81)), ("chain", started_at(7, "sea", 81)), ("bare", started_at(8, "sea", 81))]
    wrong = [("level1", started_at(0, "sea", 80)), ("bare", started_at(1, "sea", 80)), ("chain", started_at(2, "sea", 80))]

    assert comparison.order_faults(correct, tasks) == []
    assert comparison.order_faults(wrong, tasks) == ["place 0: a run of a different place", "place 1: a run of a different place"]


def test_a_run_that_starts_before_the_end_of_the_run_before_it_is_an_overlap():
    rows = [("bare", started_at(0, "sea", 80, wall_s=90)), ("level1", started_at(1, "sea", 80))]

    assert comparison.order_faults(rows, ["sea"]) == ["place 1: an overlap with the run before it"]


def test_the_size_for_80_percent_power_grows_with_the_square_of_the_variation():
    # The logarithms are -0.1, 0 and +0.1, so the standard deviation over 4 tasks is 0.1 and 0.2 for one task.
    changes = [0.904837418 - 1, 0, 1.105170918 - 1]

    # ((1.960 + 0.842) * 0.2 / 0.1) ** 2 for a true change of 0.1 on the log scale
    assert comparison.tasks_for_power(changes, tasks=4, effect=0.105170918) == pytest.approx(31.405, abs=0.001)
