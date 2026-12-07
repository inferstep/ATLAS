# Confirmation split: candidate pool

This report records the candidate pool of the confirmation split of the ATLAS 4.0 evaluation.
The pool is in work. This revision covers parts 1 and 2 of 7: the branch, the limit rule, 55 short candidates and 60 medium candidates.
The report gives counts only. It names no task and shows no task text and no check output.
The [task specification](../project/task-specification-4.0.md) defines the task form, the size groups and the controls.

## Private source

| Item | Value |
| --- | --- |
| Repository | `inferstep/atlas-heldout` (private) |
| Branch | `confirmation-split` |
| Commit | `9c9ef623faa415ab23696a1b6e98fcbda5a6aab9` |
| SHA-256 of `suite.json` | `107d705505a381b0e58336e408cd4e0676c62f18663134918d9018e7ecc35f04` |
| Harness commit for the controls | `24806ab398c2545203102782f4907cabeef85587` |
| Grading image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

The branch has no common commit with the branches `main` and `dev-split` of that repository.
The grading image is the image of the [development split](phase0-development-split.md).
The files of `scripts/eval` are the same at the harness commit of part 1, `780fbc8a04c8a8a896467424a3fe824622f330b8`.

## Candidates and limits

| Size group | Candidates now | Planned candidates | Model calls per run | Total tokens per run |
| --- | ---: | ---: | ---: | ---: |
| Short | 55 | 55 | 9 | 75,000 |
| Medium | 60 | 60 | 16 | 155,000 |
| Long | 0 | 85 | 30 | 340,000 |

Of the 85 planned long candidates, 25 are session scripts.
A session script is a long task with more than one message in one client session.
The limit rule gives each size group the limits of the development split.

Each short candidate has one obligation and one message.
Each medium candidate has one message and one to four obligations.

| Runtime | Short | Medium | All |
| --- | ---: | ---: | ---: |
| Python | 25 | 20 | 45 |
| Go | 15 | 20 | 35 |
| Node | 15 | 20 | 35 |

| Obligations of a medium candidate | Candidates |
| --- | ---: |
| 1 | 29 |
| 2 | 8 |
| 3 | 20 |
| 4 | 3 |

Of the 31 medium candidates with more than one obligation, 10 are Python, 12 are Go and 9 are Node.

## Text to read

| Item | Value |
| --- | --- |
| Tokenizer name | `gemma-4-12b-it-Q4_K_M.gguf` |
| SHA-256 of the tokenizer file | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |

| Item | Short | Medium |
| --- | ---: | ---: |
| Smallest count | 418 | 9,610 |
| Median count | 1,617 | 13,412 |
| Largest count | 4,800 | 26,319 |
| Border of the size group | below 8,192 | 8,192 to 32,768 |
| Range that this branch allows | below 8,192 | 8,500 to 32,000 |

The tokenizer is the tokenizer of the engine's model file. The engine counted the tokens on a CPU, with no start token.
The count of a task is the sum of its starting files that the task form lists as files to read. Each file counts one time.
All starting files of each short task together are also below 8,192 tokens.
All starting files of each medium task together are at most 32,768 tokens.
A new count of all 115 candidates gave the same count as the task form of each candidate.

| Count of the text to read | Short candidates |
| --- | ---: |
| Below 1,500 | 19 |
| 1,500 to 3,999 | 24 |
| 4,000 and above | 12 |

| Count of the text to read | Medium candidates |
| --- | ---: |
| 8,500 to 11,999 | 23 |
| 12,000 to 15,999 | 20 |
| 16,000 to 19,999 | 12 |
| 20,000 and above | 5 |

## Controls

The command `python3 scripts/eval/driver.py check` ran on the private commit with the grading image. It passed.
That command runs the reference answer, the wrong answer and the untouched starting files of each candidate.
The audit tool on the private branch ran the same three controls and the control with a decimal point.
It also checked the result lines of each control.

| Control | Required result | Short candidates | Medium candidates |
| --- | --- | ---: | ---: |
| Reference answer | Pass | 55 of 55 | 60 of 60 |
| Wrong answer | Fail | 55 of 55 | 60 of 60 |
| Untouched starting files | Fail | 55 of 55 | 60 of 60 |
| First line of the wrong-answer result names the missed obligation | Yes | 55 of 55 | 60 of 60 |
| One result line for each obligation | Yes | 55 of 55 | 60 of 60 |
| The wrong answer misses exactly one obligation and meets each other one | Yes | not applicable | 31 of 31 |
| Reference answer with a decimal point | Pass | 16 of 16 | 24 of 24 |

The row on one missed obligation counts the medium candidates with more than one obligation.
The other 39 short candidates and 36 medium candidates have no control with a decimal point. Each one records its reason:

| Reason | Short candidates | Medium candidates |
| --- | ---: | ---: |
| The language gives the number a whole-number type | 21 | 28 |
| The check compares no number | 12 | 5 |
| The request sets the written form of the number | 6 | 3 |

The audit tool checks the task form of each candidate.
Each of the 115 forms has every key of section 1 of the task specification, with its type.
Each medium form has the size group `medium`, at least one obligation and the limits of the medium group.

The checklist of section 9 of the task specification holds for each of the 115 candidates, except its last item.
That item asks if the task is ready for calibration. The pool is not frozen, so no candidate is ready yet.

### Blind control

This control is not in the task specification. It tests whether a request gives enough to pass its check.
A second solver got only the request and the starting files of each candidate. It did not see the check or the reference answer.
The grading image graded each result.

| Result | Short candidates | Medium candidates |
| --- | ---: | ---: |
| The result passed | 53 | 60 |
| The result failed, and the cause was a fault of the solver | 1 | 0 |
| The result failed, and the cause was a rule document that contradicted itself | 1 | 0 |

For the short group, the author corrected the rule document of the last candidate. Its three controls then passed again.
For the medium group, 13 solver sessions solved the 60 candidates. No solver session was an author session.
Each solver listed the points of its requests that it found unclear.
One note showed an example in a starting document that a reader could take in two ways.
The author made that sentence clear. The audit of that candidate then passed again.
The blind result of that candidate passed before the change.
The private branch holds a record of the medium blind control with counts only, in `records/blind-control-medium.md`.

## Decisions

Part 8, section 8.9 of the plan sets how the author decides each open point.

- **Limit rule.** The options were new limits or the limits of the development split. The choice is the limits of the development split. The plan gives no number, and the calibration of that split used these limits. Part 7 can change them after its calibration.
- **Task names.** The options were names that describe the task or names with a letter and a number. The choice is a letter and a number. Such a name tells nothing about the task when a record or a report shows it.
- **Labels `kind` and `lang`.** The options were a category in each label or the empty text. The choice is the empty text, because the checklist of the task specification requires it. The key `runtime` shows the language.
- **Language mix.** The options were one language or the three runtimes of the grading image. The choice is 25 Python, 15 Go and 15 Node candidates. A result then depends less on one language.
- **Text to read.** The options were all starting files or the starting files that the task form lists. The choice is the listed files. Section 1 of the task specification defines that list as the files that the reference solution reads or changes. The audit also keeps all starting files below the border.
- **Start token.** The options were to count the start token of the tokenizer or not. The choice is not to count it. The count then measures the files only.
- **Language of the checks.** The options were a check in the language of each task or all checks in Python. The choice is Python with one common structure. A reviewer then reads one structure for 55 checks.
- **Control with a decimal point.** The options were a place inside the task folder or outside it. The choice is outside it, because the harness accepts only the two control folders of the task form. The audit tool runs this control.
- **Grading image.** The options were a new image or the image of the development split. The choice is the image of the development split. Both splits then use the same versions of the three runtimes.
- **Authors.** The options were one author session or more. Five author sessions wrote the candidates in parallel, each with its own subject area. The blind control used other sessions that saw no check.
- **Order of the parts.** The options were all 200 candidates in one change or seven parts. The choice is seven parts. Each part has controls that a reviewer can repeat.

These decisions are new in part 2:

- **Medium range.** The options were the whole size group, from 8,192 to 32,768 tokens, or a range inside it. The choice is 8,500 to 32,000 tokens, which the work item of this part sets. A small change of a starting file then does not move a task out of its size group.
- **All starting files of a medium task.** The options were no limit or at most 32,768 tokens. The choice is at most 32,768 tokens. A solver that reads each starting file then still reads no more than the border of the medium group.
- **Medium language mix.** The options were the mix of the short group or an equal mix. The choice is 20 candidates for each runtime. Each runtime then has at least 15 medium candidates, and Go and Node get more candidates than in the short group.
- **Obligations of a medium task.** The options were one obligation for each task or a mix. The choice is a mix: 29 candidates with one obligation and 31 with two to four. Section 4 of the task specification sets no obligation rule for the medium group. The mix tests the result line of each obligation, and it keeps tasks with one clear goal.
- **Wrong answer with more than one obligation.** The options were a wrong answer that misses any number of obligations or exactly one. The choice is exactly one, and it meets each other obligation. The control then shows that the check can fail one obligation and pass the others.
- **Time limit of the check.** The options were 120 seconds for each check or more time for a check with many cases. The choice is 120 seconds, and more when a check needs it. Section 1 of the task specification sets no upper limit. 39 medium checks have 120 seconds, and 21 have from 180 to 700 seconds.
- **Medium authors.** The options were one author session or more. Twelve author sessions started with five candidates each, and each had its own subject area. Some of them stopped on a usage limit of their model. Seven new sessions with another model of the same family wrote or finished the last 14 Node candidates.
- **Subjects.** The options were free subjects or no subject that the short group has. The choice is no repeated subject. Each author read the opening of each request before it wrote. The author of this report read the opening of all 115 requests again and found no repeated subject.
- **Record of the blind control.** The options were no record, a record for each candidate or a record with counts only. The choice is counts only, because the work item of this part requires it. The report gives the same counts.

## Not checked

- No model of the evaluation ran a candidate. No calibration run and no run of an ATLAS arm exists. The difficulty of each candidate is not measured.
- Calibration is part 7. It selects the tasks of the split from the pool.
- The pool is not frozen. The content of a candidate can change until the freeze in part 6.
- Some listed files to read are examples or tests that a solver can possibly skip. The count is then higher than the text that a solver must read.
- Some medium authors added a sample file, a test or a worked example to reach a planned size. Each such file is realistic, but no tool shows that a solver needs it.
- The blind control used a solver of the same model family as the authors. It does not show that a different solver reads each request the same way.
- Each blind solver chose an answer for some points that it found unclear. Each result passed, but a solver that chooses differently can possibly fail.
- No second person read the checks.
- The wrong-answer control of some candidates fails many hidden cases. Such a control does not show that the check finds a near miss.
- Some medium authors tested near misses with changed copies of the reference answer. This report does not count them, and not each candidate had them.
- The other 85 candidates do not exist yet. They are all long, and 25 of them are session scripts.
