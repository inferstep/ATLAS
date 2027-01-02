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
