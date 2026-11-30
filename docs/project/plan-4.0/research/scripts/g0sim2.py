"""Error rates of the corrected Gate G0 rule. Throwaway code.

Rule: a paired sign-flip test by task on delivered runs, one-sided, level 0.10.
GO when the primary arm C is above arm A. STOP when arm B and arm C are both below arm A.
Assumptions: task difficulty on a logit scale with spread 1.2, bare arm near 40 %.
"""
import math
import random
import sys

random.seed(2)
LEVEL = 0.10


def p_above(differences):
    """Exact one-sided p-value: the share of sign patterns with a sum at least the observed sum."""
    observed = sum(differences)
    counts = {0: 1.0}
    for d in differences:
        new = {}
        for total, weight in counts.items():
            for sign in (1, -1):
                new[total + sign * d] = new.get(total + sign * d, 0) + weight / 2
        counts = new
    return sum(weight for total, weight in counts.items() if total >= observed)


def simulate(tasks, seeds, gain_b, gain_c, rounds=4000):
    go = stop = 0
    for _ in range(rounds):
        difficulty = [random.gauss(-0.4, 1.2) for _ in range(tasks)]
        def arm(shift):
            return [sum(random.random() < 1 / (1 + math.exp(-(d + shift))) for _ in range(seeds)) for d in difficulty]
        a, b, c = arm(0), arm(gain_b), arm(gain_c)
        c_minus_a = [x - y for x, y in zip(c, a)]
        b_minus_a = [x - y for x, y in zip(b, a)]
        if p_above(c_minus_a) <= LEVEL:
            go += 1
        elif p_above([-d for d in c_minus_a]) <= LEVEL and p_above([-d for d in b_minus_a]) <= LEVEL:
            stop += 1
    return go / rounds, stop / rounds


print("tasks seeds  true effect            GO    STOP  NO DIFFERENCE")
for tasks, seeds in ((24, 2), (24, 3), (36, 2), (36, 3)):
    for name, gain in (("none", 0), ("+10 points", 0.45), ("+20 points", 0.9), ("-10 points", -0.45)):
        go, stop = simulate(tasks, seeds, gain, gain)
        print(f"{tasks:5} {seeds:5}  {name:20} {go:6.2f} {stop:6.2f} {1 - go - stop:6.2f}")
