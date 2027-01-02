# Similarity of the sealed confirmation tasks with the development tasks

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This is a control of the sealed tasks. It is not a comparison result and not a result of a confirmation study.

Registered on 2027-01-02, before the first comparison of a sealed task.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.8.

The [confirmation split](../confirmation-split.md) must show how ATLAS works on tasks that its development did not see.
A sealed task that repeats a development task does not show this. So this check compares each sealed task with each development task.
It also says what is known about the training data of the model.

This page gives totals only. It names no task and describes no task. No model and no part of ATLAS ran on a sealed task for this check.

## Terms

- **Sealed tasks:** the 160 tasks of the main set and the 32 tasks of the regression group. The proof run uses them.
- **Development tasks:** the tasks that work on ATLAS could see and use.
- **Block 1:** 24 older sealed tasks that an earlier gate opened. Block 2 is the other half of that older suite. It stays closed, and this check did not open it.
- **Pair:** one sealed task and one development task or block 1 task.
- **Changed copy:** a development task that was changed on purpose, to test the script.
- **Word sequence:** some words or program signs in a row.

## Tasks

All tasks are in a private repository.

| Set | Tag or branch | Commit | Tasks |
| --- | --- | --- | ---: |
| Main set | `confirmation-split-v1` | `3e2642650522c1f360961c2693a7399f107bd87d` | 160 |
| Regression group | `confirmation-split-v1` | the same | 32 |
| Development tasks | `phase0-development-split-v7` | `1d2886a061b8e1713af2d82f5320b1b33e2d48e0` | 60 |
| Development tasks that version 7 replaced | `phase0-development-split-v4-candidates` | `985b34ace0f0a9fa2778f08804f3eab08c62e1b8` | 4 |
| Block 1 | `main` | `50eda04802f126f530d1742d305f77fb8100c8a1` | 24 |

Each task of the development tags of version 1 to version 7 is one of these 64 development tasks. The check uses one text of each task, the newest one.
The 192 sealed tasks and the 88 other tasks give 16,896 pairs.

## Method

A private script compares each pair in five views:

| View | Text |
| --- | --- |
| Subject | The request, the later messages and the documents |
| Code | The program files of the starting folder |
| Template | The request without its names and numbers, and the form of the folders |
| Hidden check | The program that grades the task |
| Reference solution | The files that the correct solution adds or changes |

Each view has two measures from 0 to 1:

1. **Words.** The cosine of the word counts. A rare word counts more than a frequent word. The weights come from the development tasks only. Names in programs are split into words.
2. **Sequences.** The part of the word sequences of the shorter text that the other text also has.
   A sequence has 5 words in text, 16 signs in a program and 12 values in a data file.
   In programs, each name, number and text is replaced by a placeholder first. So a copy with new names still has equal sequences.
   A sequence in more than 5 % of the tasks of a set, and in more than 3 tasks, does not count. It is a shared form.

The script **flags** a pair when one of the ten values reaches its limit. It also counts equal files by their SHA-256, without empty files.

### Limits from the development tasks

The limits come from the 2,016 pairs of development tasks. The script uses the lowest limits that flag at most 1 % of these pairs. They flag 16 pairs, 0.79 %.

| View | Limit for words | Limit for sequences |
| --- | ---: | ---: |
| Subject | 0.213 | 0.050 |
| Code | 0.862 | 0.383 |
| Template | 0.371 | 0.200 |
| Hidden check | 0.401 | 0.050 |
| Reference solution | 0.194 | 0.198 |

Twelve changed copies of development tasks tested these limits. The script had to flag each copy together with its source.

| Kind of change | Copies | Found |
| --- | ---: | ---: |
| New names and numbers | 3 | 3 |
| New subject, same work | 3 | 3 |
| New words in the request and the documents | 3 | 3 |
| Translation from Python to Go or Node | 3 | 3 |

The subject view missed two of the three copies with a new subject, and the template view missed all three. The programs of these copies showed the source.

Before this registration, the script changed one time. Very short starting programs had equal word counts, so a short text now counts as a longer one.
A test run with block 1 in the place of the sealed tasks showed that the steps work. It read no sealed task of the confirmation split.

### Reading

- A reader reads each flagged pair.
- For each of the five groups and each of the five views, a reader also reads the three nearest pairs.
- The first reader gives each pair one label:

| Label | Meaning |
| --- | --- |
| Near duplicate | The same work with the same main rules. A solution of one task solves the other after a change of names, numbers, subject or language. |
| Same subject only | The same field or the same kind of object, but other rules and other work. |
| Same form only | The same form of request, folder, check or program, but another subject and other work. |
| Unrelated | None of these. |

- A second reader labels each pair that the first reader did not label "unrelated". The second reader does not see the first label.
- When the labels are different, the first reader reads the pair again with both reasons and decides. If a doubt stays about "near duplicate", that label holds.

The script also counts the sequences of 8 words of the sealed requests that the tracked files of ATLAS contain, at commit `a283791c`.

A later change of a limit, a label or the script is a dated amendment on this page with its reason.

| Private file | SHA-256 |
| --- | --- |
| Comparison script | `db7ab568e4eaaa9d40a99fe901fabfe70533b7b6087de308e66692616dfb7317` |
| Limits | `6fb9856f4f93f5eae01a6589943e70d80c8007409f065a04f7e373872bebc715` |
| Script that makes the changed copies | `d56a197384bc9d0f3eca6f47d0e03531cdc370fef4b48e168f8b4904032f4db7` |

### Amendment of 2027-01-02

The readers found near duplicates in the short group. Three short candidates are in no set, and they can replace tasks.
So the check also compares these three unused candidates with the 88 other tasks. This adds 264 pairs.
The script, the limits, the labels and the reading rules do not change. For each view, a reader also reads the three nearest pairs of the three candidates.
The totals of the 192 sealed tasks do not include these pairs. The commit of this amendment is older than the comparison.

## Limits of this check

- The script can miss a copy with a fully new text, and a translated copy. It can also miss a copy with more than one kind of change.
- The same session wrote the script, chose the limits and made the changed copies. So the twelve copies are an easy test.
- The readers are sessions of artificial intelligence (AI). They are not independent people.
- The authors, reviewers and solvers of the tasks come from a few model families. Shared habits are possible, and this check does not measure them.
- Some development tasks had other texts in older versions. The check does not compare these older texts.
- No near duplicate found is not a proof that none exists.
