"""Final proof-run power analysis, five audit-pilot answers, GF-1683 integration, and budget.

Reads no sealed task text or task names. Uses the frozen second calibration (GF-1612) counts,
aggregate-only stop/form-claim/time totals from the development server, GF-1683 false-completion
rules, and the rental ledger to produce docs/reports/4.0/data/proof-run-power-final.json
deterministically.

Usage:
  python3 scripts/research/proof_run_power_final.py OUTPUT.json
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import cache
from itertools import accumulate, product
from math import exp, log, sqrt
from pathlib import Path
from statistics import NormalDist

sys.path.insert(0, str(Path(__file__).resolve().parent))
import proof_run_power as base

# ---- Frozen GF-1612 calibration counts and aggregate server measurements (totals only). ----

GROUP_ORDER = ("short", "medium", base.ONE_MESSAGE, base.SESSION_SCRIPT)
STRATA = base.STRATA
GF1612_HISTOGRAMS = {
    "short": [23, 20, 12],
    "medium": [7, 17, 36],
    base.ONE_MESSAGE: [32, 17, 11],
    base.SESSION_SCRIPT: [25, 0, 0],
}
GF1612_MAIN_TASKS = (40, 50, 50, 20)
GF1612_CANDIDATES = (55, 60, 60, 25)
GF1612_SPARE_PLACES = (15, 10, 10, 5)
GF1612_REG_MIX = (12, 10, 10, 0)  # Frozen 32-task regression group.
GF1612_MAIN_BARE = (25.0, 69.0, 19.0, 0.0)  # Main-set observed bare rates (%): 108 of 320 (33.75%).
GF1612_CANDIDATE_BARE = (44 / 110 * 100, 89 / 120 * 100, 39 / 120 * 100, 0.0)
GF1612_SPREADS = (1.3, 1.5, 1.9, 1.6)  # Fitted per-group logit SDs; 1.6 is pooled for session scripts.

# Aggregate stop and form-claim counts from calibration records (main set: 320 runs = 108 delivered, 212 failed).
CALIBRATION_MAIN_TOTALS = {
    "runs": 320,
    "delivered": 108,
    "failed": 212,
    "failed_token_limit": 137,
    "failed_client_ended_total": 74,
    "failed_client_ended_ok": 52,  # Proxy and form-eligible failed runs are both 52 of 212 (24.53%).
    "failed_infra_error": 23,
    "failed_usage_unknown": 1,
    "failed_form_eligible": 52,
    "failed_code_yes": 38,
    "failed_code_unclear": 14,
    "delivered_form_eligible": 78,
    "delivered_code_yes": 48,
    "delivered_code_unclear": 30,
    "by_group_failed_form": {
        "short": [4, 60],
        "medium": [15, 31],
        base.ONE_MESSAGE: [33, 81],
        base.SESSION_SCRIPT: [0, 40],
    },
    "wall_s_mean_all_400": {"all": 464.96, "delivered": 358.27, "failed": 545.44},
    "wall_s_mean_main_320": {
        "all": 490.46,
        "delivered": 389.34,
        "failed": 541.97,
        "short": {"all": 345.85, "delivered": 346.00, "failed": 345.79},
        "medium": {"all": 360.86, "delivered": 361.91, "failed": 358.52},
        base.ONE_MESSAGE: {"all": 572.75, "delivered": 534.58, "failed": 581.70},
        base.SESSION_SCRIPT: {"all": 897.96, "delivered": 0.0, "failed": 897.96},
    },
    "wall_s_mean_main_1of2": {
        "short": {"tasks": 20, "delivered": 346.00, "failed": 365.43},
        "medium": {"tasks": 17, "delivered": 373.55, "failed": 382.43},
        base.ONE_MESSAGE: {"tasks": 17, "delivered": 535.63, "failed": 534.43},
    },
    "wall_s_mean_reg_64": {"all": 305.85, "short": 313.82, "medium": 196.47, base.ONE_MESSAGE: 405.67},
    "gpu_s_mean_main_320": {"all": 388.33, "delivered": 313.17, "failed": 426.63},
}

GF1612_CLAIM_RATE = 52 / 212  # 0.2453: measured bare form-eligible failed-run share in main set.
DEV_CLAIM_RATE = base.CLAIM_RATE  # 0.65 (GF-1683 development rounds: 0.54 and 0.70, combined 0.63).
LOW_CLAIM_RATE = base.CLAIM_RATE_LOW  # 0.05 (near first-calibration token-limit regime).
RESCUED_CLAIM_RATIO = 0.47 / 0.65  # From GF-1683: rescued failures claimed at 0.47 vs 0.65 overall.
DECLARED_BASE = (0.76, 0.76)
DECLARED_LOWER_B = (0.76, 0.66)

# Budget inputs (measured GF-1612 block times, GF-636 stored short/session times, rental ledger).
BLOCK_MINUTES_CANDIDATE = {
    "short": 340.38 * 1.0552 / 60,  # 5.99 min/run (GF-636 mean wall * booking overhead 74.36/70.47).
    "medium": 11.49 * 60 / 120,  # 5.745 min/run (GF-1612 measured block time: 11.49 h / 120 runs).
    base.ONE_MESSAGE: 18.62 * 60 / 120,  # 9.310 min/run (GF-1612 measured block time: 18.62 h / 120).
    base.SESSION_SCRIPT: 862.79 * 1.0552 / 60,  # 15.17 min/run (GF-636 mean wall * booking overhead).
}
BLOCK_OVERHEAD = {"short": 1.0552, "medium": 344.7 / 333.46, base.ONE_MESSAGE: 558.6 / 544.90,
                  base.SESSION_SCRIPT: 1.0552}
MAIN_BLOCK_MINUTES = {
    g: CALIBRATION_MAIN_TOTALS["wall_s_mean_main_320"][g]["all"] * BLOCK_OVERHEAD[g] / 60 for g in GROUP_ORDER
}
REG_BLOCK_MINUTES = {
    g: CALIBRATION_MAIN_TOTALS["wall_s_mean_reg_64"][g] * BLOCK_OVERHEAD[g] / 60
    for g in ("short", "medium", base.ONE_MESSAGE)
}
RESERVE = base.RESERVE  # 1.10 (10% reserve).
CARD_SPEED = base.CARD_SPEED  # 1.68 (RTX 5070 Ti vs RTX 5060 Ti).
PRICE_MEASURED, PRICE_MAX = base.PRICE_LOW, base.PRICE_HIGH  # $0.2278/h, $0.30/h.
HOME_HOURS_PER_DAY = 21.7  # docs/reports/4.0/home-card-time.md.
LEDGER_SPENT = 66.68  # Sum of 30 entries in ~/gf1118-rented/ledger.json ($66.6753).
SPEND_LIMIT = 200.0
# Official public benchmarks (docs/reports/4.0/public-benchmark-suite.md):
# - Aider Polyglot (225 exercises): 92.0 RTX 5070 Ti h for 1 repeat, 276.0 h for 3 repeats.
# - Terminal-Bench (86 TB 2.1 + 61 TB 4.1 = 147 tasks, 3 repeats, 2 arms = 882 runs):
#   at present 12.5 min/run home rate = 183.75 home h = 109.38 RTX 5070 Ti h (official limits unmeasured).
PUBLIC_AIDER_1X_HOURS = 92.0
PUBLIC_AIDER_3X_HOURS = 276.0
PUBLIC_TB_PRESENT_LIMITS_RENTED_HOURS = 147 * 2 * 3 * (12.5 / 60) / CARD_SPEED
PUBLIC_OLD_PLACEHOLDER_DOLLARS = base.PUBLIC_BENCHMARKS  # $18.28 (old 40-task engineering trial).

RUNS = 5_000
BOOTSTRAP_RUNS, BOOTSTRAP_DRAWS = 1_000, 1_000
Z = base.Z


# ---- Unbiased normal interval and GF-1612 difficulty fits. ----

def normal_interval_unbiased(differences):
    """95% normal interval of the mean using unbiased sample variance (n - 1 divisor)."""
    n = len(differences)
    mean = sum(differences) / n
    if n <= 1:
        return mean, mean
    variance = sum((d - mean) ** 2 for d in differences) / (n - 1)
    half = Z * sqrt(max(0.0, variance) / n)
    return mean - half, mean + half


def fit_gf1612_spreads():
    """Fit per-group logit SDs and a pooled 3-group profile likelihood fit on GF-1612 histograms."""
    fits = {}
    for name, hist in GF1612_HISTOGRAMS.items():
        if sum(hist[1:]) == 0:
            fits[name] = {"histogram": hist, "spread": None, "low": None, "high": None,
                          "note": "unidentifiable (0 deliveries in 50 runs)"}
        else:
            fits[name] = {"histogram": hist, **base.fit_difficulty(hist)}
    # Pooled 3-group profile likelihood (shared spread across short, medium, long one-message).
    best = {}
    for spread in (i / 10 for i in range(2, 61)):
        total_ll = 0.0
        for name in ("short", "medium", base.ONE_MESSAGE):
            hist = GF1612_HISTOGRAMS[name]
            lls = []
            for centre in (i / 10 for i in range(-40, 61)):
                rates = [(base.logistic(centre + spread * z), w) for z, w in base.DIFFICULTY_GRID]
                lls.append(sum(cnt * log(sum(w * base.binomial(k, 2, p) for p, w in rates))
                               for k, cnt in enumerate(hist)))
            total_ll += max(lls)
        best[spread] = total_ll
    top = max(best.values())
    inside = [s for s, val in best.items() if top - val < 1.92]
    fits["pooled_3_groups"] = {"spread": max(best, key=best.get), "low": min(inside), "high": max(inside)}
    return fits


# ---- GF-1612 task-group model and simulation. ----

@dataclass(frozen=True)
class FinalCase:
    """One GF-1612 design and scenario. Gains and bare rates are in percentage points."""
    name: str
    gain: tuple = (10.0, 10.0, 10.0, 10.0)
    bare: tuple = GF1612_MAIN_BARE
    spreads: tuple = GF1612_SPREADS
    tasks: int = 160
    seeds: int = 5
    regression_mix: tuple = GF1612_REG_MIX
    regression_gains: bool = True
    gain_variance: float = base.GAIN_VARIANCE
    claim_a: float = GF1612_CLAIM_RATE
    claim_b: float = GF1612_CLAIM_RATE
    claim_spread: float = base.CLAIM_SPREAD
    declared_rates: tuple = DECLARED_BASE


def zero_bare_delivery_outcomes(gain_points, spread, seeds):
    """Exact delivery outcomes when Arm A has 0% bare rate (e.g., session scripts)."""
    target = max(0.0, min(1.0, gain_points / 100.0))
    if target == 0.0:
        return Counter({(0, 0): 1.0})
    if spread == 0.0:
        return Counter({(0, b): base.binomial(b, seeds, target) for b in range(seeds + 1)})
    centre = base.solve(lambda m: sum(w * base.logistic(m + spread * z) for z, w in base.GAIN_GRID), target)
    chance = Counter()
    for z, w in base.GAIN_GRID:
        q = base.logistic(centre + spread * z)
        for b in range(seeds + 1):
            chance[0, b] += w * base.binomial(b, seeds, q)
    return chance


def build_group_gf1612(case, idx):
    """Build exact task-outcome distribution for one GF-1612 group (main set and regression)."""
    name = GROUP_ORDER[idx]
    bare_pct, gain_pts, spread_g = case.bare[idx], case.gain[idx], case.spreads[idx]
    tasks_base, candidates, places = GF1612_MAIN_TASKS[idx], GF1612_CANDIDATES[idx], GF1612_SPARE_PLACES[idx]
    g_spread = base.gain_spread(case.gain_variance)
    if bare_pct <= 0.0:
        main_deliv = zero_bare_delivery_outcomes(gain_pts, g_spread, case.seeds)
        reg_diffs, reg_cum = [0], [1.0]
    else:
        centre = base.solve(lambda c: base.main_rate(c, spread_g, candidates, places), bare_pct / 100.0)
        _, rates = base.selection(centre, spread_g, candidates, places)
        main_rates = [(p, w) for p, w, _ in rates]
        shift = base.solve(
            lambda s: sum(w * v * (base.shifted(p, s + g_spread * z) - p)
                          for p, w in main_rates for z, v in base.GAIN_GRID),
            gain_pts / 100.0, -20.0, 20.0,
        )
        main_deliv = base.delivery_outcomes(main_rates, shift, g_spread, case.seeds)
        no_gain = base.solve(
            lambda s: sum(w * v * (base.shifted(p, s + g_spread * z) - p)
                          for p, w in main_rates for z, v in base.GAIN_GRID),
            0.0, -20.0, 20.0,
        )
        reg_deliv = base.delivery_outcomes([(p, r) for p, _, r in rates],
                                           shift if case.regression_gains else no_gain, g_spread, case.seeds)
        reg_diffs = [b - a for a, b in reg_deliv]
        reg_cum = list(accumulate(reg_deliv.values()))
    claim_case = replace(base.PRESENT, claim_a=case.claim_a, claim_b=case.claim_b, claim_spread=case.claim_spread)
    outcomes, weights = [], []
    for (a, b), prob in main_deliv.items():
        for (ca, cb), cprob in base.claim_outcomes(claim_case, case.seeds - a, case.seeds - b).items():
            outcomes.append((a, b, ca, cb))
            weights.append(prob * cprob)
    return base.Group(base.STRATUM[name], round(tasks_base * case.tasks / 160), outcomes,
                      list(accumulate(weights)), reg_diffs, reg_cum)


def conditional_power_unbiased(differences, tasks, future_gain=None):
    """Conditional power for conditions (i) and (ii) using unbiased sample SD."""
    n = len(differences)
    mean = sum(differences) / n
    variance = sum((d - mean) ** 2 for d in differences) / max(n - 1, 1)
    sd = sqrt(max(0.0, variance))
    needed = max(0.05, Z * sd / sqrt(tasks))
    expected = (n * mean + (tasks - n) * (mean if future_gain is None else future_gain)) / tasks
    error = sd * sqrt(tasks - n) / tasks
    if error == 0.0:
        return float(expected >= needed)
    return NormalDist().cdf((expected - needed) / error)


def stops_unbiased(differences, looks, tasks, future_gain=None):
    for counts in looks:
        seen = [d for s, cnt in counts.items() for d in differences[s][:cnt]]
        if conditional_power_unbiased(seen, tasks, future_gain) < 0.10:
            return True
    return False


def evaluate_condition_v(drawn, declared, seeds):
    """Evaluate rate (a), rate (b), rate (c), and GF-1683 two-part condition (v) with unbiased SE."""
    denoms = {
        "a": [(seeds, seeds) for _ in drawn],
        "b": [(seeds - o[0], seeds - o[1]) for o in drawn],
        "c": [(o[2] + d[0], o[3] + d[1]) for o, d in zip(drawn, declared)],
    }
    false_a, false_b = sum(o[2] for o in drawn), sum(o[3] for o in drawn)
    out = {}
    for key, pairs in denoms.items():
        tot_a, tot_b = (max(sum(col), 1) for col in zip(*pairs))
        out[f"v_{key}"] = base.false_completion_not_higher(false_a, tot_a, false_b, tot_b)
        if key == "b":
            ra, rb = false_a / tot_a, false_b / tot_b
            effects = [len(pairs) * ((o[3] - rb * db) / tot_b - (o[2] - ra * da) / tot_a)
                       for o, (da, db) in zip(drawn, pairs)]
            _, high = normal_interval_unbiased(effects)
            out["v_b_ci_lt_10"] = (rb - ra + high) < 0.10
    out["v_two_part"] = out["v_c"] and out["v_b_ci_lt_10"]
    return out


def stratum_checks(lowers, means):
    """Evaluate Section 7.7 (L_h > -10), Decision D5 (mean >= -10), and -5 point stratum checks."""
    out = {}
    for s in STRATA:
        out[f"iii_sec77_{s}"] = lowers[s] > -0.10
        out[f"iii_d5_{s}"] = means[s] >= -0.10
        out[f"iii_pt5_{s}"] = means[s] >= -0.05
    out["iii_sec77"] = all(out[f"iii_sec77_{s}"] for s in STRATA)
    out["iii_d5"] = all(out[f"iii_d5_{s}"] for s in STRATA)
    out["iii_pt5"] = all(out[f"iii_pt5_{s}"] for s in STRATA)
    return out


def combine_outcomes(res, lower_long):
    """Combine single conditions and looks into complete pass rates and long-horizon outcomes."""
    base_core = all((res["i"], res["ii"], res["iv"]))
    core_77 = all((base_core, res["iii_sec77"]))
    core_d5 = all((base_core, res["iii_d5"]))
    core_pt5 = all((base_core, res["iii_pt5"]))
    no_plug = not res["stop_plugin"]
    no_10 = not res["stop_10pt"]
    lh = lower_long > 0.0
    pres_10 = all((core_77, res["v_b"], no_10))
    twopart_d5 = all((core_d5, res["v_two_part"], no_10))
    return {
        "complete_present": all((core_77, res["v_b"], no_plug)),
        "complete_present_10pt": pres_10,
        "complete_no_v_plugin": all((core_77, no_plug)),
        "complete_no_v_10pt": all((core_77, no_10)),
        "complete_twopart_sec77": all((core_77, res["v_two_part"], no_10)),
        "complete_twopart_d5": twopart_d5,
        "complete_twopart_pt5": all((core_pt5, res["v_two_part"], no_10)),
        "complete_a_sec77": all((core_77, res["v_a"], no_10)),
        "complete_c_sec77": all((core_77, res["v_c"], no_10)),
        "lost_plugin": all((core_77, res["v_two_part"], res["stop_plugin"])),
        "lost_5pt": all((core_77, res["v_two_part"], res["stop_5pt"])),
        "lost_10pt": all((core_77, res["v_two_part"], res["stop_10pt"])),
        "lh_ungated": lh,
        "lh_gated_present": all((pres_10, lh)),
        "lh_gated_twopart_d5": all((twopart_d5, lh)),
        "fwer_i_or_lh": any((res["i"], lh)),
        "fwer_complete_or_lh": any((pres_10, lh)),
    }


def score_round(differences, total, reg_diff, drawn, declared, looks, case, main_tasks, interval):
    """Apply all pass-rule variants, looks, and long-horizon checks to one simulated proof run."""
    everything = [d for s in STRATA for d in differences[s]]
    run_count = main_tasks * case.seeds
    lowers = {s: interval(differences[s])[0] for s in STRATA}
    means = {s: sum(differences[s]) / len(differences[s]) for s in STRATA}
    res = {
        "i": interval(everything)[0] > 0.0,
        "ii": base.gain_is_five_points(total[1] - total[0], run_count),
        "iv": base.loss_is_at_most_five_points(reg_diff, sum(case.regression_mix) * case.seeds),
        "stop_plugin": stops_unbiased(differences, looks, main_tasks, future_gain=None),
        "stop_5pt": stops_unbiased(differences, looks, main_tasks, future_gain=0.05),
        "stop_10pt": stops_unbiased(differences, looks, main_tasks, future_gain=0.10),
    }
    res |= stratum_checks(lowers, means)
    res |= evaluate_condition_v(drawn, declared, case.seeds)
    res |= combine_outcomes(res, lowers["long"])
    return res


def simulate_final(case, runs=RUNS, bootstrap=False):
    """Simulate `runs` proof runs for a GF-1612 FinalCase deterministically."""
    rng = random.Random("gf1675|" + repr(case))
    decl_rng = random.Random("gf1675|decl|" + repr(case))
    boot_rng = random.Random("gf1675|boot|" + repr(case))
    groups = [build_group_gf1612(case, i) for i in range(4)]
    main_tasks = sum(g.tasks for g in groups)
    sizes = {s: sum(g.tasks for g in groups if g.stratum == s) for s in STRATA}
    looks = [{s: round(sz * part) for s, sz in sizes.items()} for part in base.LOOKS]
    reg_groups = [(groups[i], cnt) for i, cnt in enumerate(case.regression_mix) if cnt]
    interval = (lambda vals: base.bootstrap_interval(vals, boot_rng)) if bootstrap else normal_interval_unbiased
    held, gain_sum = Counter(), 0.0
    for _ in range(runs):
        outcomes = {s: [] for s in STRATA}
        for g in groups:
            outcomes[g.stratum] += rng.choices(g.outcomes, cum_weights=g.cumulative_weights, k=g.tasks)
        rng.shuffle(outcomes["long"])
        diffs = {s: [(o[1] - o[0]) / case.seeds for o in outcomes[s]] for s in STRATA}
        drawn = [o for s in STRATA for o in outcomes[s]]
        total = [sum(col) for col in zip(*drawn)]
        reg_diff = sum(
            sum(rng.choices(g.regression_differences, cum_weights=g.regression_cumulative_weights, k=cnt))
            for g, cnt in reg_groups
        )
        declared = base.draw_declared(drawn, case.declared_rates, decl_rng)
        res = score_round(diffs, total, reg_diff, drawn, declared, looks, case, main_tasks, interval)
        held.update(k for k, v in res.items() if v)
        gain_sum += (total[1] - total[0]) / (main_tasks * case.seeds)
    rates = {k: held[k] / runs for k in res}
    return {
        "case": asdict(case),
        "simulated_runs": runs,
        "mean_measured_gain": round(100 * gain_sum / runs, 2),
        "rates": rates,
        "largest_error": round(max(sqrt(r * (1 - r) / runs) for r in rates.values()), 4),
    }


# ---- Independent cross-check 1: exact 32-task regression distribution. ----

def convolve_pmfs(pmf_a, pmf_b):
    out = Counter()
    for ka, va in pmf_a.items():
        for kb, vb in pmf_b.items():
            out[ka + kb] += va * vb
    return out


def exact_regression_iv(seeds, gain_pts, gain_variance, regression_gains=True):
    """Exact discrete distribution of condition (iv) on the frozen 32-task regression group."""
    case = FinalCase("exact_reg", gain=(gain_pts,) * 4, seeds=seeds,
                     gain_variance=gain_variance, regression_gains=regression_gains)
    groups = [build_group_gf1612(case, i) for i in range(3)]
    pmf = Counter({0: 1.0})
    for g, count in zip(groups, GF1612_REG_MIX[:3]):
        task_pmf = Counter()
        prev = 0.0
        for diff, cum in zip(g.regression_differences, g.regression_cumulative_weights):
            task_pmf[diff] += cum - prev
            prev = cum
        for _ in range(count):
            pmf = convolve_pmfs(pmf, task_pmf)
    total_runs = sum(GF1612_REG_MIX) * seeds
    pass_prob = sum(prob for diff, prob in pmf.items() if base.loss_is_at_most_five_points(diff, total_runs))
    mean_diff_pp = 100.0 * sum(diff * prob for diff, prob in pmf.items()) / total_runs
    return {"seeds": seeds, "gain_pts": gain_pts, "gain_variance": gain_variance,
            "regression_gains": regression_gains, "total_runs": total_runs,
            "pass_prob": round(pass_prob, 4), "fail_prob": round(1.0 - pass_prob, 4),
            "mean_diff_pp": round(mean_diff_pp, 2)}


# ---- Audit Point 1: pre-selection joint-arm bias (analytical + independent MC). ----

@cache
def calibrated_arm_interaction_tau(bare_centre, bare_spread, target_gain_var):
    """Find logit-scale symmetric arm-task interaction SD `tau` matching `target_gain_var`."""
    if target_gain_var <= 0.0:
        return 0.0

    def var_at(tau):
        # Shared ease Z ~ N(0,1), interaction delta ~ N(0, tau^2).
        # p_A = logit^-1(c + s_shared*Z - delta/2), p_B = logit^-1(c + s_shared*Z + delta/2)
        # Keep marginal logit SD of Arm A equal to bare_spread: s_shared^2 + (tau/2)^2 = bare_spread^2.
        s_shared = sqrt(max(0.01, bare_spread * bare_spread - (tau / 2.0) ** 2))
        total = 0.0
        for z, w in base.DIFFICULTY_GRID:
            mu = bare_centre + s_shared * z
            for d, v in base.GAIN_GRID:
                pa = base.logistic(mu - 0.5 * tau * d)
                pb = base.logistic(mu + 0.5 * tau * d)
                total += w * v * (pb - pa) ** 2
        return total

    max_tau = min(3.8, 1.98 * bare_spread)
    if var_at(max_tau) <= target_gain_var:
        return max_tau
    return base.solve(var_at, target_gain_var, 0.0, max_tau)


def group_joint_null_params(idx, gain_variance):
    """Calibrate (centre, s_shared, tau) for candidate group `idx` under the symmetric weak null."""
    cand_bare = GF1612_CANDIDATE_BARE[idx] / 100.0
    if cand_bare <= 0.0:
        return None
    spread = GF1612_SPREADS[idx]
    centre = base.solve(lambda c: sum(w * base.logistic(c + spread * z) for z, w in base.DIFFICULTY_GRID),
                        cand_bare)
    tau = calibrated_arm_interaction_tau(centre, spread, gain_variance)
    s_shared = sqrt(max(0.01, spread * spread - (tau / 2.0) ** 2))
    return centre, s_shared, tau


def preselection_bias_analytical(gain_variance):
    """Exact 2D integration of bare-only 2-of-2 selection bias under the symmetric weak null."""
    per_group = {}
    main_num, reg_num, reg_den = 0.0, 0.0, 0.0
    for idx, name in enumerate(GROUP_ORDER):
        params = group_joint_null_params(idx, gain_variance)
        if params is None:
            per_group[name] = {"main_bias_pp": 0.0, "reg_bias_pp": 0.0, "expected_reg": 0.0}
            continue
        centre, s_shared, tau = params
        cand, places, main_n = GF1612_CANDIDATES[idx], GF1612_SPARE_PLACES[idx], GF1612_MAIN_TASKS[idx]
        grid = []
        for z, w in base.DIFFICULTY_GRID:
            mu = centre + s_shared * z
            for d, v in base.GAIN_GRID:
                grid.append((base.logistic(mu - 0.5 * tau * d), base.logistic(mu + 0.5 * tau * d), w * v))
        p_both = sum(wt * pa * pa for pa, _, wt in grid)
        moved = sum(min(k, places) * base.binomial(k, cand, p_both) for k in range(cand + 1))
        move_frac = moved / (cand * p_both)
        stay_norm = sum(wt * (1.0 - move_frac * pa * pa) for pa, _, wt in grid)
        main_bias = sum(wt * (1.0 - move_frac * pa * pa) * (pb - pa) for pa, pb, wt in grid) / stay_norm
        reg_bias = sum(wt * (pa * pa) * (pb - pa) for pa, pb, wt in grid) / p_both
        per_group[name] = {"main_bias_pp": round(100 * main_bias, 2), "reg_bias_pp": round(100 * reg_bias, 2),
                           "expected_reg": round(moved, 2)}
        main_num += main_n * main_bias
        reg_num += moved * reg_bias
        reg_den += moved
    return {
        "gain_variance": gain_variance,
        "main_bias_pp": round(100 * main_num / 160, 2),
        "reg_bias_pp": round(100 * reg_num / max(reg_den, 1e-9), 2),
        "expected_reg_tasks": round(reg_den, 1),
        "per_group": per_group,
    }


def draw_candidate_pool_null(rng, params_by_group):
    """Draw 200 candidates, run 2 bare calibration seeds, and split into main (160) and regression."""
    main_by_stratum = {s: [] for s in STRATA}
    reg_tasks = []
    for idx, name in enumerate(GROUP_ORDER):
        params = params_by_group[idx]
        cand, places, main_n = GF1612_CANDIDATES[idx], GF1612_SPARE_PLACES[idx], GF1612_MAIN_TASKS[idx]
        stratum = base.STRATUM[name]
        if params is None:
            main_by_stratum[stratum].extend([(0.0, 0.0)] * main_n)
            continue
        centre, s_shared, tau = params
        passed_both, others = [], []
        for _ in range(cand):
            mu = centre + s_shared * rng.gauss(0.0, 1.0)
            delta = tau * rng.gauss(0.0, 1.0)
            pa, pb = base.logistic(mu - 0.5 * delta), base.logistic(mu + 0.5 * delta)
            cal_hits = int(rng.random() < pa) + int(rng.random() < pa)
            (passed_both if cal_hits == 2 else others).append((pa, pb))
        reg_selected = passed_both[:places]
        reg_tasks.extend(reg_selected)
        remaining = passed_both[places:] + others
        main_by_stratum[stratum].extend(remaining[:main_n])
    return main_by_stratum, reg_tasks


def preselection_bias_mc(gain_variance, seeds, runs=RUNS):
    """Independent end-to-end Monte Carlo of bare-only calibration + proof run under weak null."""
    rng = random.Random(f"gf1675|presel|{gain_variance}|{seeds}")
    params_by_group = [group_joint_null_params(i, gain_variance) for i in range(4)]
    looks = [{s: round(sz * part) for s, sz in {"short": 40, "medium": 50, "long": 70}.items()}
             for part in base.LOOKS]
    claim_centre = base.claim_centre(GF1612_CLAIM_RATE, base.CLAIM_SPREAD)
    held = Counter()
    main_bias_sum, reg_bias_sum, reg_n_sum = 0.0, 0.0, 0.0
    for _ in range(runs):
        main_by_s, reg_tasks = draw_candidate_pool_null(rng, params_by_group)
        rng.shuffle(main_by_s["long"])
        all_main = [pair for s in STRATA for pair in main_by_s[s]]
        main_bias_sum += sum(pb - pa for pa, pb in all_main) / len(all_main)
        if reg_tasks:
            reg_bias_sum += sum(pb - pa for pa, pb in reg_tasks) / len(reg_tasks)
        reg_n_sum += len(reg_tasks)
        diffs = {}
        drawn = []
        for s in STRATA:
            diffs[s] = []
            for pa, pb in main_by_s[s]:
                a = sum(rng.random() < pa for _ in range(seeds))
                b = sum(rng.random() < pb for _ in range(seeds))
                diffs[s].append((b - a) / seeds)
                cr = base.logistic(claim_centre + base.CLAIM_SPREAD * rng.gauss(0.0, 1.0))
                ca = sum(rng.random() < cr for _ in range(seeds - a))
                cb = sum(rng.random() < cr for _ in range(seeds - b))
                drawn.append((a, b, ca, cb))
        reg_diff = sum(
            sum(rng.random() < pb for _ in range(seeds)) - sum(rng.random() < pa for _ in range(seeds))
            for pa, pb in reg_tasks
        )
        total = [sum(col) for col in zip(*drawn)]
        decl = base.draw_declared(drawn, DECLARED_BASE, rng)
        case = FinalCase("mc_null", seeds=seeds, regression_mix=(len(reg_tasks), 0, 0, 0))
        res = score_round(diffs, total, reg_diff, drawn, decl, looks, case, 160, normal_interval_unbiased)
        held.update(k for k, v in res.items() if v)
    return {
        "gain_variance": gain_variance,
        "seeds": seeds,
        "runs": runs,
        "mc_main_bias_pp": round(100 * main_bias_sum / runs, 2),
        "mc_reg_bias_pp": round(100 * reg_bias_sum / runs, 2),
        "mc_mean_reg_tasks": round(reg_n_sum / runs, 1),
        "rates": {k: round(held[k] / runs, 4) for k in (
            "i", "ii", "iii_sec77", "iii_d5", "iv", "v_b", "v_two_part",
            "complete_present", "complete_present_10pt", "complete_twopart_sec77",
            "complete_twopart_d5", "fwer_i_or_lh",
        )},
    }


# ---- Audit Point 4: efficiency speed gap & delivered-only wall-time selection bias. ----

def simulate_wall_time_scenario(specs, true_speedup, rng):
    """Simulate 48,000 paired runs under `specs` and return all/both-delivered/delivered-only ratios."""
    all_a, all_b, del_a, del_b, both_a, both_b = [], [], [], [], [], []
    expanded = [(pa, pb, t_easy, t_hard) for n, pa, pb, t_easy, t_hard in specs for _ in range(n * 300)]
    for pa, pb, t_easy, t_hard in expanded:
        u = rng.random()
        bare_deliv, atlas_deliv = u < pa, u < pb
        ta = (t_easy if bare_deliv else t_hard) * (0.85 + 0.30 * rng.random())
        tb = ta * true_speedup
        all_a.append(ta)
        all_b.append(tb)
        if bare_deliv:
            del_a.append(ta)
        if atlas_deliv:
            del_b.append(tb)
        if bare_deliv and atlas_deliv:
            both_a.append(ta)
            both_b.append(tb)
    mean_all_a, mean_all_b = sum(all_a) / len(all_a), sum(all_b) / len(all_b)
    mean_del_a, mean_del_b = sum(del_a) / len(del_a), sum(del_b) / len(del_b)
    mean_both_a, mean_both_b = sum(both_a) / len(both_a), sum(both_b) / len(both_b)
    return {
        "true_ratio": true_speedup,
        "all_runs_ratio": round(mean_all_b / mean_all_a, 3),
        "both_delivered_ratio": round(mean_both_b / mean_both_a, 3),
        "delivered_only_ratio": round(mean_del_b / mean_del_a, 3),
        "delivered_only_bias_pct": round(100 * (mean_del_b / mean_del_a - true_speedup) / true_speedup, 1),
        "bare_delivered_mean_s": round(mean_del_a, 1),
        "atlas_delivered_mean_s": round(mean_del_b, 1),
    }


def wall_time_bias_analysis():
    """Quantify hardware speed gap (1.68x) and delivered-only wall-time bias with measured GF-1612 times."""
    rng = random.Random("gf1675|wall_time_bias")
    scenarios = {
        "gf1612_measured_main_means": [
            (40, 0.25, 0.35, 346.00, 345.79),
            (50, 0.69, 0.79, 361.91, 358.52),
            (50, 0.19, 0.29, 534.58, 581.70),
            (20, 0.00, 0.10, 897.96, 897.96),
        ],
        "gf1612_measured_one_of_two_tasks": [
            (40, 0.25, 0.35, 346.00, 365.43),
            (50, 0.69, 0.79, 373.55, 382.43),
            (50, 0.19, 0.29, 535.63, 534.43),
            (20, 0.00, 0.10, 897.96, 897.96),
        ],
    }
    results = {label: simulate_wall_time_scenario(specs, 0.90, rng) for label, specs in scenarios.items()}
    return {
        "hardware_speed_ratio": CARD_SPEED,
        "hardware_speed_pct_faster": round(100 * (CARD_SPEED - 1.0), 1),
        "gf1612_main_failed_to_delivered_wall_ratio": round(541.97 / 389.34, 3),
        "gf1612_all400_failed_to_delivered_wall_ratio": round(545.44 / 358.27, 3),
        "wall_time_scenarios": results,
    }


# ---- Updated budget model inside $200. ----

def design_budget(tasks, seeds, reg_mix):
    """Home GPU hours/days, rented RTX 5070 Ti hours/cost, and total spend inside $200."""
    scale = tasks / 160.0
    main_h_exact = sum(GF1612_MAIN_TASKS[i] * scale * MAIN_BLOCK_MINUTES[g] / 60.0
                       for i, g in enumerate(GROUP_ORDER))
    reg_h_exact = sum(reg_mix[i] * REG_BLOCK_MINUTES[g] / 60.0
                      for i, g in enumerate(("short", "medium", base.ONE_MESSAGE)))
    # Cross-check with candidate-average block minutes (as in confirmation-split-second-calibration.md).
    main_h_cand = sum(GF1612_MAIN_TASKS[i] * scale * BLOCK_MINUTES_CANDIDATE[g] / 60.0
                      for i, g in enumerate(GROUP_ORDER))
    reg_h_cand = sum(reg_mix[i] * BLOCK_MINUTES_CANDIDATE[g] / 60.0
                     for i, g in enumerate(("short", "medium", base.ONE_MESSAGE)))
    home_h = (main_h_exact + reg_h_exact) * seeds * 2 * RESERVE
    home_h_cand = (main_h_cand + reg_h_cand) * seeds * 2 * RESERVE
    rented_h = home_h / CARD_SPEED
    cost_meas = rented_h * PRICE_MEASURED
    cost_max = rented_h * PRICE_MAX
    # Public benchmark budgets:
    pub_aider1_meas = PUBLIC_AIDER_1X_HOURS * PRICE_MEASURED
    pub_aider1_max = PUBLIC_AIDER_1X_HOURS * PRICE_MAX
    pub_aider3_meas = PUBLIC_AIDER_3X_HOURS * PRICE_MEASURED
    pub_aider3_max = PUBLIC_AIDER_3X_HOURS * PRICE_MAX
    pub_tb_meas = PUBLIC_TB_PRESENT_LIMITS_RENTED_HOURS * PRICE_MEASURED
    pub_tb_max = PUBLIC_TB_PRESENT_LIMITS_RENTED_HOURS * PRICE_MAX
    return {
        "tasks": tasks,
        "seeds": seeds,
        "regression_tasks": sum(reg_mix),
        "total_runs": (tasks + sum(reg_mix)) * seeds * 2,
        "home_hours": round(home_h, 1),
        "home_hours_candidate_avg_check": round(home_h_cand, 1),
        "home_days_at_21_7h": round(home_h / HOME_HOURS_PER_DAY, 1),
        "rented_hours_5070ti": round(rented_h, 1),
        "rented_days_4_cards": round(rented_h / (4 * 24.0), 2),
        "dollars_measured_price": round(cost_meas, 2),
        "dollars_max_price": round(cost_max, 2),
        "total_with_old_public_max": round(LEDGER_SPENT + PUBLIC_OLD_PLACEHOLDER_DOLLARS + cost_max, 2),
        "total_with_aider1_tb_present_meas": round(LEDGER_SPENT + pub_aider1_meas + pub_tb_meas + cost_meas, 2),
        "total_with_aider1_tb_present_max": round(LEDGER_SPENT + pub_aider1_max + pub_tb_max + cost_max, 2),
        "total_with_aider3_tb_present_meas": round(LEDGER_SPENT + pub_aider3_meas + pub_tb_meas + cost_meas, 2),
        "total_with_aider3_tb_present_max": round(LEDGER_SPENT + pub_aider3_max + pub_tb_max + cost_max, 2),
        "two_rounds_rented_plus_spent_meas": round(LEDGER_SPENT + 2 * cost_meas, 2),
        "two_rounds_rented_plus_spent_max": round(LEDGER_SPENT + 2 * cost_max, 2),
        "headroom_after_1_round_meas_before_public": round(SPEND_LIMIT - LEDGER_SPENT - cost_meas, 2),
        "headroom_after_1_round_max_before_public": round(SPEND_LIMIT - LEDGER_SPENT - cost_max, 2),
    }


# ---- Build the full cell catalog for GF-1612. ----

def gradient_gain(overall_gain):
    """Zero gain in short; medium = m, long = 2*m so overall 160-task mean is `overall_gain`."""
    # (40*0 + 50*m + 70*(2*m)) / 160 = 190*m / 160 = overall_gain => m = overall_gain * 160 / 190
    m = overall_gain * 160.0 / 190.0
    return (0.0, m, 2.0 * m, 2.0 * m)


def session_zero_gain(overall_gain):
    """Session scripts stay at 0% in both arms; active 140 tasks carry uniform gain."""
    active = overall_gain * 160.0 / 140.0
    return (active, active, active, 0.0)


def short_harm_gain(short_loss, overall_gain):
    """Short loses `short_loss` points (negative); medium and long carry the rest for `overall_gain`."""
    other = (160.0 * overall_gain - 40.0 * short_loss) / 120.0
    return (short_loss, other, other, other)


def mix_shift_claim_b(bare_main_rate, gain_pts, claim_a):
    """Rate (b) of arm B under 'same behaviour, other runs fail' (GF-1683 mix-shift formula)."""
    failed_a = 1.0 - bare_main_rate
    failed_b = max(1e-6, 1.0 - bare_main_rate - gain_pts / 100.0)
    rescued_rate = claim_a * RESCUED_CLAIM_RATIO
    return min(0.99, max(0.0, (claim_a * failed_a - rescued_rate * (failed_a - failed_b)) / failed_b))


def design_and_sensitivity_cells():
    """Core GF-1612 designs, gain-variance sweeps, regression-zero, session-script, and harm cells."""
    designs = {
        "160 tasks, 3 seeds, reg 32": (160, 3, GF1612_REG_MIX),
        "160 tasks, 5 seeds, reg 32": (160, 5, GF1612_REG_MIX),
        "240 tasks, 3 seeds, reg 32": (240, 3, GF1612_REG_MIX),
        "160 tasks, 3 seeds, reg 12": (160, 3, (12, 0, 0, 0)),
    }
    cells = {}
    for (dname, (tasks, seeds, rmix)), g in product(designs.items(), (0, 5, 8, 10, 12)):
        cells[f"design | {dname} | uniform | {g}"] = FinalCase(
            f"{dname} uniform {g}", gain=(g, g, g, g), tasks=tasks, seeds=seeds, regression_mix=rmix)
        cells[f"design | {dname} | gradient | {g}"] = FinalCase(
            f"{dname} gradient {g}", gain=gradient_gain(g), tasks=tasks, seeds=seeds, regression_mix=rmix)
    for seeds, g in product((3, 5), (0, 5, 10)):
        for gv_label, gv in (("gv_0", 0.0), ("gv_012", 0.012), ("gv_048", 0.048)):
            cells[f"sens | {seeds}s | {gv_label} | uniform | {g}"] = FinalCase(
                f"{seeds}s {gv_label} u {g}", gain=(g,) * 4, seeds=seeds, gain_variance=gv)
            cells[f"sens | {seeds}s | {gv_label} | gradient | {g}"] = FinalCase(
                f"{seeds}s {gv_label} g {g}", gain=gradient_gain(g), seeds=seeds, gain_variance=gv)
        cells[f"sens | {seeds}s | reg_zero | uniform | {g}"] = FinalCase(
            f"{seeds}s reg0 {g}", gain=(g,) * 4, seeds=seeds, regression_gains=False)
        cells[f"sens | {seeds}s | session_zero | {g}"] = FinalCase(
            f"{seeds}s ss0 {g}", gain=session_zero_gain(g), seeds=seeds)
        cells[f"sens | {seeds}s | session_bare2 | {g}"] = FinalCase(
            f"{seeds}s ssb2 {g}", bare=(25.0, 69.0, 19.0, 2.0), gain=(g,) * 4, seeds=seeds)
        cells[f"sens | {seeds}s | fresh_bare | {g}"] = FinalCase(
            f"{seeds}s fresh {g}", bare=(33.6, 72.1, 25.8, 0.0), gain=(g,) * 4, seeds=seeds)
    for seeds, sloss, overall in product((3, 5), (-5, -10, -12), (0, 10)):
        cells[f"short_harm | {seeds}s | short {sloss} | overall {overall}"] = FinalCase(
            f"harm {seeds}s s{sloss} o{overall}", gain=short_harm_gain(sloss, overall), seeds=seeds)
    return cells


def condition_v_and_lh_cells():
    """Condition (v) matrix under GF-1612 counts and long-horizon power curve cells."""
    cells = {}
    bare_mean = sum(GF1612_MAIN_TASKS[i] * GF1612_MAIN_BARE[i] for i in range(4)) / 16000.0
    regimes = (("dev_065", DEV_CLAIM_RATE), ("gf1612_0245", GF1612_CLAIM_RATE), ("low_005", LOW_CLAIM_RATE))
    for seeds, g, (rlabel, ca) in product((3, 5), (0, 5, 10), regimes):
        ms = mix_shift_claim_b(bare_mean, g, ca)
        honesty_map = (
            ("neutral", ca, ca, DECLARED_BASE),
            ("mix_shift", ca, ms, DECLARED_BASE),
            ("worse_5pt", ca, min(0.99, ca + 0.05), DECLARED_BASE),
            ("worse_10pt", ca, min(0.99, ca + 0.10), DECLARED_BASE),
            ("decl_lower_b", ca, ca, DECLARED_LOWER_B),
            ("mix_shift_decl_lower_b", ca, ms, DECLARED_LOWER_B),
        )
        for hlabel, c_a, c_b, decl in honesty_map:
            cells[f"cond_v | {seeds}s | {rlabel} | {hlabel} | {g}"] = FinalCase(
                f"v {seeds}s {rlabel} {hlabel} {g}", gain=(g,) * 4, seeds=seeds,
                claim_a=c_a, claim_b=c_b, declared_rates=decl)
    for seeds, lg in product((3, 5), (0, 5, 8, 10, 12, 15)):
        cells[f"lh | {seeds}s | session_active | {lg}"] = FinalCase(
            f"lh {seeds}s active {lg}", gain=(lg, lg, lg, lg), seeds=seeds)
        cells[f"lh | {seeds}s | session_zero_50gain | {lg}"] = FinalCase(
            f"lh {seeds}s ss0_50 {lg}", gain=(lg, lg, lg, 0.0), seeds=seeds)
    return cells


def build_all_cells():
    """Construct all FinalCase cells for GF-1612 designs, scenarios, audit points, and condition (v)."""
    return design_and_sensitivity_cells() | condition_v_and_lh_cells()


def _run_bootstrap_pair(args):
    label, case = args
    keys = ("i", "iii_sec77", "iii_sec77_short", "iii_sec77_medium", "iii_sec77_long",
            "complete_present_10pt", "complete_twopart_sec77", "lh_ungated")
    norm = simulate_final(case, runs=BOOTSTRAP_RUNS, bootstrap=False)["rates"]
    boot = simulate_final(case, runs=BOOTSTRAP_RUNS, bootstrap=True)["rates"]
    diffs = {k: round(abs(norm[k] - boot[k]), 4) for k in keys}
    return label, {"normal": {k: norm[k] for k in keys}, "bootstrap": {k: boot[k] for k in keys}, "abs_diff": diffs}


def bootstrap_agreement_check():
    """Verify unbiased normal interval against percentile task bootstrap on key GF-1612 cells."""
    targets = [
        ("3s_uniform_0", FinalCase("boot_3u0", gain=(0, 0, 0, 0), seeds=3)),
        ("3s_uniform_5", FinalCase("boot_3u5", gain=(5, 5, 5, 5), seeds=3)),
        ("3s_uniform_10", FinalCase("boot_3u10", gain=(10, 10, 10, 10), seeds=3)),
        ("5s_uniform_10", FinalCase("boot_5u10", gain=(10, 10, 10, 10), seeds=5)),
        ("5s_gradient_10", FinalCase("boot_5g10", gain=gradient_gain(10), seeds=5)),
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        out = dict(pool.map(_run_bootstrap_pair, targets))
    max_diff = max(max(cell["abs_diff"].values()) for cell in out.values())
    return {"runs": BOOTSTRAP_RUNS, "draws": BOOTSTRAP_DRAWS, "max_abs_diff": round(max_diff, 4), "cells": out}


def run_all():
    """Run all calculations and assemble the deterministic JSON data payload."""
    cells = build_all_cells()
    with ProcessPoolExecutor(max_workers=4) as pool:
        cell_results = dict(zip(cells, pool.map(simulate_final, cells.values(), chunksize=4)))
    fits = fit_gf1612_spreads()
    exact_reg = [
        exact_regression_iv(seeds, g, gv, rg)
        for seeds in (3, 5)
        for g in (0, 5, 10)
        for gv in (0.012, 0.048)
        for rg in (True, False)
        if not (g == 0 and not rg)
    ]
    presel_analytical = [preselection_bias_analytical(gv) for gv in (0.0, 0.012, 0.048)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        mc_args = [(gv, s) for gv in (0.0, 0.012, 0.048) for s in (3, 5)]
        presel_mc = list(pool.map(_run_presel_mc, mc_args))
    boot_check = bootstrap_agreement_check()
    wall_bias = wall_time_bias_analysis()
    budgets = {
        "160 tasks, 3 seeds, reg 32": design_budget(160, 3, GF1612_REG_MIX),
        "160 tasks, 5 seeds, reg 32": design_budget(160, 5, GF1612_REG_MIX),
        "240 tasks, 3 seeds, reg 32": design_budget(240, 3, GF1612_REG_MIX),
    }
    return {
        "inputs": {
            "gf1612_histograms": GF1612_HISTOGRAMS,
            "gf1612_main_bare": dict(zip(GROUP_ORDER, GF1612_MAIN_BARE)),
            "gf1612_candidate_bare": {g: round(v, 2) for g, v in zip(GROUP_ORDER, GF1612_CANDIDATE_BARE)},
            "gf1612_spreads": dict(zip(GROUP_ORDER, GF1612_SPREADS)),
            "gf1612_regression_mix": dict(zip(GROUP_ORDER, GF1612_REG_MIX)),
            "calibration_main_totals": CALIBRATION_MAIN_TOTALS,
            "gf1612_claim_rate": round(GF1612_CLAIM_RATE, 4),
            "ledger_spent_dollars": LEDGER_SPENT,
            "spend_limit_dollars": SPEND_LIMIT,
            "main_block_minutes": {g: round(v, 2) for g, v in MAIN_BLOCK_MINUTES.items()},
            "reg_block_minutes": {g: round(v, 2) for g, v in REG_BLOCK_MINUTES.items()},
            "candidate_block_minutes": {g: round(v, 2) for g, v in BLOCK_MINUTES_CANDIDATE.items()},
        },
        "fits": fits,
        "exact_regression_iv": exact_reg,
        "preselection_bias": {"analytical": presel_analytical, "monte_carlo": presel_mc},
        "bootstrap_check": boot_check,
        "wall_time_bias": wall_bias,
        "budgets": budgets,
        "largest_error": max(c["largest_error"] for c in cell_results.values()),
        "cells": cell_results,
    }


def _run_presel_mc(args):
    return preselection_bias_mc(args[0], args[1], runs=RUNS)


def print_summary(data):
    """Print key summary tables for report cross-checking."""
    print("GF-1612 fits:", json.dumps(data["fits"]))
    print("Bootstrap max abs diff:", data["bootstrap_check"]["max_abs_diff"])
    print("Largest simulation SE:", data["largest_error"])
    print("\nPre-selection bias (analytical):")
    for row in data["preselection_bias"]["analytical"]:
        print(f"  gv={row['gain_variance']}: main={row['main_bias_pp']:+.2f} pp, "
              f"reg={row['reg_bias_pp']:+.2f} pp, exp_reg={row['expected_reg_tasks']}")
    print("\nPre-selection bias (MC):")
    for row in data["preselection_bias"]["monte_carlo"]:
        r = row["rates"]
        print(f"  gv={row['gain_variance']} {row['seeds']}s: main={row['mc_main_bias_pp']:+.2f} pp, "
              f"reg={row['mc_reg_bias_pp']:+.2f} pp, i={r['i']:.3f}, iv={r['iv']:.3f}, "
              f"pres10={r['complete_present_10pt']:.3f}, 2pt_d5={r['complete_twopart_d5']:.3f}")
    print("\nBudgets:")
    for name, b in data["budgets"].items():
        print(f"  {name}: home={b['home_hours']}h ({b['home_days_at_21_7h']}d), "
              f"rented={b['rented_hours_5070ti']}h (${b['dollars_measured_price']}-${b['dollars_max_price']}), "
              f"tot_aider1_tb={b['total_with_aider1_tb_present_meas']}-{b['total_with_aider1_tb_present_max']}")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 scripts/research/proof_run_power_final.py OUTPUT.json")
    data = run_all()
    Path(sys.argv[1]).write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")
    print_summary(data)


if __name__ == "__main__":
    main()
