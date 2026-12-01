"""Power of the proof run (Part 7, section 7.7), by simulation.

Each task has its own difficulty. Each arm runs each task with the same number of seeds.
The result of one experiment is "gain shown" when the 95 % interval of the mean
difference by task is above zero. Run: python3 proofsim.py
"""
import math
import random
import statistics

random.seed(7)
ROUNDS = 2000


def delivered(difficulty, shift, seeds):
    chance = 1 / (1 + math.exp(-(difficulty + shift)))
    return sum(random.random() < chance for _ in range(seeds))


def power(tasks, seeds, shift):
    shown = 0
    for _ in range(ROUNDS):
        differences = []
        for _ in range(tasks):
            difficulty = random.gauss(-0.4, 1.2)  # the bare arm delivers about 40 %
            bare = delivered(difficulty, 0, seeds)
            atlas = delivered(difficulty, shift, seeds)
            differences.append((atlas - bare) / seeds)
        mean = statistics.mean(differences)
        error = statistics.stdev(differences) / math.sqrt(tasks)
        if mean - 1.96 * error > 0:
            shown += 1
    return shown / ROUNDS


print("tasks  no gain  +5 points  +10 points  +15 points")
for tasks in (70, 120, 160):
    rates = [power(tasks, 3, shift) for shift in (0, 0.225, 0.45, 0.68)]
    print(f"{tasks:5}  " + "  ".join(f"{rate:9.2f}" for rate in rates))
