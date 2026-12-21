# ADR 0027: Prospective mechanism elimination and integrated testing rules

Status: Accepted 2026-12. RFC: #1758

Amended 2026-12-20: rule 1 and the second consequence give the switch policy of the project owner.
The project owner ended the comment period of RFC #1758 early on 2026-12-21.

## Context
[ADR 0024](0024-a-mechanism-needs-a-measured-gain.md) requires a measured gain before a mechanism
enters release 4.0. Under ADR 0024, each GATED mechanism is tested alone, and the project deletes a
mechanism after a `No difference` result when no repairable defect is found.

A review of the research strategy showed two problems with that consequence:

- A registered round of 216 runs has low statistical power for single-mechanism gains. A simulation
  in the review found that a 216-run round detects a true gain of +5 percentage points in about 4
  of 10 cases. It detects a mechanism that helps only with a partner in about 1 of 20 cases when
  tested alone.
- Intermediate replay metrics (proxy numbers) have stopped mechanisms that those proxy numbers
  could not admit.

Because of these two problems, automatic deletion after `No difference` or after a proxy check can
remove useful mechanisms before the project tests them together.

On 2026-12-20, the project owner approved four prospective rule changes to ADR 0024. The project
owner also instructed the project to set and document the smallest useful gain before applying the
new removal rule. Following [ADR 0026](0026-atlas-runs-no-code-of-the-model.md), comments on this
record came after the decision of the project owner. The project owner ended the comment period
early on 2026-12-21. See the [closing comment on RFC #1758](https://github.com/inferstep/ATLAS/issues/1758#issuecomment-7925427671).
Comments can improve the wording and the consequences. A change of the decision needs a later record.

## Decision
This record narrows [ADR 0024](0024-a-mechanism-needs-a-measured-gain.md) prospectively for every
test registered after this record merges on `dev`.

### Four prospective rules

1. **No difference keeps the mechanism off and eligible.** When a registered test gives
   `No difference`, the project does not delete the mechanism. The mechanism stays off behind its
   switch. Continuous integration (CI) continues to test the switch in both positions. The
   mechanism stays eligible for an integrated test. This rule broadens ADR 0024's single-mechanism
   test rule prospectively: the project may evaluate multiple mechanisms together and then run
   ablation or screening tests to isolate their effects. Gate G3's release rule stays intact: no
   disabled mechanism ships in release 4.0.0, while preserving ADR 0024's exception for the flag
   of a V3 pipeline stage. The switch policy of the project owner of 2026-12-20 applies:
   "Inconclusive mechanisms may remain disabled during research and integrated evaluation.
   Unvalidated mechanisms must be excluded from the production runtime at release, while
   preserving worthwhile research implementations and reproducibility outside that runtime."
   Before the code of such a mechanism leaves the release branch, the last commit of `dev` that
   holds it gets the tag `research/4.0/<mechanism>`. The
   [pipeline inventory](../reports/4.0/pipeline-inventory.md) names the tag and the result pages.
   Each registered result stays reproducible by its registration: the commit, the SHA-256 of the
   model file, the image digest and the seeds
   ([registered artifacts](../reports/4.0/registered-artifacts.md)).
2. **Removal requires measured Harm or exclusion of the smallest useful gain.** The project removes
   a mechanism only in two cases:
   - **Measured Harm:** delivery is below the baseline by the registered paired sign-change test
     (`p <= 0.10`). The mechanism must act in four or more tasks, in delivered or undelivered runs.
     Cause search must find no repairable defect, or a repaired test must give Harm again.
   - **Exclusion of both smallest useful gains:** a valid registered live round (not `No result`
     and not `Not tested`) runs with all required partner mechanisms built and active. The
     mechanism must act in four or more tasks. The round computes 95 % two-sided task-level
     bootstrap intervals for both measures defined below. Both upper bounds must lie strictly below
     the smallest useful gains: strictly below **+3.0 percentage points** on mean task delivery
     rate difference AND strictly below **+5.0 %** on relative change in delivered runs for each
     GPU hour. Cause search must find no repairable defect, or a repaired test must repeat the
     result.

   Both project-owner exceptions in ADR 0024 stay intact. No rule automatically deletes the turn
   verifier ([ADR 0018](0018-the-turn-verifier.md)) or a stage of the V3 pipeline
   ([ADR 0017](0017-one-turn-is-one-v3-run.md)). Only the project owner decides to remove them.
3. **A proxy number stops a mechanism only by a rule that could also admit it.** A proxy number is
   any intermediate metric or replay score that is not delivered tasks or delivered tasks for each
   GPU hour. For any mechanism whose entry rule is a live delivery or efficiency test, a proxy
   number cannot stop or delete the mechanism. Replays on stored records check correctness, harm
   and testing priority only. Only an observe-only mechanism whose entry rule is itself a replay
   rule (ADR 0024, item 4) can be stopped by that replay rule.
4. **The project measures the chance rate.** In a separate work item, the project runs the exact
   same configuration two times on the same tasks with the same seeds. This measurement calibrates
   run-to-run noise for future experiment sizing.

### Smallest useful gain

Under the project owner's order of 2026-12-20, this record sets the smallest useful gain one time
with its statistical justification and its meaning for a user in real work. These two values are
practical product-value thresholds. They do not depend on the chance-rate measurement, they apply
prospectively as soon as this record merges on `dev`, and a later ADR is required to change them.

- **Delivered tasks (mean task delivery rate difference, ON minus OFF): +3.0 percentage points
  (+0.03).** For each task, compute the delivery rate across all scheduled seeds in the ON arm and
  subtract the delivery rate in the OFF arm. Average those paired task differences across all tasks
  in the suite.
  - *Real-world user value:* A +3.0 percentage point gain means about 3 more completed tasks in every
    100 coding sessions, or roughly 1 extra completed task every 33 sessions. Decision D5 in the
    4.0 plan (Part 7, section 7.12) sets +5.0 percentage points as the whole-product release floor
    and notes that +2 percentage points is invisible in daily work. Setting one mechanism's floor
    at +3.0 percentage points sits above what a user cannot notice, leaves room for mechanisms to
    combine toward the +5.0 point release floor, and pays for the maintenance cost of keeping the
    mechanism in release 4.0.0.
  - *Statistical justification:* On a 36-task suite, +3.0 percentage points is about 1.08 full
    tasks across the suite. Rule 2 eliminates a mechanism only when the 95 % two-sided task-level
    bootstrap upper bound lies strictly below +3.0 percentage points. By definition of a 95 %
    two-sided interval, when the true gain is at or above the smallest useful gain, the upper
    bound falls below that gain in about 2.5 % of rounds. The separate chance-rate measurement
    checks the run-to-run noise.
- **Delivered tasks for each GPU hour (relative change in `delivered runs / total GPU hours`, ON
  compared with OFF): +5.0 % (ratio `1.05`).** For each arm, divide total delivered runs by total
  GPU hours across all scheduled runs in the sample, matching
  [the evaluation harness definition](../../scripts/eval/README.md#measures). Compute the relative
  change as `(ON_rate / OFF_rate) - 1`.
  - *Real-world user value:* A +5.0 % gain means the user's local GPU finishes 5 % more tasks per
    hour of compute, or saves about 5 % of GPU time for the same number of finished tasks.
  - *Statistical justification:* This relative ratio is scale-invariant across suites and graphics
    cards. Over the calibrated baseline delivery range of 20 % to 60 % (Part 7, section 7.4), a
    +3.0 percentage point delivery gain equals a +5.0 % (at 60 %) to +15.0 % (at 20 %) relative
    increase at equal GPU time. A +5.0 % floor matches the +3.0 point delivery floor at a 60 %
    baseline and sits at the 5 % compute-cost guard in
    [the generated-token budget check](../reports/4.0/generated-token-budget.md#the-rule), where
    5 % of about 40 delivered runs is 2 runs and sits below the paired test's detection floor.

### Bootstrap interval definition

To apply Rule 2, each registered live round computes 95 % two-sided percentile bootstrap intervals
(2.5th and 97.5th percentiles) by resampling whole paired tasks with replacement:

1. Resample paired tasks (keeping all seeds of each sampled task together in both the ON and OFF
   arms) using a draw count and a fixed random seed registered before the first scored run.
2. In each bootstrap draw, compute the mean task delivery rate difference (ON minus OFF) and the
   relative change in `delivered runs / total GPU hours` (ON compared with OFF).
3. If any draw has zero OFF deliveries or zero total GPU hours in either arm, the efficiency ratio
   is undefined for that draw. Rule 2 does not trigger removal when the efficiency interval cannot
   be formed cleanly.

### Prospective scope and earlier results

- This record is **prospective**. Every test registered before this record merges keeps its
  registered rules, thresholds, consequences and conclusions. No earlier registration, result page
  or conclusion is rewritten.
- Any mechanism whose earlier result was `No difference`, `Not tested` or `No result`, or any
  mechanism that a proxy number stopped, stays off behind its switch and is eligible for an
  integrated test. The earlier registration, result page and conclusion stay as written; code that
  is already deleted stays deleted, while code that is not yet deleted is not deleted by the
  earlier consequence and stays off behind its switch.
- Compiling the list of those eligible mechanisms belongs to the follow-up plan update work item.
  This record deletes no code and restores no deleted code.

The options that lost:

- Keep ADR 0024's automatic deletion after `No difference`. A 216-run round lacks power for
  moderate single-mechanism gains and for partner-dependent mechanisms, so automatic deletion
  discards useful work.
- Delay setting the smallest useful gain until the chance-rate measurement finishes. The smallest
  useful gain expresses product value rather than run-to-run noise, so deferring it would block
  Rule 2 without changing the product floor.
- Let proxy numbers reject live-gated mechanisms. A proxy number can diverge from delivered tasks
  and create a one-sided gate that rejects mechanisms it cannot admit.

Part 4, section 4.5, defines the research entry rule. Part 5, section 5.1, gives the rules for an
experiment. Part 7, sections 7.4 and 7.12, give the calibrated baseline range and Decision D5.
Part 8, sections 8.2 and 8.3, give the gate conditions and the rules for a failed gate.
[Request for comment #1758](https://github.com/inferstep/ATLAS/issues/1758)

## Consequences
- New rounds registered after this record merges report both 95 % two-sided task-level bootstrap
  intervals alongside the paired sign-change test. See
  [the registered run rules](../../scripts/eval/README.md#registered-run-rules).
- Mechanisms with `No difference` remain in the repository behind switches, and CI tests both
  positions. Integrated evaluation and ablation decide whether each mechanism enters release 4.0.0.
  A mechanism that is not validated at the release is excluded from the production runtime. The
  tag `research/4.0/<mechanism>` keeps its implementation, and its registration keeps its result
  reproducible (rule 1).
- Proxy replays inform debugging, harm checks and test ordering without removing mechanisms that
  require a live test to enter.
- Earlier registrations, thresholds, result pages and historical conclusions stay unchanged.
- No product code, workflow or registered protocol changes in this record.
