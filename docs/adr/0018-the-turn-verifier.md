# ADR 0018: The turn verifier gives a number from 0 to 1

Status: Accepted 2026-12. RFC: #1225

## Context
The endpoint must know when an output is good enough to deliver, and when a turn can end.

- The client cannot give this signal. In the recorded tasks, a pass at the client was there for 3 of
  49 tasks.
- Release 3.x had no signal for the end of a turn. Its checks had jobs for risk, selection and
  decision questions. The Geometric Lens scored candidates.
  [ADR 0014](0014-the-lens-is-removed.md) removes the lens.
- A score from a trained model needs data from benchmark runs. Such a score can fit the benchmark
  and not the work of a user.

## Decision
The turn verifier gives an output a number p from 0 to 1.

1. The verifier scores two kinds of output:
   - a candidate answer of the model, before ATLAS delivers it: a text answer or a tool call;
   - the work of the open turn, after a result of the client arrives.
2. Checked facts decide first, for the work of the turn:
   - A run that checks the work failed after the last change: the turn goes to its next stage, with
     the result as the error. The self-check is not asked.
   - The last change has no run after it: the work cannot be "successful".
   - A run that checks the work passed after the last change, or the turn has no checked fact: the
     self-check gives p.

   Only a run after the last change counts.
3. Then the self-check. The main model gets one question about the output and answers with one
   token. p = P("yes") / (P("yes") + P("no")), from the log-probabilities of that token.
4. The verifier generates no text, and it uses no second model.
5. The verifier is a ready model: no training on benchmark runs and no fit on install.
6. One threshold decides "deliver". It is a field of the model profile.
7. The number p drives three decisions: the route of the turn, the selection among candidates, and
   the end of the turn.
8. The verifier is a mechanism of Level 2. It must show a measured gain
   ([ADR 0024](0024-a-mechanism-needs-a-measured-gain.md)), with one difference: V3 gets its route
   signal from the verifier. So a result "harm" or "no difference" does not delete the verifier.
   That result goes to the project owner. A verifier that does not pass its bench also goes to the
   project owner, because the plan has no second design for the end of a turn.
9. On an engine without log-probabilities, the verifier is off. The record of the turn then says
   "not verified". It never says "pass" for an output that got no score.

The options that lost:

- A pass at the client as the end signal. It is there for too few tasks.
- A small ready encoder model as the scorer. The first test step put each candidate model out.
- Training of our own scorer. It is a last resort, and the plan does not include it.
- The Geometric Lens. See ADR 0014.

Part 3c, section 3c.1, gives the jobs of the 3.x checks. Sections 3c.2 to 3c.6 describe the
verifier and its tests. Part 3, section 3.2, places it at Level 2.
[Request for comment #1225](https://github.com/inferstep/ATLAS/issues/1225)

## Consequences
- The verifier adds no model and no library. It adds one field to the model profile.
- The test before the build ran on 2026-11-17: part 1 passed, and part 2 did not fail.
- Part 3c, section 3c.8, lists the open questions.
- Gate G0 gave NO DIFFERENCE. Gate G0 does not test the verifier. See the
  [Gate G0 report](../reports/p0-5-first-round.md).
- Experiment One of item 2.14 has a written result, and this record is accepted. See the
  [experiment One report](../reports/4.0/verifier-step-screen.md).
- Experiment One failed its rule. In the middle of a task, 32 of 67 bad steps reached the threshold,
  and the rule allowed 20 % at most. So for a tool call after a tool result, p only ranks the
  candidates, and no threshold applies. The result does not change a tool call of a first step or a
  text reply.
