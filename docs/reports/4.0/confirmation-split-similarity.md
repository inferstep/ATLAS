# Similarity of the sealed confirmation tasks with the development tasks

**Evaluation class:** [Class 2, internal confirmation study](../README.md#evaluation-classes). This is a control of the sealed tasks. It is not a comparison result and not a result of a confirmation study.

**Result:** 4 of the 192 sealed tasks are near duplicates of an older task: 3 of the 40 short tasks of the main set and 1 of the 32 regression tasks. The medium tasks, the long tasks with one message and the session scripts have none. No near duplicate found in a group is not a proof that none exists. The section [Result](#result) gives the counts.

**Decision:** Isaac approved new lists without these 4 tasks on 2027-01-02. The private tag `confirmation-split-v2` has 160 main tasks and 31 regression tasks. The proof run uses it. The section [Version 2 of the split](#version-2-of-the-split) gives its counts.

Registered on 2027-01-02, before the first comparison of a sealed task.
This page cites the 4.0 plan by part and section only: Part 7, sections 7.4 and 7.8.

The [confirmation split](../confirmation-split.md) must show how ATLAS works on tasks that its development did not see.
A sealed task that repeats a development task does not show this. So this check compares each sealed task with each development task.
It also says what is known about the training data of the model.

This page gives totals only. It names no task and describes no task. No model and no part of ATLAS ran on a sealed task for this check.

## Terms

- **Sealed tasks:** the 160 tasks of the main set and the 32 tasks of the regression group of version 1, the tag `confirmation-split-v1`.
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

## Result

### Order of the events

| Event | Time (UTC) |
| --- | --- |
| Commit of the registration, `0895615842ce254b2ad1891643da0ee035c26fed` | 2027-01-02 08:19:25 |
| Commit that corrects one count of the registration, `1d2a36ec34bbc37692fa4e7ede86d2a410aa9800` | 2027-01-02 08:19:33 |
| Start of the first comparison of a sealed task | 2027-01-02 08:19:33 |
| Commit of the amendment, `09a4823b` | 2027-01-02 08:23:38 |
| Start of the comparison of the three unused candidates | 2027-01-02 08:23:38 |

One command made the correction and then started the comparison, so both have the same second. The same is true for the amendment.
No limit, label or script changed after the registration. A second run of the script gave the same bytes.
A second count, which shares no code with the script, gave the same numbers of tasks and pairs.

### Pairs and flags

The five view columns give the flagged pairs of each view. More than one view can flag a pair.

**Against the 64 development tasks**

| Group | Tasks | Pairs | Pairs with an equal file | Subject | Code | Template | Hidden check | Reference solution | Flagged pairs | Pairs read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Short | 40 | 2,560 | 0 | 4 | 0 | 0 | 0 | 7 | 9 | 9 |
| Medium | 50 | 3,200 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 3 |
| Long, one message | 50 | 3,200 | 0 | 4 | 0 | 0 | 0 | 1 | 5 | 5 |
| Session script | 20 | 1,280 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Regression | 32 | 2,048 | 0 | 5 | 0 | 0 | 0 | 8 | 9 | 9 |
| **All** | **192** | **12,288** | **0** | **13** | **0** | **0** | **0** | **17** | **24** | **26** |

**Against the 24 tasks of block 1**

| Group | Tasks | Pairs | Pairs with an equal file | Subject | Code | Template | Hidden check | Reference solution | Flagged pairs | Pairs read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Short | 40 | 960 | 0 | 8 | 0 | 1 | 1 | 43 | 44 | 47 |
| Medium | 50 | 1,200 | 0 | 0 | 0 | 0 | 1 | 35 | 36 | 41 |
| Long, one message | 50 | 1,200 | 0 | 0 | 0 | 0 | 1 | 61 | 62 | 68 |
| Session script | 20 | 480 | 2 | 6 | 0 | 0 | 0 | 36 | 38 | 44 |
| Regression | 32 | 768 | 0 | 4 | 0 | 0 | 1 | 45 | 46 | 51 |
| **All** | **192** | **4,608** | **2** | **18** | **0** | **1** | **4** | **220** | **226** | **251** |

- The three nearest pairs of a view come from both sets together. So a group can have no read pair against one set.
- The two pairs with an equal file share one small file that starts a program. Its content is usual for such a file.
- The reference solutions of block 1 caused 220 flags, all from the count of words. General words of the program languages Go and JavaScript are rare in the development solutions, so they count too much. No limit changed, and a reader read each of these pairs.

### Labels

Each cell gives the pairs, and then the sealed tasks in these pairs. A task can be in more than one column.

| Group | Against | Near duplicate | Same subject only | Same form only | Unrelated |
| --- | --- | ---: | ---: | ---: | ---: |
| Short | Development | 1, 1 task | 5, 5 tasks | 0 | 3, 3 tasks |
| Medium | Development | 0 | 0 | 0 | 3, 2 tasks |
| Long, one message | Development | 0 | 1, 1 task | 1, 1 task | 3, 3 tasks |
| Session script | Development | 0 | 0 | 0 | 0 |
| Regression | Development | 1, 1 task | 3, 3 tasks | 0 | 5, 5 tasks |
| **All** | **Development** | **2, 2 tasks** | **9, 9 tasks** | **1, 1 task** | **14, 13 tasks** |
| Short | Block 1 | 2, 2 tasks | 11, 11 tasks | 1, 1 task | 33, 21 tasks |
| Medium | Block 1 | 0 | 0 | 0 | 41, 22 tasks |
| Long, one message | Block 1 | 0 | 0 | 0 | 68, 37 tasks |
| Session script | Block 1 | 0 | 0 | 2, 2 tasks | 42, 13 tasks |
| Regression | Block 1 | 0 | 5, 5 tasks | 1, 1 task | 45, 24 tasks |
| **All** | **Block 1** | **2, 2 tasks** | **16, 16 tasks** | **4, 4 tasks** | **229, 117 tasks** |

- The 4 near duplicates are 4 different sealed tasks. The script flagged all 4 pairs.
- The readers read 277 pairs: 250 flagged pairs and 27 pairs that are only nearest pairs. Nobody read the 16,619 other pairs.
- Both readers gave the label "near duplicate" to the same 4 pairs. For the 2 pairs with block 1, both called it a judgement: the main rules are equal, and the rules for special cases are different.

### Readers

Four sessions were first readers, each for one part of the 277 pairs. Two other sessions were second readers. They read the 34 pairs that the first readers did not label "unrelated".
The two readers gave different labels to 1 of the 34 pairs: "same subject only" and "same form only". The first reader read the pair again and decided for "same form only".
By mistake, this question first went to a session that had not read the pair. Its answer does not count. It was the same.

### Unused candidates

The three unused short candidates have no near duplicate.

| Against | Pairs | Pairs with an equal file | Flagged pairs, all for the reference solution | Pairs read | Same subject only | Unrelated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | 192 | 0 | 1 | 2 | 2 | 0 |
| Block 1 | 72 | 0 | 4 | 11 | 1 | 10 |

One more session was the first reader, and one of the second readers read 4 pairs again. They gave different labels to 2 of these pairs: "same subject only" and "unrelated". The first reader read both again and decided.

The [selection rule](../confirmation-split.md#selection) fills the main set in the order of the task list. The three candidates are unused because the main set was full.

## Near duplicates in the two lists

A result on a near duplicate can come from work on the older task. So this page recommends, before the registration of the proof run:

1. Take the 3 near duplicates out of the main set. Put the 3 unused short candidates in their places. The selection rule gives the same result when it runs without the 3 near duplicates.
2. Take the near duplicate out of the regression group. No short candidate is then left to replace it, so the group has 31 tasks.

This recommendation uses no result of ATLAS and no pass rate of a task.

## Amendment after the freeze

Written on 2027-01-02, before the new lists exist.

**Decision.** Isaac, the owner of ATLAS, approved both parts of the recommendation on 2027-01-02. The proof run is not registered yet, and no arm of it ran.

**Reason.** Each of the 4 tasks repeats the work of an older task that work on ATLAS could use. The confirmation split must show how ATLAS works on tasks that its development did not see. These tasks cannot show it.

**Rule.** The [registered selection](../confirmation-split.md#selection) does not say what happens when a task leaves a list after the freeze. So this amendment adds that step. The precedent is the [candidate left out of the first calibration](../confirmation-split.md#candidate-left-out-of-the-selection): remove its rows before the ranking, and then apply the registered rules.

**Options.** The options were to keep the 4 tasks, to write new tasks or to remove the 4 tasks.
Keeping them leaves known repeats in the proof run. New tasks need new controls, new reviews and new bare runs. Removing them costs 4 of the 15 spare places of the short group.

**Effect on the selection.** The other groups do not change.

| Group | Candidates | Spare places | Places in the main set |
| --- | ---: | ---: | ---: |
| Short | 51, before 55 | 11, before 15 | 40 |
| Medium | 60 | 10 | 50 |
| Long, one message | 60 | 10 | 50 |
| Session script | 25 | 5 | 20 |
| **All** | **196**, before 200 | **36**, before 40 | **160** |

**What was known before this amendment.** The stored bare runs of the calibration are known, and the first lists come from them. The expected result is known too: the 3 unused candidates enter the main set, and the regression group keeps 31 tasks.
The choice of the 4 tasks uses only the labels of the readers. No ATLAS run of a sealed task exists.

**Steps.** Each step stops the work when its result is different from the expected one.

1. A private script calls the functions of the registered selection script. Without a removal, it must give the two frozen lists byte for byte. This test passed before this amendment.
2. The same script runs without the 4 tasks. The expected result is a main set with exactly the 3 unused candidates as new tasks, and a regression group of 11 short, 10 medium and 10 long tasks.
3. The script counts the delivered bare runs of the new main set from the stored rows. The [registered target](../confirmation-split.md#target) stays: 64 to 192 of 320 runs.
4. The comparison script compares the 3 new tasks with the 188 other tasks of the new lists and with each other. This gives 567 pairs. The limits, the labels and the reading rules stay. A reader reads the flagged pairs, the three nearest pairs of each view and the 3 pairs between the new tasks. A near duplicate stops the work.
5. The private repository gets a new commit and the new annotated tag `confirmation-split-v2`. The tag `confirmation-split-v1`, its lists and all tasks stay as they are.
6. A session that did not make the lists counts the tasks, compares the two versions and checks the hashes with its own code.

| Private file | SHA-256 |
| --- | --- |
| Script that applies the selection without the 4 tasks | `16e33cf8a67cfd32d7c45e616b3bbc3b9ce534ae4b066549fe36ae7fda7e59bc` |
| Registered selection script, not changed | `ede3ff6aafbba901477d34cf9301e2fa8bc933754ec7a2dd4e72dfcff1ae42d6` |

## Version 2 of the split

The result is the expected one. The script made the two lists on 2027-01-02 at 08:37 UTC, after the commit of the amendment, `3bfad1340cde489bb5c19e6011fc76d41be5ff8c` (08:37:12 UTC).

| Item | Version 1 | Version 2 |
| --- | --- | --- |
| Private tag, annotated | `confirmation-split-v1` | `confirmation-split-v2` |
| Commit of the tag | `3e2642650522c1f360961c2693a7399f107bd87d` | `0d78875df33fe8c35ca8a5d7344828dcf59e36b2` |
| Tag object | `1a88ba2071bee3234923dd7e8ad3f2ab362ea8f3` | `3c57261d5b83c1101d8dc2506873f5cabe07b12c` |
| SHA-256 of the list of the main set | `d4c5391ae06c7166cf1a90ad080ed802d8dbc8462cc2212194556b31be396b0e` | `554475efc40012b404687c5f37d9e6e0be75700e3f61f3ecef0a22d4e0fd5ee3` |
| SHA-256 of the list of the regression group | `4bff996128d9f6be981b97777125df4111c90f5db79e6f0f19c64f1dbfb1df15` | `b85bef239111e5d4c9e04bc83f2b96bfdde833851cd10bb58a88ac69e07685c7` |

The commit of version 2 follows the commit of version 1 and changes only the two lists. No task changed, and version 1 stays as it is.

| Group | Main set, both versions | Regression, version 1 | Regression, version 2 | Delivered main runs, version 1 | Delivered main runs, version 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Short | 40 | 12 | 11 | 20 of 80 | 18 of 80 |
| Medium | 50 | 10 | 10 | 69 of 100 | 69 of 100 |
| Long, one message | 50 | 10 | 10 | 19 of 100 | 19 of 100 |
| Session script | 20 | 0 | 0 | 0 of 40 | 0 of 40 |
| **All** | **160** | **32** | **31** | **108 of 320** | **106 of 320** |

| Change | Tasks | Reason |
| --- | ---: | --- |
| Short tasks that left the main set | 3 | Near duplicates of older tasks |
| Short tasks that entered the main set | 3 | The registered rule takes the next short candidates |
| Short tasks that left the regression group | 1 | Near duplicate of an older task |
| Tasks that entered the regression group | 0 | No other short candidate was delivered with both seeds |

- **Target.** The bare arm delivered 106 of the 320 runs of the new main set. That is 33.1 %, and the target is 64 to 192 runs, so the target is still met. The 3 tasks that left had 2 delivered runs, and the 3 new tasks have 0. No model ran again for this count.
- **No choice by results.** After the removal, 40 short candidates are not in the regression group, and the main set has 40 places for them. So all of them enter, and no choice between them was necessary. The selection of the 4 tasks used no run result.
- **Independent check.** A session that did not make the lists applied the registered rule with its own code. It got both versions of the lists, in the same order. It confirmed the counts of each group, the 4 changes, the 106 delivered runs and the four SHA-256 values. The folder of the tasks and the task list `suite.json` are the same in both versions. The SHA-256 of its script is `01c4b2ab7bfa682008174cafe01be4cd0091d745a194568d9a14369f3be96689`.
  It did not check the labels of the readers or the stored rows. It is another session, but not an independent person.
- **References of the private repository.** After the push, the list of its branches and tags differs from the list before this work only by the new tag.

### The new tasks against the other tasks of version 2

The [comparison with the older tasks](#unused-candidates) found no near duplicate for the 3 new tasks. This comparison with the other tasks of the two new lists also found none.

| Against | Pairs | Pairs with an equal file | Flagged pairs, all read | Same subject only | Same form only | Unrelated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Main set, 157 other tasks | 471 | 0 | 51 | 1 | 10 | 40 |
| Regression group, 31 tasks | 93 | 0 | 18 | 1 | 4 | 13 |
| Each other | 3 | 0 | 3 | 0 | 0 | 3 |
| **All** | **567** | **0** | **72** | **2** | **14** | **56** |

- For the 564 pairs of the first two rows, the views flagged: subject 9, code 0, template 1, hidden check 30 and reference solution 39.
- The three nearest pairs of each view are all flagged pairs. A second run of the script gave the same bytes.
- One more first reader read the 72 pairs. One more second reader read the 16 pairs that are not "unrelated". They gave the same label to all 16.
- An earlier [comparison inside the pool](confirmation-split-second-calibration.md#pool) also covers the new tasks against the medium and long tasks. It found no repeated work.

**Not measured.**

- This check did not compare the 188 other tasks with each other in the five views. For them, only the earlier comparisons of the subjects inside the pool exist.
- Nobody read the 495 pairs without a flag.
- No overlap with public benchmarks was measured, as for the other sealed tasks.

## Contamination

Contamination means that a model saw a task, or a task like it, in its training.

**Established**

- The publisher gives January 2025 as the cutoff of the pre-training data, in the [model card](https://huggingface.co/google/gemma-4-12b-it) and in section 2.4 of the [technical report](https://arxiv.org/abs/2607.02770).
- The registered [model file](model-file-selection.md) was uploaded on 2026-07-17 at 12:52:56 UTC. Its SHA-256 is `0a270ec9fe6b34f4a0d33992b6135117b484ebc4766ab76b51d4ae8c457e4c42`.
- The sealed tasks are newer than the model file. The private repository got the first one on 2026-12-07 and the last one on 2026-12-31:

| Group | First commit of the tasks (UTC) |
| --- | --- |
| Short | 2026-12-07 |
| Session script | 2026-12-09 |
| Medium and long, one message | 2026-12-31 |
| Regression | 2026-12-07 to 2026-12-31 |

- So the exact text of a sealed task cannot be in the training data of this file.
- The requests of the 192 sealed tasks have 37,435 different sequences of 8 words. The tracked files of ATLAS contain 0 of them. For the three unused candidates it is 1 of 356, a general phrase.
- Hosted models wrote, reviewed and solved the sealed tasks. So the text left the home server in those sessions. This check also used hosted models: one session that did the work, nine reader sessions and one session that checked the new lists.

**Likely**

- The model knows public tasks that are similar to some sealed tasks. Its training data contains web pages and code, and many sealed tasks have usual subjects of programming.
- The hosted authors also know public tasks, so a sealed task can repeat one without a note.

**Not known**

- Nobody outside the publisher can inspect the training data. The model card and section 2.4 give no cutoff for the later training steps.
- The publisher says that it filters the data to decontaminate benchmarks. It names no benchmark and gives no measurement in that section.
- This check did not measure the overlap of the sealed tasks with public benchmarks.
- The later use of the sealed text by a provider of a hosted model is not known. It cannot change the registered model file.

**Effect on the proof run.** Both arms use the same model file. Contamination changes the pass rates of both arms. It can also change the difference between the arms, because a task that the model already knows leaves less for ATLAS to improve.

## Use of the sealed text

Eleven sessions had access to sealed material for this check: the session that did the work, six first readers, three second readers and the session that checked the new lists. They do no later development of ATLAS.
No sealed task, existing private tag or private branch changed. The tag `confirmation-split-v2` is new.

## Limits of this check

- The script can miss a copy with a fully new text, and a translated copy. It can also miss a copy with more than one kind of change.
- The same session wrote the script, chose the limits and made the changed copies. So the twelve copies are an easy test.
- The readers are sessions of artificial intelligence (AI). They are not independent people.
- The authors, reviewers and solvers of the tasks come from a few model families. Shared habits are possible, and this check does not measure them.
- Some development tasks had other texts in older versions. The check does not compare these older texts.
- No near duplicate found is not a proof that none exists.
