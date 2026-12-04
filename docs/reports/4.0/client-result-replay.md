# Client result rules on calibration arm A

Date 2026-12-04. Issue #1093. Part 8, section 8.8, row 0.5.
The development server used its central processing unit (CPU) only. Graphics processing unit (GPU) hours were 0.

## Label rules

The reader gets the tool name and its complete result. For a shell call, the reader also gets the command.
The reader labels each row before seeing any prediction.

- **Path.** For a read, write or edit, copy the single file path that the client identifies as its target in the result.
  Keep its spelling. Ignore suggestions and paths inside file content. Use null if the result identifies no single target, or for another tool.
- **Success.** Mark success if the tool completed its requested operation. Mark failure for a client rejection, command error, exception or failed test.
  Empty output alone counts as success. An error mentioned in the contents of a file does not describe the read.
- **Test command.** Mark a shell command as a test if it runs a test suite, a test program, or checks behavior against an expected value.
  A manual example with an explicit expected answer qualifies. Listing, printing or running the solution alone does not qualify.
- **Test outcome.** For a test command, mark pass when the output confirms the expected result or reports passing tests.
  Mark fail for a failure, a mismatch or an error that stops the test. Use unknown when the result gives insufficient evidence.
- **Edit application.** Mark applies when the result says that the edit took effect. Mark does not apply when the client refused the edit.

## Blind reading

An independent AI agent read all 150 sampled results under the rules above. It had no access to the parser code or predictions.
No person made the labels. The sample and labels stay on the development server.

| Private input | SHA-256 digest |
|---|---|
| Reader's sample | `04405149dfc0633bc6909cc8263d09e173d634d8f478e04b3018481bb1f0bfc3` |
| Reader's labels | `378384c56cfdb0aefda1a881a3d5f0fdd57c2815f1490c6323e47dcd1bcb9d79` |
