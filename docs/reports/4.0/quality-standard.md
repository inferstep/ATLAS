# Quality standard for release 4.0

Release 4.0 ships only when each line of the quality standard is true (Part 6, section 6.9 of the 4.0 plan).
This page gives the evidence for each line. Gate G4, line 1 (Part 8, section 8.2) reads it.
This page cites the 4.0 plan by part and section only. The plan files are not in the repository.
It reports no run of a model.

## Code

Lines 1 to 5 were checked on 2027-01-02 at `2899a5ce7435abbbedd808ffad245bceab8dfd74`.
This is a commit of the pull request that adds this page. Its base is `984b269f980adc9731d1d540743c5183567f845e` on `dev`.

| Number | Line | Evidence link | State |
|---|---|---|---|
| 1 | The CI limits hold for all endpoint code with no exception list: complexity 15 or less, function 100 lines or less, file 1,500 lines or less. | [`test_the_baseline_has_no_exception_for_the_endpoint`](../../../tests/infrastructure/pipeline/test_code_health.py) | True |
| 2 | The import rule holds. | [`import_boundary.py`](../../../scripts/ci/import_boundary.py) | True |
| 3 | No switch is in the off position in the release configuration. A mechanism is on, or its code is deleted. A V3 stage is the exception. | [Gate G3, line 2](gate-g3.md#line-2-no-mechanism-switch-is-off) | True |
| 4 | No tool name of any client appears in gate, ledger or compiler code. Tool names are in profile data only. | [`TestNoCodeNamesAClientTool`](../../../services/proxy/internal/modulerules/modulerules_test.go) | True |
| 5 | Each text that the model reads is in one reviewed place ([#323](https://github.com/inferstep/ATLAS/issues/323)). | [`modeltext.go`](../../../services/proxy/internal/modeltext/modeltext.go) | True |

**Line 1.** `scripts/ci/code_health.py` measures the limits and passes. Its exception list is `.github/code-health-baseline.json`.
The test fails when that list has an entry under `services/proxy/`.

**Line 2.** The endpoint program uses no package of the 3.x agent loop (Part 6, section 6.5).
`scripts/ci/interfaces_absent.py` also passes: the endpoint builds and runs when the folder `clients/` is absent.

**Line 3.** The tests `TestTheSwitchPositionsOfTheProduct` and `TestSwitchMatrix` still pass at the checked commit.

**Line 4.** The test reads the packages `endpoint`, `gates`, `modeltext` and `verifier`. The code of the ledger and of the compiler is deleted.
The function `callSubject` in `services/proxy/internal/endpoint/mask.go` has the names `filePath`, `path`, `command`, `pattern` and `url`.
These are names of arguments. They are not names of tools.

**Line 5.** The file holds each text that the endpoint writes for the model. Three other kinds of text are outside it:

- Some reasons of a failed form check come from the JSON Schema library. The comment at the top of the file says this.
- The client writes its own system text and tool descriptions. The endpoint sends them on.
- The prompts of `services/v3-service` stay in that service. The endpoint does not call it.

A pull request that changes the file gets the label `risk:high`.
[CONTRIBUTING](../../../.github/CONTRIBUTING.md#the-labels-the-bot-puts-on-your-pull-request) asks for a smoke run with a real model when the words change.

## Tests

Lines 6 to 10 were checked on 2027-01-02 at `96da2418b2d71cb120dfa1bef8bc1ee45cd6e7c4`.
This is a commit of the pull request that adds these rows. Its base is `20e20b65d38c480f47cb10d295ee8f93566e2f56` on `dev`.

| Number | Line | Evidence link | State |
|---|---|---|---|
| 6 | A replay of recorded sessions tests each gate, and the count of its wrong firings is on record. | [Replay of the form gate](../../../services/proxy/internal/gates/testdata/README.md#replay-result) | True. The form gate is the only gate in the release. |
| 7 | A test exists for each of the nine rules that match a request with a saved session. | [The nine session rules](#line-7-the-nine-session-rules) | True |
| 8 | For each row of the failure table, a test causes the failure and checks the result. | [The fourteen failures](#line-8-the-fourteen-failures) | True for the ten rows that have code. Four rows have no code in the release and no test. |
| 9 | The conformance suite passes for OpenCode at the pinned version and at the newest version. | [The two client versions](#line-9-the-two-client-versions) | True for 2.2.7 (pinned) and 2.7.0 (newest on 2027-01-02) |
| 10 | The body of a test shows what it sets up, what it does and what it expects. | [The bodies of the endpoint tests](#line-10-the-bodies-of-the-endpoint-tests) | True in the scope that the section gives |

### Line 6: the form gate

The other gates left the release. The [tags `research/4.0/*`](https://github.com/inferstep/ATLAS/tags) keep their code.
[Gate G3](gate-g3.md#the-pipeline-inventory-at-d) lists each mechanism that is not in the release.

The replay reads 48 recorded sessions. The form gate fired wrongly on 0 of 689 valid calls and on 0 of 89 valid text replies.
`TestCalibrationReplay` and `TestRegisteredCalibrationReplay` ran with the private recordings at the checked commit. Both passed, and no count changed.

CI runs only the public part: `TestFormReplay` and `TestRegisteredFormReplay`.
The recorded sessions are private, so the two private tests skip in CI.

### Line 7: the nine session rules

The rules are in Part 3, section 3.4. The tests are in [`services/proxy/internal/session`](../../../services/proxy/internal/session). Each test passes at the checked commit.

| The request | What the endpoint does | Test |
|---|---|---|
| Adds messages to the newest path. | It adds the new messages to that path. | `TestExtensionAppendsOnlyNewMessagesAcrossTwoTypedTasks` |
| Repeats a request that has no saved reply. | It does the work again and keeps the count of the repairs. | `TestUnansweredRetryKeepsOnlyItsRepairs` |
| Repeats a request that has a saved reply. | It makes a second reply and saves it beside the first one. | `TestAnsweredRetryGeneratesSiblingReplies` |
| Has shorter tool results, or some are absent. | It continues the path and takes only the lost facts from the store. | `TestShortenedAndOmittedResultsRecoverOnlyMissingFacts` |
| Leaves the path at an earlier message. | It starts a branch, with facts from that branch only. | `TestEditedBranchSelectsOnlyItsFacts` |
| Starts with a summary that the endpoint recognizes. | It starts a path and carries only the branch that the summary covers. | `TestVerifiedCompactionCarriesOnlyTheSummarizedBranch` |
| Has another start and no recognized summary. | It starts a path and carries nothing. | `TestChangedStartWithoutVerifiedSummaryCarriesNothing` |
| Names another model. | It continues the path with the profile of that model. | `TestModelChangeKeepsPathAndSelectsRequestedProfile` |
| Has a calculated session key that matches no session. | It starts a new session. | `TestUnmatchedFingerprintStartsANewSession` |

### Line 8: the fourteen failures

The rows are in Part 3, section 3.16. At Level 1 the endpoint checks the form of a reply. At Level 0 it passes the reply on without a check.

Ten rows have code and tests. The Go tests are in [`services/proxy/internal/endpoint`](../../../services/proxy/internal/endpoint).

| Failure | Evidence |
|---|---|
| The request has no key or a wrong key. | `TestLoopbackClientKey`, `TestKeyedRoutesRefuseAMissingOrWrongKey` |
| The engine is down when the request starts. | `TestEngineUnavailable`, `TestQueuedReadinessFailure`, `TestEngineDownWithMasking` |
| The engine fails after the reply started. | `TestStreamFailureAfterPartialReply`, and [what the clients show](../../../tests/conformance/stream-failures/README.md) |
| An internal error occurs at Level 1. | `TestLevelDownBeforeTheEngineCall`, `TestLevelDownAfterTheEngineReply`, `TestLevelDownAfterARepair`, `TestLevelDownWhenTheRepairCannotBeCounted` |
| The endpoint cannot write the session store. | `TestStoreWriteFailure`, and `test_a_session_store_that_cannot_save_warns_with_store_off_and_exits_0` in [`test_doctor_endpoint.py`](../../../tests/atlas/doctor/test_doctor_endpoint.py) |
| The request is too large at Level 0. | `TestLevelZeroContextRejection`, `TestOverflowKeepsContextError` |
| The request is too large at Level 1. | `TestOverflowMaskedWithChecks`, `TestOverflowCutWithChecks` |
| The client disconnects. | `TestDisconnectHoldsSessionThroughReaderCleanup` |
| The engine gives no token scores. | No part of the release needs them: [ADR 0028](../../adr/0028-runtime-token-scores.md), [`test_token_logprobs.py`](../../../tests/contracts/test_token_logprobs.py), and `test_endpoint_forwards_the_token_score_fields_of_the_client` in [`test_chat.py`](../../../tests/e2e/test_chat.py) |
| The engine sends no token for a long time. | `TestRegisteredStreamIdleIntervals`, `TestCompleteReplyStaysSilent` |

Four rows have no code in the release. No test can cause these failures, and this page does not count them as tested.
The git history shows each removal. A search of the endpoint source and of the built endpoint program finds none of this code.

| Failure | Removed by | Decision and saved code |
|---|---|---|
| An internal error occurs at Level 2. Level 2 was the candidate step and the evidence chain. | [#1912](https://github.com/inferstep/ATLAS/pull/1912) and [#1990](https://github.com/inferstep/ATLAS/pull/1990) for the endpoint, [#1918](https://github.com/inferstep/ATLAS/pull/1918) for the V3 service | [ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md), [ADR 0031](../../adr/0031-the-evidence-chain-leaves-release-4-0.md); tags `research/4.0/candidate-step`, `research/4.0/evidence-chain` |
| The client does not match its profile. | [#1990](https://github.com/inferstep/ATLAS/pull/1990) | [ADR 0031](../../adr/0031-the-evidence-chain-leaves-release-4-0.md); tag `research/4.0/evidence-chain` |
| No parser exists for a language. | [#1979](https://github.com/inferstep/ATLAS/pull/1979) for the endpoint, [#1993](https://github.com/inferstep/ATLAS/pull/1993) for the V3 service | [ADR 0032](../../adr/0032-the-repair-stages-leave-release-4-0.md); tags `research/4.0/syntax-check`, `research/4.0/apply-gate`, `research/4.0/pr-cot` |
| The stages reach their count limit. | [#1912](https://github.com/inferstep/ATLAS/pull/1912) for the candidates, [#1990](https://github.com/inferstep/ATLAS/pull/1990) for the model calls and the repairs | [ADR 0030](../../adr/0030-the-candidate-step-leaves-release-4-0.md), [ADR 0031](../../adr/0031-the-evidence-chain-leaves-release-4-0.md); tags `research/4.0/candidate-step`, `research/4.0/evidence-chain` |

The form gate has its own limit of two repairs. This limit is not the last row of the table, and `TestRegisteredRepairLimit` tests it.

### Line 9: the two client versions

The [client smoke run of 2027-01-02](https://github.com/inferstep/ATLAS/actions/runs/53261518579) passed for OpenCode 2.2.7 and for 2.7.0. It ran on `dev` at `984b269f980adc9731d1d540743c5183567f845e`.
[The recordings](../../../tests/conformance/opencode/README.md) hold the first smoke request of each version.
The [conformance list](../../../tests/conformance/writer/recordings.json) has recorded requests of both versions.
`TestRecordedRequests` replays each request of the list, and `TestSwitchMatrix` sends each one with every switch on and off.

The newest version can change on any day. The [client smoke workflow](../../../.github/workflows/client-smoke.yml) tests each later version.

### Line 10: the bodies of the endpoint tests

The check covers the Go tests in `services/proxy`. A search listed each test that has no `t.Error` or `t.Fatal` call in its own body.
It found 39 tests. Nine hid their expectation in a shared helper, or divided it over more than one function. These nine now show it in one body.
The other 30 stay as they are, for one of these reasons:

- 15 tests: one case function directly below the test holds the body, and that test is its only caller.
- 9 tests: the expected value stands in the body, and a shared helper only compares it.
- 2 tests: the race detector or a panic is the check.
- 4 tests: each one is a measurement on private records and expects no result of its own.

The search does not find a test that has one check of its own and hides others in a helper.
For each other test, the ["Tests" section of CODE_STYLE](../../project/CODE_STYLE.md#tests) applies when the test is new or changed.

## Operation

Lines 14 and 15 are open: their work is not complete, and the rows claim no result.

| Number | Line | Evidence link | State |
|---|---|---|---|
| 11 | The endpoint listens only on the local computer by default. Each request needs the key, except `/health`, `/ready` and `/version`. | [`TestKeyedRoutesRefuseAMissingOrWrongKey` and `TestOpenRoutesNeedNoKey`](../../../services/proxy/internal/endpoint/routes_test.go) | True. K3s (Preview) opens a node port, and the key is still necessary there. |
| 12 | Only the owner can read the saved conversations. They have an age limit, and the documents tell how to turn them off and how to delete them. | [`TestHeaderCannotSelectAPathAndRecordsArePrivate`](../../../services/proxy/internal/session/store_test.go) | True |
| 13 | The logs hold no prompt text and no code of the user, unless the user sets a debug setting. | [`TestTheLogHoldsNoTextOfTheUserOrTheModel`](../../../services/proxy/cmd/atlas-endpoint/log_content_test.go) | True |
| 14 | A release candidate runs in real use for at least three days, and no defect stops the work. | [#1205](https://github.com/inferstep/ATLAS/issues/1205) | Open |
| 15 | The files of the release have signatures. | [#252](https://github.com/inferstep/ATLAS/issues/252) and [#361](https://github.com/inferstep/ATLAS/issues/361) | Open |

**Line 11.** `TestTheDefaultAddressIsTheLoopbackAddress` in `services/proxy/cmd/atlas-endpoint/main_test.go` starts the command with no address and reads 127.0.0.1.
`test_each_published_port_is_on_the_loopback_address` in `tests/infrastructure/bootstrap/test_compose_configuration.py` reads each port of the Compose file.

**Line 12.** The linked test reads the modes: 0700 for each folder and 0600 for each file.
The tests in `services/proxy/cmd/atlas-endpoint/session_store_test.go` show the switch, the age limit and the wrong values.
[Saved conversations](../../guides/OPERATIONS.md#saved-conversations) gives the limit, the switch and the delete commands.

**Line 13.** The linked test sends one marked text through five cases: a good stream, a reply without a stream, an engine error, a cut stream and a repaired tool call.
`tests/contracts/supply/test_llama_server_log_text.py` shows the same for the two launchers of the model server.
`tests/v3-service/telemetry/test_log_no_content_leak.py` shows it for the V3 service.
The debug setting is `LLAMA_ARG_LOG_VERBOSITY`, for the model server only: [level 2 and higher can show text of the user](../../guides/CONFIGURATION.md#1-docker-compose-env).

## Documents

Lines 19 and 20 were checked on 2027-01-02 at `f868714237e7b0255df2a7c5877cc6fda7aa8117`.
This is a commit of the pull request that adds these rows. Its base is `984b269f980adc9731d1d540743c5183567f845e` on `dev`.

| Number | Line | Evidence link | State |
|---|---|---|---|
| 18 | No document describes a release 3.2.0 or the old architecture as current. | [`name_guard.py`](../../../scripts/ci/name_guard.py) | True |
| 19 | A person can follow the guide "Use ATLAS with a client" from a new install, and CI runs it. | [`test_guide_with_a_client.py`](../../../tests/infrastructure/test_guide_with_a_client.py) | True |
| 20 | Each architecture decision record (ADR) that the plan lists is accepted: 0013 to 0024, 0026 and 0027. ADR 0011 is superseded by ADR 0014. | [The index of the records](../../adr/README.md#index) | True |

**Line 18.** This line was checked on 2027-01-02 at `50d0af3de35daf3f792c6b2bc1c95404e2ed1180`.
This is a commit of the pull request that closes this line. Its base is `8d9bd0b385f7ad284acb8ec9f60af490c8e2af42` on `dev`.
An agent read these English pages in full and corrected each old statement that it found:

- `README.md` and `docs/README.md`;
- the pages in `docs/architecture/`, `docs/guides/` and `docs/reference/`;
- the pages in `docs/project/`, but not `baseline-4.0.md` and `task-specification-4.0.md`;
- the community pages, the issue forms and the discussion forms in `.github/`;
- the README files in `clients/`, `services/`, `scripts/` and `tests/`, and the exercise pages in `scripts/eval/aider-polyglot/interfaces/`.

The name guard fails when a tracked file names a removed part that is on its list.
It finds names only. It does not judge the meaning of a text.
The history files can name removed parts: `CHANGELOG.md`, `docs/adr/`, `docs/reports/`, `baseline-4.0.md` and `task-specification-4.0.md`.
They were not read for this line.
The translations in `docs/lang/` were searched for old names and not read in full.
The search found one old paragraph in the three translated `SETUP.md` pages: the steering vector still names a tool of release 3.x.
[#1212](https://github.com/inferstep/ATLAS/issues/1212) brings the translations up to date.

**Line 19.** The job `Pipeline connections` runs `atlas init` and the next commands of the guide on a new checkout.
The graphics card and the engine are stand-ins. The workflow `install matrix` tests the installer separately.
