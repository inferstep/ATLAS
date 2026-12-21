# The evidence chain: design and baseline count

Date 2026-12-21. [Issue #1769](https://github.com/inferstep/ATLAS/issues/1769).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only.

## Definitions of the baseline count

This section was committed before the count ran. It does not change after that commit.

The count reads the 48 final bare runs of the [v4 calibration](development-split-v4-calibration.md): the 24 v4 tasks, seeds 1 and 2.
A bare run has the client and the engine, and no ATLAS between them. The count reads no grade and no field of a hidden check.

**What the build saw before this commit.** The build saw the published totals of the v4 calibration: 60 of 1,212 work requests carry a meaningful result.
It also saw the totals of the 143 test results behind that number: 54 collected no test, and 58 had a non-zero exit status.
It read no command, no result text and no reply of these runs. It did not see a number that this page defines.

| Term | Definition |
| --- | --- |
| Typed message | A user row that the client did not write itself. The client writes the output-limit row, the row after an interrupted reply, the system update, the summary requests and the checkpoint. |
| Turn | It starts when a new typed message is at the end of the messages of a work request. It ends before the next typed message, or at the end of the run. |
| Applied file change | A result of the client tool `write` or `edit` that is not an error. A file that a shell command writes does not count, because the endpoint cannot see it with certainty. |
| Completion claim | The last reply of a turn with at least one applied file change, when the reply has no tool call and the finish reason `stop`. A reply to a summary request is not a claim. |
| Test result | The first arrival of the result of a shell command that is a test by the frozen [fact 1 rule](client-fact-rules.md#the-signs-of-each-rule). |
| Result with no collected test | A test result that says that no test was found, that the runner is missing, or that the collection stopped with an error. A result of class C6 is also in this group. |
| Meaningful test result | A test result of class C2, C3a or C4 by the [blind classifier](client-test-evidence-reconciliation.md#classes-of-clean-test-observations). The classifier gives a class for each exit status here, as in the v4 calibration. |
| Result that follows the work | A test result after the last applied file change of the turn and before the claim. For a turn with no claim, the limit is the end of the turn. |
| Hidden exit status | The exit status of a command line is the status of its last command. The status is hidden when the part after the last `;`, <code>&#124;</code>, <code>&#124;&#124;</code>, `&` or new line is not a test by the fact 1 rule. Text in quotes and in a here-document does not split the line. |
| Failed check of the chain | A test result after an applied file change of the same turn, with at least one collected test, a last line `Exit code: N` with N above 0, and a status that is not hidden. |

A test result outside the test rule of the classifier has no class. It counts as "not meaningful", and the count gives the number of such results.
A run with no claim has no "first claim". A meaningful result at any place of that run counts as "before the first claim", and the count gives the number of such runs.

The count gives these numbers, each with its numerator and its denominator:

1. runs with at least one meaningful test result before the first completion claim;
2. completion claims that follow a meaningful test result;
3. completion claims that follow a test result of any class with at least one collected test;
4. turns with a change that have no test command after the last change;
5. turns with a change that have a result with at least one collected test after the last change (the measure of the early sign);
6. turns with a failed check of the chain, and runs with at least one.
