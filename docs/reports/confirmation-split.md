# Confirmation split: candidate pool

This report records the candidate pool of the confirmation split of the ATLAS 4.0 evaluation.
The pool is in work. This revision covers part 1 of 7: the branch, the limit rule and 55 short candidates.
The report gives counts only. It names no task and shows no task text and no check output.
The [task specification](../project/task-specification-4.0.md) defines the task form, the size groups and the controls.

## Private source

| Item | Value |
| --- | --- |
| Repository | `inferstep/atlas-heldout` (private) |
| Branch | `confirmation-split` |
| Commit | `dc606bb1f381e20d368cc8c6aa79e469d548d7a2` |
| SHA-256 of `suite.json` | `9bcae3c1e11b31601d705eb3f14a73b4438919ca738ad24e8115ea3fd42ba259` |
| Harness commit for the controls | `780fbc8a04c8a8a896467424a3fe824622f330b8` |
| Grading image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

The branch has no common commit with the branches `main` and `dev-split` of that repository.
The grading image is the image of the [development split](phase0-development-split.md).

## Candidates and limits

| Size group | Candidates now | Planned candidates | Model calls per run | Total tokens per run |
| --- | ---: | ---: | ---: | ---: |
| Short | 55 | 55 | 9 | 75,000 |
| Medium | 0 | 60 | 16 | 155,000 |
| Long | 0 | 85 | 30 | 340,000 |

Of the 85 planned long candidates, 25 are session scripts.
A session script is a long task with more than one message in one client session.
The limit rule gives each size group the limits of the development split.

Each short candidate has one obligation and one message.
The Python runtime has 25 candidates, the Go runtime has 15 and the Node runtime has 15.

## Text to read

| Item | Value |
| --- | --- |
| Tokenizer name | `gemma-4-12b-it-Q4_K_M.gguf` |
| SHA-256 of the tokenizer file | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |
| Smallest count | 418 |
| Median count | 1,617 |
| Largest count | 4,800 |
| Border of the short group | below 8,192 |

The tokenizer is the tokenizer of the engine's model file. The engine counted the tokens on a CPU, with no start token.
The count of a task is the sum of its starting files that the task form lists as files to read. Each file counts one time.
All starting files of each task together are also below 8,192 tokens.

| Count of the text to read | Candidates |
| --- | ---: |
| Below 1,500 | 19 |
| 1,500 to 3,999 | 24 |
| 4,000 and above | 12 |

## Controls

The command `python3 scripts/eval/driver.py check` ran on the private commit with the grading image. It passed.

| Control | Required result | Candidates with that result |
| --- | --- | ---: |
| Reference answer | Pass | 55 of 55 |
| Wrong answer | Fail | 55 of 55 |
| Untouched starting files | Fail | 55 of 55 |
| First line of the wrong-answer result names the missed obligation | Yes | 55 of 55 |
| One result line for the obligation | Yes | 55 of 55 |
| Reference answer with a decimal point | Pass | 16 of 16 |

The other 39 candidates have no control with a decimal point. Each one records its reason:

| Reason | Candidates |
| --- | ---: |
| The language gives the number a whole-number type | 21 |
| The check compares no number | 12 |
| The request sets the written form of the number | 6 |

An audit tool on the private branch checks the task form of each candidate.
Each of the 55 forms has every key of section 1 of the task specification, with its type.

### Blind control

This control is not in the task specification. It tests whether a request gives enough to pass its check.
A second solver got only the request and the starting files of each candidate. It did not see the check or the reference answer.
The grading image graded each result.

| Result | Candidates |
| --- | ---: |
| The result passed | 53 |
| The result failed, and the cause was a fault of the solver | 1 |
| The result failed, and the cause was a rule document that contradicted itself | 1 |

The author corrected the rule document of the last candidate. Its three controls then passed again.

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

## Not checked

- No model of the evaluation ran a candidate. No calibration run and no run of an ATLAS arm exists. The difficulty of each candidate is not measured.
- Calibration is part 7. It selects the tasks of the split from the pool.
- The pool is not frozen. The content of a candidate can change until the freeze in part 6.
- Some listed files to read are examples or tests that a solver can possibly skip. The count is then higher than the text that a solver must read.
- The blind control used a solver of the same model family as the authors. It does not show that a different solver reads each request the same way.
- No second person read the checks.
- The wrong-answer control of some candidates fails many hidden cases. Such a control does not show that the check finds a near miss.
- The other 145 candidates do not exist yet: 60 medium and 85 long. Of the long ones, 25 are session scripts.
