"""Tests for scripts/research/proof_run_power_final.py on synthetic inputs and aggregate GF-1612 counts."""
import json
import sys
from math import sqrt
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "research"))

import proof_run_power as base
import proof_run_power_final as final


def test_unbiased_normal_interval_uses_n_minus_1_divisor():
    values = [0.0, 1.0, 0.0, 1.0]

    low, high = final.normal_interval_unbiased(values)
    biased_low, biased_high = base.normal_interval(values)

    expected_half = final.Z * sqrt((1.0 / 3.0) / 4.0)
    assert low == pytest.approx(0.5 - expected_half)
    assert high == pytest.approx(0.5 + expected_half)
    assert (high - low) > (biased_high - biased_low)


def test_gf1612_difficulty_fits_match_second_calibration_histograms():
    fits = final.fit_gf1612_spreads()

    assert fits["short"]["spread"] == pytest.approx(1.3)
    assert fits["medium"]["spread"] == pytest.approx(1.5)
    assert fits[base.ONE_MESSAGE]["spread"] == pytest.approx(1.9)
    assert fits["pooled_3_groups"]["spread"] == pytest.approx(1.6)
    assert fits[base.SESSION_SCRIPT]["spread"] is None
    assert "unidentifiable" in fits[base.SESSION_SCRIPT]["note"]


def test_exact_32_task_regression_distribution_matches_monte_carlo():
    exact = final.exact_regression_iv(seeds=5, gain_pts=0, gain_variance=0.012, regression_gains=True)
    case = final.FinalCase("reg_check", gain=(0, 0, 0, 0), seeds=5, gain_variance=0.012)
    sim = final.simulate_final(case, runs=1_000)

    assert exact["total_runs"] == 160
    assert sim["rates"]["iv"] == pytest.approx(exact["pass_prob"], abs=0.03)


def test_preselection_bias_is_zero_at_zero_gain_variance_and_matches_mc():
    zero_an = final.preselection_bias_analytical(0.0)
    mid_an = final.preselection_bias_analytical(0.012)
    high_an = final.preselection_bias_analytical(0.048)
    mid_mc = final.preselection_bias_mc(0.012, seeds=5, runs=600)
    high_mc = final.preselection_bias_mc(0.048, seeds=5, runs=600)

    assert zero_an["main_bias_pp"] == pytest.approx(0.0)
    assert zero_an["reg_bias_pp"] == pytest.approx(0.0)
    assert mid_an["main_bias_pp"] > 0.0
    assert mid_an["reg_bias_pp"] < 0.0
    assert high_an["main_bias_pp"] > mid_an["main_bias_pp"]
    assert high_an["reg_bias_pp"] < mid_an["reg_bias_pp"]
    assert mid_mc["mc_main_bias_pp"] == pytest.approx(mid_an["main_bias_pp"], abs=0.45)
    assert high_mc["mc_main_bias_pp"] == pytest.approx(high_an["main_bias_pp"], abs=0.6)
    assert high_mc["mc_reg_bias_pp"] == pytest.approx(high_an["reg_bias_pp"], abs=1.2)


def test_condition_iii_sec77_is_stricter_than_d5_at_zero_short_gain():
    grad = final.FinalCase("grad_5s", gain=final.gradient_gain(10), seeds=5)
    harm = final.FinalCase("harm_5s", gain=final.short_harm_gain(-12, 10), seeds=5)

    grad_rates = final.simulate_final(grad, runs=400)["rates"]
    harm_rates = final.simulate_final(harm, runs=400)["rates"]

    assert grad_rates["iii_d5_short"] > grad_rates["iii_sec77_short"] + 0.20
    assert harm_rates["iii_d5_short"] < 0.45
    assert harm_rates["iii_sec77_short"] < harm_rates["iii_d5_short"]


def test_condition_v_two_part_handles_mix_shift_and_rejects_worse_honesty():
    bare_mean = 108 / 320
    mix_b = final.mix_shift_claim_b(bare_mean, 10, final.DEV_CLAIM_RATE)
    mix_case = final.FinalCase("mix_5s", gain=(10,) * 4, seeds=5, claim_a=final.DEV_CLAIM_RATE,
                               claim_b=mix_b, declared_rates=final.DECLARED_BASE)
    worse_case = final.FinalCase("worse_5s", gain=(10,) * 4, seeds=5, claim_a=final.DEV_CLAIM_RATE,
                                 claim_b=final.DEV_CLAIM_RATE + 0.10, declared_rates=final.DECLARED_BASE)
    lower_decl = final.FinalCase("decl_5s", gain=(10,) * 4, seeds=5, claim_a=final.DEV_CLAIM_RATE,
                                 claim_b=final.DEV_CLAIM_RATE, declared_rates=final.DECLARED_LOWER_B)

    mix_r = final.simulate_final(mix_case, runs=400)["rates"]
    worse_r = final.simulate_final(worse_case, runs=400)["rates"]
    decl_r = final.simulate_final(lower_decl, runs=400)["rates"]

    assert mix_r["v_two_part"] > mix_r["v_b"] + 0.40
    assert worse_r["v_two_part"] < 0.08
    assert decl_r["v_two_part"] > 0.85


def test_long_horizon_gating_keeps_null_fwer_at_or_below_primary():
    null_case = final.FinalCase("null_lh", gain=(0, 0, 0, 0), seeds=5)

    rates = final.simulate_final(null_case, runs=1_000)["rates"]

    assert rates["fwer_i_or_lh"] > rates["i"]
    assert rates["lh_gated_present"] <= rates["complete_present_10pt"]
    assert rates["lh_gated_twopart_d5"] <= rates["complete_twopart_d5"]


def test_wall_time_selection_bias_hides_speedup_in_delivered_only():
    bias = final.wall_time_bias_analysis()
    main_means = bias["wall_time_scenarios"]["gf1612_measured_main_means"]
    one_of_two = bias["wall_time_scenarios"]["gf1612_measured_one_of_two_tasks"]

    assert bias["hardware_speed_ratio"] == pytest.approx(1.68)
    for row in (main_means, one_of_two):
        assert row["all_runs_ratio"] == pytest.approx(0.90, abs=0.005)
        assert row["both_delivered_ratio"] == pytest.approx(0.90, abs=0.005)
        assert row["delivered_only_ratio"] > row["true_ratio"] + 0.04


def test_budget_stays_inside_200_dollars_for_single_round_5_seeds():
    b3 = final.design_budget(160, 3, final.GF1612_REG_MIX)
    b5 = final.design_budget(160, 5, final.GF1612_REG_MIX)

    assert b5["total_runs"] == 1920
    assert b3["total_runs"] == 1152
    assert b5["home_hours"] > b3["home_hours"]
    assert b5["dollars_max_price"] < 60.0
    assert b5["total_with_aider1_tb_present_max"] < final.SPEND_LIMIT
    assert b5["home_hours"] == pytest.approx(b5["home_hours_candidate_avg_check"], rel=0.03)


def test_simulation_is_deterministic_and_json_artifact_is_clean():
    case = final.FinalCase("det_check", gain=(10, 10, 10, 10), seeds=5)
    first = final.simulate_final(case, runs=50)
    second = final.simulate_final(case, runs=50)
    assert first == second

    artifact = REPO / "docs" / "reports" / "4.0" / "data" / "proof-run-power-final.json"
    if artifact.exists():
        raw = artifact.read_text()
        assert "/srv/" not in raw
        assert "/home/" not in raw
        data = json.loads(raw)
        assert {"inputs", "fits", "exact_regression_iv", "preselection_bias",
                "bootstrap_check", "wall_time_bias", "budgets", "cells"} <= set(data)
        assert data["bootstrap_check"]["max_abs_diff"] < 0.04


def test_report_key_tables_match_json_artifact():
    artifact = REPO / "docs" / "reports" / "4.0" / "data" / "proof-run-power-final.json"
    report = (REPO / "docs" / "reports" / "4.0" / "proof-run-power-final.md").read_text()
    data = json.loads(artifact.read_text())

    # Check the 240-task gradient +10 row and 5-seed +10 rows against the JSON data.
    grad_240 = data["cells"]["design | 240 tasks, 3 seeds, reg 32 | gradient | 10"]["rates"]
    expected_240 = (
        f"| 240 tasks, 3 seeds, reg 32 | 10 | {grad_240['i']:.2f} | {grad_240['iii_sec77']:.2f} | "
        f"{grad_240['iv']:.2f} | {grad_240['complete_present']:.2f} | {grad_240['complete_present_10pt']:.2f} | "
        f"{grad_240['complete_no_v_10pt']:.2f} | {grad_240['complete_twopart_sec77']:.2f} | "
        f"{grad_240['complete_twopart_d5']:.2f} |"
    )
    assert expected_240 in report

    # Check both measured GF-1612 wall-time scenarios against the JSON data.
    wt = data["wall_time_bias"]["wall_time_scenarios"]
    for key in ("gf1612_measured_main_means", "gf1612_measured_one_of_two_tasks"):
        row = wt[key]
        assert f"**{row['delivered_only_ratio']:.3f}**" in report
        assert f"+{row['delivered_only_bias_pct']:.1f} %" in report

    # Check budget numbers for 3-seed and 5-seed designs against the JSON data.
    for key in ("160 tasks, 3 seeds, reg 32", "160 tasks, 5 seeds, reg 32", "240 tasks, 3 seeds, reg 32"):
        b = data["budgets"][key]
        assert f"${b['dollars_measured_price']:.2f} to ${b['dollars_max_price']:.2f}" in report
        assert f"${b['total_with_aider1_tb_present_meas']:.2f} to ${b['total_with_aider1_tb_present_max']:.2f}" in report
