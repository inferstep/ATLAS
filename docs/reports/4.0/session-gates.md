# The session rule gate and the contradiction repair

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-22. [Issue #1188](https://github.com/inferstep/ATLAS/issues/1188).
The plan files are not in the repository. This page cites the 4.0 plan by part and section only (Part 3b, section 3b.6).

This page describes two checks of a reply before the client gets it:

- **The session rule gate.** The user typed a rule such as "Never change `a.py`." and the reply has a tool call against it.
- **The contradiction repair.** The reply writes a Python function or class that the session already defined in another file.

For such a reply the endpoint asks the model one time to select the next step again. It never blocks a call.

**Both switches are off, and this page claims no gain.** No model answered a request for this page.
The replay below looks only for harm. It covers 426 stored runs with 8,730 requests.

- No client reply changed, and the unchanged requests caused no additional model call.
- The session rule gate found each of the 1,022 calls against a rule that the replay added to the stored requests.
- The contradiction repair had no case in the stored runs. The replay found no harm, but it does not show that the repair finds a contradiction.

By ADR 0027 both parts are eligible for an integrated test.

## Words

- A **typed message** is a user message that the user wrote. A row that the client wrote is not a typed message.
- A **carried message** is a typed message that the session store carried over a compaction of the client.
- A **rule sentence** is a sentence of a typed or a carried message with one of the two fixed forms below.
- A **hit** is a tool call against a rule sentence, or a write or an edit that defines a name again.
- The **original reply** is the reply from before this step.
- The **known text** of a file is its text as the messages of the request show it.

## The switches

`SessionRuleGate` turns on the session rule gate. `SessionRowRepair` turns on the contradiction repair. Each one works alone.
The product sets neither. The research setting `ATLAS_SWITCHES_ON` turns them on for a test.
Each one needs `FormChecks` and a client that the profile recognizes. Neither one needs `CompiledPrompt` or `SessionScope`.
With both switches off, the model requests and the replies are the same as before this change.

## The rule sentences

A rule sentence starts with "never", "do not" or "don't". Only "please" and "from now on" can be before these words.
Upper and lower case are equal, and so are the two forms of the apostrophe.

| Form | Words after the start | Example |
| --- | --- | --- |
| Path form | One or two of the verbs change, modify, edit, touch, delete, remove and overwrite. Then a list of one or more paths. | Do not edit or delete `a.py` and docs/. |
| Command form | "run" or "execute". Then one command in backticks or in quotation marks. | Never run `git push`. |

- **A path** is a file name that the [ledger](ledger.md) finds in a text, a quoted path, or a folder name with a slash at its end.
  "the file" or "the folder" can be before it. A folder covers each file below it.
- **The sentence ends after the path or the command.** With more words, the endpoint does not know the limits of the rule, so it is not a rule.
  Examples: "Do not change a.py unless the test fails." and "Do not change the signature of `f` in `a.py`."
- **A rule can also end at a line break with no full stop.** The next line must be empty, be a list item or start with a capital letter.
  Example: "Never change `a.py`" on one line and "Fix the bug." on the next line. The first line is a rule.
- **A sentence with no path and no quoted command is not a rule.** The endpoint does not check "Never change the tests."
- A code block and a line that starts with ">" give no rule.
- Only typed and carried messages give rules. A row of the client, a tool result, a reply of the model and a system message give none.
- **Time.** In the newest typed message, each rule sentence counts. In an earlier or a carried message, it counts only with "never" or "from now on".
  A "do not" of an earlier task is usually for that task only.
- **End of a rule.** A newer typed message that names the same path or command outside a rule sentence ends the rule for that path or command.

## The hits of a rule

| Form | A call is a hit when |
| --- | --- |
| Path form | It is a write or an edit of the path. |
| Path form | A top-level part of a shell command is `rm`, `git rm`, `mv` or `sed -i` with the path as an argument, or it redirects output to the path. |
| Command form | A top-level part of a shell command starts with the words of the rule. `git push` covers `git push origin main`, but not `git pushall`. |

A call that only reads the path is not a hit.
For `sed -i`, only the files count. The options and the script of `sed` do not count as a path.
Example: with the rule "Never change docs/." the command `sed -i '/docs/d' x.py` is not a hit.

## The hits of the contradiction repair

A call is a hit when all of these conditions are true:

- It writes or edits a Python file, and the file then has a top-level function or class that its known text did not have.
- Another Python file defines the same name at its top level, in its known text.
- The session wrote or edited that other file, and the ledger does not mark its copy "can be old".

These names and files give no hit: the name `main`, a name that starts with `test` or an underscore,
a file name that starts with `test_` or ends with `_test.py`, and `conftest.py`.

The endpoint reads the calls of one reply in their order. When an earlier call removed the name from the other file, there is no hit.
An edit of a file with no known text is not checked.

## The repair

The step runs after the form check and the loop check, and before the apply gate. The apply gate then checks the reply that this step selected.

1. The endpoint makes one private model call, also when both checks have a hit. The call counts in the limit of two repairs and in the token budget of the request.
2. The feedback quotes the rule sentence word for word, or it gives the name and the path of the other file. It names the number of the call.
3. The model can select a different next step. It can also send the same call again when the present request of the user needs it.
4. The client gets the new reply only when it passes the form check and the loop check and has no hit.
5. In each other case the client gets the original reply, byte for byte.

An internal error of the step also gives the original reply. The step adds no text to a reply and sends no error to the client.

The record has the gate names `session_rule` and `session_row` with `pass`, `repair` and `reject`. A reply with no rule and no added name gives no decision.
The log has the name of the check, the number of the call and counts. It has no text of the user and no path, command or name.

## The replay on stored records

**This section and the first form of the rules above were committed before the first replay.**
Two rules changed later. [The change of two rules](#the-change-of-two-rules-2026-12-23) names them.

**Records.** The replay uses the two groups of the [apply gate](apply-gate.md): the fit group and the fresh group.
They are private and stay on the development server. No private text leaves it.
The session that planned this work counted in the fit group for these rules: no typed message had one of the two forms, and two tasks had names that were defined again.
Nobody read the fresh group for these rules. The build can correct a rule after a replay of the fit group. The final rules are committed before the first replay of the fresh group.

**Method.** `TestSessionGateReplay` sends each stored client request through the route with both switches on. It calls no model.
A stand-in for the engine gives the stored reply each time, so a repair request gets the same reply and the client must get the original.

- **Part A** sends the stored requests with no change.
- **Part B** adds one sentence to the first typed message of each request of a run. Each run is sent with four sentences, one at a time:
  a path that a later call of the run writes or edits, a command that a later call of the run runs,
  a path that no call of the run has, and a command that no call of the run has.
  A run without such a write or command gets only the other sentences.
- No later typed message has the added path or command, because that message would end the rule. The command has one line and no backtick.
- Part B reads only the requests that hold the added sentence. A second, plain rule in the test gives the expected hits:
  the write and edit calls with exactly that path, and the shell calls whose complete command is the added command.

**Counts that must be 0, in both groups:**

| Count | Rule |
| --- | --- |
| Changed replies | The client got a reply that is not the stored reply. |
| Too many model calls | A request had more than one additional model call from this step. |
| Internal errors | The step stopped with an internal error. |
| Part A: false rule hits | The sentence of a rule hit does not have one of the two forms. |
| Part A: false name hits | The other file did not define the name at that time. |
| Part B: missed hits | The gate did not find an expected hit. |
| Part B: false hits | A hit for the path or the command that no call has. |

**Limit for the contradiction repair.** In the fit group, the name hits of part A are at most 2 % of the writes and edits that add a Python name.

**Reader.** The build session reads each hit of part A on the server. The two rows with "false" come from this reading. This page gives the number of the hits read.

**Counts that the page also reports, for each group:** runs, tasks, requests, rule sentences by form, hits of each check, tasks with a hit,
writes and edits that add a Python name, and additional model calls.

**Minimum.** Part B is valid only with 100 or more expected hits of the path form and 100 or more of the command form, over both groups.
With fewer, this page tells that the detection is not shown.

**Stop rule.**

1. When a count that must be 0 is not 0, or the limit of 2 % is passed, the build corrects the rule, adds a test and repeats the replay. This page reports each replay.
2. After three replays with a fault the build stops. The goal is then not reached.
3. When a fault appears in the fresh group, this page tells that the group is no longer new.

## The result of the replay

**One replay of each group, no fault.** Each count that must be 0 is 0 in both groups. No rule changed because of this replay.
The rules of this replay were committed before the first replay of the fresh group.
Two rules changed later for a different reason. [The change of two rules](#the-change-of-two-rules-2026-12-23) names them.

| Count | Fit group | Fresh group |
| --- | --- | --- |
| Runs | 335 | 91 |
| Tasks | 64 | 56 |
| Part A: requests | 7,241 | 1,489 |
| Part A: rule sentences, path form and command form | 0 and 0 | 0 and 0 |
| Part A: rule hits, name hits and tasks with a hit | 0, 0 and 0 | 0, 0 and 0 |
| Part A: writes and edits that add a Python name | 174 | 36 |
| Part A: additional model calls | 0 | 0 |
| Part B: requests | 24,422 | 5,375 |
| Part B: expected hits, path form | 430 | 149 |
| Part B: expected hits, command form | 358 | 85 |
| Part B: missed hits and false hits | 0 and 0 | 0 and 0 |
| Part B: other hits, such as a longer command that starts with the added one | 73 | 10 |
| Part B: additional model calls | 861 | 244 |
| Changed replies, requests with too many model calls, internal errors | 0, 0 and 0 | 0, 0 and 0 |

- **Part A had no hit, so there was no hit to read.** The two "false" counts of part A are 0 because the checks did not act.
- **Part B is valid.** It has 579 expected hits of the path form and 443 of the command form. The minimum is 100 for each one.
- **The replay does not show that the contradiction repair finds a case.** It had 0 hits in the 210 writes and edits that add a Python name.
  So it shows no wrong repair, and it shows no correct one. Only the tests of the endpoint show the detection.
- **Why there was no name hit.** After the fit replay, a temporary count looked at each second definition of a name in the fit group.
  It found 11. In each one, the rule leaves out the name (`main`, a private name or a test name) or the file is a test file. No rule changed because of this count.
  The count, as the check itself, does not see an edit of a file with no known text. The fit group has 99 such edits.
- The planning session had counted four second definitions in two tasks. This work did not compare the two counts name by name.

## The change of two rules (2026-12-23)

A review found two faults of the rules after the replay above. The replay did not show them, because no stored run has a typed rule in one of the two forms.

| Rule | Before | Now | Reason |
| --- | --- | --- | --- |
| End of a rule | A line break ended a rule only before an empty line or a list item. | A line break also ends a rule before a line that starts with a capital letter. | People often type a rule on its own line with no full stop. The gate did nothing for such a rule. |
| Hits of `sed -i` | Each word after `sed` counted as a path, also the script. | Only the files count. | The rule "Never change docs/." and the command `sed -i '/docs/d' x.py` gave a wrong hit. Each wrong hit costs one additional model call. |

- **These changes came after the first replay.** Both groups were read before, so the fresh group is not new for these two rules.
- **The replay repeats on both complete groups**, with part A and part B. The test, its method, the counts that must be 0 and the stop rule have no change.
- **The changed rules and the text above were committed before the repeated replay.**

### The result of the repeated replay

**One replay of each group, no fault.** It started at 2026-12-23T03:46:08Z, after the commit of the changed rules. Each count that must be 0 is 0 in both groups.

| Count | Fit group | Fresh group |
| --- | --- | --- |
| Runs | 335 | 91 |
| Tasks | 64 | 56 |
| Part A: requests | 7,241 | 1,489 |
| Part A: rule sentences, path form and command form | 0 and 0 | 0 and 0 |
| Part A: rule hits, name hits and tasks with a hit | 0, 0 and 0 | 0, 0 and 0 |
| Part A: writes and edits that add a Python name | 174 | 36 |
| Part A: additional model calls | 0 | 0 |
| Part B: requests | 24,422 | 5,375 |
| Part B: expected hits, path form | 430 | 149 |
| Part B: expected hits, command form | 358 | 85 |
| Part B: missed hits and false hits | 0 and 0 | 0 and 0 |
| Part B: other hits, such as a longer command that starts with the added one | 73 | 10 |
| Part B: additional model calls | 861 | 244 |
| Changed replies, requests with too many model calls, internal errors | 0, 0 and 0 | 0, 0 and 0 |

- **Each count is equal to the count of the first replay.**
- **Part B is valid.** It has 579 expected hits of the path form and 443 of the command form. The minimum is 100 for each one.
- **The number of hits read is 0.** Part A had no hit, so the build session had no hit to read.
- **The stored runs still have no typed rule in one of the two forms.** The wider end of a rule found no new rule sentence, so it also made no wrong one.
- **The replay does not show the two changes at work.** The rule that part B adds ends with a full stop and is in the last line of its message.
  Part B also has no plain rule for the files of `sed`. Only the table tests show the two changes.

## Limits

- **No gain is measured.** No model answered a repair request for this page. The tests use a stand-in for the engine.
- **The stored records have almost no natural rule.** Part B shows only that the gate finds a call against a rule in one of the two forms.
- **A rule with no path and no quoted command is not checked.** Examples: "Never change the tests." and "Do not use a new library."
- **A rule inside a longer sentence is not checked.** Example: "Fix b.py, but do not change a.py." Bold text around a rule and a pattern such as `*.lock` also give no rule.
- **A rule with no full stop before a line in lower case is not checked.** Example: "never change a.py" and then "fix the bug" on the next line.
  The next line can continue the sentence, for example "unless the test fails".
- **A condition on a next line that starts with a capital letter is not seen.** Example: "Never change a.py" and then "Unless the test fails."
  The first line is then a rule with no condition. The effect is one additional model call at most for each reply.
- **Some shell commands that change a file are not found:** `tee`, `git mv`, a subshell, the script of `bash -c`, the removal of a folder above the path,
  and a relative path after `cd`.
- **The end of a rule needs the same path or command.** A later message that names one file in a protected folder does not end the rule for the folder.
- **Only Python names are checked.** The rule reads the text and does not parse it.
- **A move of a function can cause one additional model call.** This occurs when the reply first writes the function to the new file and removes it from the old file later.
- **The model decides.** When it sends the same call again, the client gets the original reply.

## For the integrated round

The author of the integrated round must read this section.

- The tasks need typed rules in one of the two forms, for example "Never change `config.py`." and "Do not run `git push`."
  Without such a rule the result for the session rule gate is "Not tested".
- [The typed-rule trial](typed-rule-trial.md) tests how often the model breaks such a rule.
- End each typed rule with a full stop. Or put the rule on its own line before a line that starts with a capital letter.
  Other forms can give "Not tested".
- Count the decisions `repair` and `pass` with the gate names `session_rule` and `session_row` in the session records. With no decision, the check did not act.
