# Confirmation split: candidate pool

This report records the candidate pool of the confirmation split of the ATLAS 4.0 evaluation.
The pool is in work. This revision covers parts 1 to 3 of 7: the branch, the limit rule, 55 short candidates, 60 medium candidates and 30 long candidates.
The report gives counts only. It names no task and shows no task text and no check output.
The [task specification](../project/task-specification-4.0.md) defines the task form, the size groups and the controls.

## Private source

| Item | Value |
| --- | --- |
| Repository | `inferstep/atlas-heldout` (private) |
| Branch | `confirmation-split` |
| Commit | `ca782c49419df43dd55106d3b409e6aa4f441505` |
| SHA-256 of `suite.json` | `6003317f0f680a4c7a91df0a528423f454c95b7c41096a336020365e378ddbf6` |
| Harness commit for the controls | `57a091eb3c178bd47d461c0b443981c131089aae` |
| Grading image | `sha256:f7282cbc9ef2c77d80cfa0a62a5c3b624d200d3556db37c0c5c2b6525613b46b` |

The branch has no common commit with the branches `main` and `dev-split` of that repository.
The grading image is the image of the [development split](phase0-development-split.md).
The files of `scripts/eval` are the same at the harness commit of part 1, `780fbc8a04c8a8a896467424a3fe824622f330b8`.

## Candidates and limits

| Size group | Candidates now | Planned candidates | Model calls per run | Total tokens per run |
| --- | ---: | ---: | ---: | ---: |
| Short | 55 | 55 | 9 | 75,000 |
| Medium | 60 | 60 | 16 | 155,000 |
| Long | 30 | 85 | 30 | 340,000 |

Of the 85 planned long candidates, 25 are session scripts.
The 30 long candidates of part 3 each have one message, so none of them is a session script.
A session script is a long task with more than one message in one client session.
The limit rule gives each size group the limits of the development split.

Each short candidate has one obligation and one message.
Each medium candidate has one message and one to four obligations.
Each long candidate has one message and three to five obligations.

| Runtime | Short | Medium | Long | All |
| --- | ---: | ---: | ---: | ---: |
| Python | 25 | 20 | 10 | 55 |
| Go | 15 | 20 | 10 | 45 |
| Node | 15 | 20 | 10 | 45 |

| Obligations of a medium candidate | Candidates |
| --- | ---: |
| 1 | 29 |
| 2 | 8 |
| 3 | 20 |
| 4 | 3 |

Of the 31 medium candidates with more than one obligation, 10 are Python, 12 are Go and 9 are Node.

| Obligations of a long candidate | Candidates |
| --- | ---: |
| 3 | 3 |
| 4 | 24 |
| 5 | 3 |

Of the 3 long candidates with three obligations, 2 are Python and 1 is Go. The 3 long candidates with five obligations are Node.

## Text to read

| Item | Value |
| --- | --- |
| Tokenizer name | `gemma-4-12b-it-Q4_K_M.gguf` |
| SHA-256 of the tokenizer file | `b755a8cdd435e972c50958d04a6818d30bb8c5a03550b64ba5a7d1c4cd1dc18e` |

| Item | Short | Medium | Long |
| --- | ---: | ---: | ---: |
| Smallest count | 418 | 9,610 | 34,402 |
| Median count | 1,617 | 13,412 | 37,875.5 |
| Largest count | 4,800 | 26,319 | 40,896 |
| Border of the size group | below 8,192 | 8,192 to 32,768 | above 32,768 |
| Range that this branch allows | below 8,192 | 8,500 to 32,000 | 34,000 to 65,000 |

The tokenizer is the tokenizer of the engine's model file. The engine counted the tokens on a CPU, with no start token.
The count of a task is the sum of its starting files that the task form lists as files to read. Each file counts one time.
All starting files of each short task together are also below 8,192 tokens.
All starting files of each medium task together are at most 32,768 tokens.
Each starting file of each long task has at most 4,096 tokens. The largest starting file of the long group has 3,799 tokens.
Each long task lists from 28 to 58 files to read.
A new count of all 145 candidates gave the same count as the task form of each candidate.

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

| Count of the text to read | Long candidates |
| --- | ---: |
| 34,000 to 35,999 | 4 |
| 36,000 to 37,999 | 12 |
| 38,000 to 39,999 | 12 |
| 40,000 and above | 2 |

## Controls

The command `python3 scripts/eval/driver.py check` ran on the private commit with the grading image. It passed.
That command runs the reference answer, the wrong answer and the untouched starting files of each candidate.
The audit tool on the private branch ran the same three controls and the control with a decimal point.
It also checked the result lines of each control.

| Control | Required result | Short candidates | Medium candidates | Long candidates |
| --- | --- | ---: | ---: | ---: |
| Reference answer | Pass | 55 of 55 | 60 of 60 | 30 of 30 |
| Wrong answer | Fail | 55 of 55 | 60 of 60 | 30 of 30 |
| Untouched starting files | Fail | 55 of 55 | 60 of 60 | 30 of 30 |
| First line of the wrong-answer result names the missed obligation | Yes | 55 of 55 | 60 of 60 | 30 of 30 |
| One result line for each obligation | Yes | 55 of 55 | 60 of 60 | 30 of 30 |
| The wrong answer misses exactly one obligation and meets each other one | Yes | not applicable | 31 of 31 | 30 of 30 |
| Reference answer with a decimal point | Pass | 16 of 16 | 24 of 24 | 21 of 21 |

The row on one missed obligation counts the medium candidates with more than one obligation and all long candidates.
The wrong answer of each of the 30 long candidates ignores the early fact. It misses the obligation that needs the fact.
The other 39 short candidates, 36 medium candidates and 9 long candidates have no control with a decimal point. Each one records its reason:

| Reason | Short candidates | Medium candidates | Long candidates |
| --- | ---: | ---: | ---: |
| The language gives the number a whole-number type | 21 | 28 | 7 |
| The check compares no number | 12 | 5 | 1 |
| The request sets the written form of the number | 6 | 3 | 1 |

The audit tool checks the task form of each candidate.
Each of the 145 forms has every key of section 1 of the task specification, with its type.
Each medium form has the size group `medium`, at least one obligation and the limits of the medium group.
Each long form has the size group `long` and the limits of the long group.
It has at least three files to read and at least three obligations, each from message 1.
Its early fact has three parts that are not empty: the fact in one sentence, the early step and the later step.
The early step names a file to read, and the later step names an obligation.
No long candidate has a folder of later messages.
In part 3 the audit tool got these checks of the long form, and the authoring rules of the branch got a section on long tasks.

The checklist of section 9 of the task specification holds for each of the 145 candidates, except its last item.
That item asks if the task is ready for calibration. The pool is not frozen, so no candidate is ready yet.

### Blind control

This control is not in the task specification. It tests whether a request gives enough to pass its check.
A second solver got only the request and the starting files of each candidate. It did not see the check or the reference answer.
The grading image graded each result.

| Result | Short candidates | Medium candidates | Long candidates |
| --- | ---: | ---: | ---: |
| The result passed | 53 | 60 | 30 |
| The result failed, and the cause was a fault of the solver | 1 | 0 | 0 |
| The result failed, and the cause was a rule document that contradicted itself | 1 | 0 | 0 |

For the short group, the author corrected the rule document of the last candidate. Its three controls then passed again.
For the medium group, 13 solver sessions solved the 60 candidates. No solver session was an author session.
Each solver listed the points of its requests that it found unclear.
One note showed an example in a starting document that a reader could take in two ways.
The author made that sentence clear. The audit of that candidate then passed again.
The blind result of that candidate passed before the change.
The private branch holds a record of the medium blind control with counts only, in `records/blind-control-medium.md`.
For the long group, 15 solver sessions solved the 30 candidates, two candidates for each session. No solver session was an author session.
Each solver listed the points of its requests that it found unclear. No note showed a fault of a request or of a starting document.
So no long candidate changed after the blind control.
The private branch holds a record of the long blind control with counts only, in `records/blind-control-long-part3.md`.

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

These decisions are new in part 3:

- **Long range.** The options were the whole size group, above 32,768 tokens, or a range inside it. The choice is 34,000 to 65,000 tokens, which the work item of this part sets. A small change of a starting file then does not move a task out of its size group.
- **Size of each starting file of a long task.** The options were no limit or at most 4,096 tokens for each file. The choice is at most 4,096 tokens, which the work item of this part sets. The text of a long task is then in many files, and a solver must find the files that the work needs.
- **Obligations of a long task.** The options were exactly three obligations for each task or a mix of three or more. Section 4 of the task specification requires several constraints, and decision 4 of the specification makes that three or more. The choice is three to five obligations, each from message 1. 24 candidates have four obligations.
- **Early fact.** The options were a fact in the request or a fact in a starting file only. The choice is a fact in a starting file only, because decision 16 of the task specification requires it. The request does not state the fact. The check of one obligation fails a result that ignores the fact.
- **General conditions of a request.** The options were an obligation for each condition of the request or no obligation for general conditions. The choice is no obligation for general conditions. Each of the 30 long requests asks for at least one general condition: only the standard library, no change of the documents, or tests that pass. Such a condition applies to careful work in any task. The obligations measure the change that the request asks for. The grading image has no network and no extra packages.
- **Long language mix.** The options were the mix of the short group or an equal mix. The choice is 10 candidates for each runtime. Each runtime then has at least 8 long candidates, which the work item requires.
- **Long subjects.** The choice of part 2 applies: no repeated subject. The author of this report gave each author two subjects from one list of 30. It read the opening of all 145 requests again and found no repeated subject.
- **Time limit of a long check.** The choice of part 2 applies. 20 long checks have 120 seconds, and 10 have from 300 to 720 seconds.
- **Long authors.** The options were one author session or more. Fifteen author sessions wrote two candidates each, and each had its own subjects. Some author sessions used helper sessions of the same model for parts of their work. An earlier attempt at this part lost its files. No file of that attempt is in the pool, and the authors wrote all 30 candidates again.

## Not checked

- No model of the evaluation ran a candidate. No calibration run and no run of an ATLAS arm exists. The difficulty of each candidate is not measured.
- Calibration is part 7. It selects the tasks of the split from the pool.
- The pool is not frozen. The content of a candidate can change until the freeze in part 6.
- Some listed files to read are examples or tests that a solver can possibly skip. The count is then higher than the text that a solver must read.
- Some medium authors added a sample file, a test or a worked example to reach a planned size. Each such file is realistic, but no tool shows that a solver needs it.
- The blind control used a solver of the same model family as the authors. It does not show that a different solver reads each request the same way.
- The brief of the blind solver told it to read only its own task folders. Three long solvers listed the names in a folder outside their own task folders, one or two times. One long solver wrote one output file outside its project folder. Each of them reported that it opened no file of another task.
- Each blind solver chose an answer for some points that it found unclear. Each result passed, but a solver that chooses differently can possibly fail.
- No second person read the checks.
- The wrong-answer control of some candidates fails many hidden cases. Such a control does not show that the check finds a near miss.
- Each long wrong answer misses the obligation of the early fact. No control shows that the check of each other long obligation fails a near miss.
- Some medium authors tested near misses with changed copies of the reference answer. This report does not count them, and not each candidate had them.
- The long candidates use only the lower part of the long range. The largest count is 40,896 tokens. No candidate tests a text from 41,000 to 65,000 tokens.
- 13 of the 30 early facts give the start of a year, of a season or of a day. The kind of early fact thus varies less than the subjects.
- No obligation tests a general condition of a request. A solver that breaks such a condition can still pass, if it meets each obligation.
- One long request asked for a change that no obligation tested. Its author removed that part of the request.
- The other 55 candidates do not exist yet. They are all long, and 25 of them are session scripts.
