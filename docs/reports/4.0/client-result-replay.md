# Client result rules on calibration arm A

Date 2026-12-04. Issue #1093. Part 8, section 8.8, row 0.5.
The development server used its central processing unit (CPU) only. Graphics processing unit (GPU) hours were 0.

On arm A, the path and success rules reached their thresholds. The test rules and the edit prediction fell below theirs.

## Data

The folder `~/phase0-gf258/calibration` on the development server contains 60 arm A runs with 918 work requests.
Of these requests, 888 have a recorded model reply. The client returned 787 tool results.
The replay reads each result once, at its first appearance in the session history.
The repository omits the records because the development split is private.

The sample contains all 42 edit results. A random draw without replacement supplied the other 108 results.
The script uses seed 261 and traverses the request files in name order.

| Tool | Sampled results |
|---|---:|
| Shell | 54 |
| Edit | 42 |
| Read | 28 |
| Write | 19 |
| Search by content (grep) | 4 |
| Execute | 2 |
| Search by name (glob) | 1 |
| Total | 150 |

## Decision and measurement

Part 5, section 5.4 requires 98% agreement on paths, success and edit predictions, and 95% on test commands and outcomes.

| Rule | Eligible results | Agreement | Threshold | Arm A verdict |
|---|---|---:|---:|---|
| Path | All results | 147 of 150 (98.00%) | 98% | holds |
| Success or failure | All results | 149 of 150 (99.33%) | 98% | holds |
| Test command | Shell results | 50 of 54 (92.59%) | 95% | does not hold |
| Test outcome | Shell results labeled as tests | 4 of 5 (80.00%) | 95% | does not hold |
| Edit applies | Edit results | 32 of 42 (76.19%) | 98% | does not hold |

All five verdicts are **provisional until the 50 arm B results of part 4**.
The final path and success decisions allow at most four errors in 200 results. Arm A contributed three path errors and one success error.
The edit rule already has ten errors. Even 50 more correct edit predictions would give at most 82 of 92.

## How the rules work

Parser development used results outside the sample. Earlier calibration trials supplied examples of edit results because every arm A edit entered the sample.
The parser reads the client result for the target path and for signs of failure. It reads the shell command to identify tests.
For a labeled test, it classifies the output as pass, fail or unknown, regardless of its test-command prediction.

At the assistant's edit call, the predictor checks earlier transcript rows for the latest file text.
It uses successful writes, numbered reads from line one, and successful edits to known text.
It clears its file copies after a shell or execute call because either can change the workspace.
With known text, it predicts that the edit applies if the old string occurs exactly once.
With no known text, it predicts that the edit applies. This default covered 18 of 42 calls.
The predictor forms its answer before it reads the client result.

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

## Counts across all 60 runs

| Observation | Count |
|---|---:|
| Model work replies with more than one tool call | 0 of 888 |
| Client-written user rows | 92 |
| Recovery after a length stop | 48 |
| Compaction checkpoint | 22 |
| Request for a summary | 22 |
| Edit results with language server errors | 0 of 42 |
| Write results with language server errors | 0 of 176 |

The user-row count excludes repeated history in later requests. It includes 92 new rows in the three client forms above.
The first issue of this report counted 20 summary requests, because the script did not know the client's second summary prompt.
The parser found no language server error marker in the returned edit or write results.

## Limits

One AI reader supplied the reference labels. No person made or checked them. Agreement with a second reader is unknown.
Only five shell results qualified as tests. The reader labeled four as fail and one as unknown. The sample contains no labeled passing test.
The reader identified a target path in 76 of 150 results. The path score includes agreement on the absence of a path.
The predictor cannot see the workspace. A numbered read can omit text beyond its displayed lines or the final newline.
Arm B can change the mix of calls. Part 4 completes the comparison with its 50 results.

## How to run it again

Run these commands from the repository on the development server. The label file is private.
The scoring command prints the agreement counts and the input digests.

```sh
records=~/phase0-gf258/calibration
labels=~/phase0-gf261/part1/labels.jsonl
python3 scripts/research/client_results.py --self-check
python3 scripts/research/client_results.py "$records" --labels "$labels"
```

To reproduce the blind sample, use a fresh private directory on the same server.

```sh
umask 077
reader_dir=$(mktemp -d)
python3 scripts/research/client_results.py "$records" --sample "$reader_dir/sample.jsonl"
sha256sum "$reader_dir/sample.jsonl"
```

## Appendix A. Input file digests

The 60 SHA-256 digests below follow the sorted request file names. The names identify private runs.

```text
36d41e0462710f725307f9228d0f952f1bebf1e9a973441526238c0432191ee6
cffa00cd7a27243a5f2b2449602d98e37c5ae4352912bc4be730670fd082e658
860f93c881b8a9c679ef7758ce548a8cd745c09084bf210392a842f786221e38
ffef5208c953660f64be417e63275a7640cdbc5c2f70c5f95da8f9c7493fec17
22ab3c5a0cab1e0476ade1ccfe0323f70c26a7df0e92a6272b27f60c839482bd
33f47cf2aff76c82d2ec48190a64a7269a2d21285478540a7fbda7f0cdc99705
02887036339469f1d6db80c52ad2e7d80f4942c1c35b737f6f0a59ba1545572d
ddad96472a3cbea8de4ee1d0879b6e68373d682b885ba700c59d427cffb96731
9cefc88ffc4ac8168f2d0505299db7ce328eecced93f8d905f1348c750142d8f
60f2056327ad93b9838b1fe8a5befafc74b5ab0a3ed7030599ba3b78b9c98b41
553b67c699984ad7d377631e49bd72d89094e6a6bd1a8362061334192934033e
e9f5df7f34a23212fa98f837f0cb253872a5cd509bd67c614b72944dfe3b4a7a
9240beae8ba7236e3a82e48374eacdb595eb26fa3ae7b7214b4ff8e892b3e560
9ba717f9472f826416ae14cae3f2050c74b43d97f792ca5fd44d845b346f5d57
fc6a7211085789fb53f2613ab9ef71bdb47345a6b03538a2e3ff1d239ad6e10f
cb8a05dd62db7f20034bffb64a186930e57e1c768f8907cc6a56ad9928823218
8fe35afb28d182702543c7f36ddc973c37105906a3a2b3b67428beef34b2afd8
d152b570bb1be3a60261a3d77396562c85f686b578e40f2c60b8505be70fedd7
2ae91ae685390078371250d0f75d70667e69ee4266df58b4d0f363e1e96bc859
32bd3892d9079951c10632a07c30888183454db4b74b0a53225c4fdabf1ca120
caf161340d99829a4f0403f55a3f6c82b9854c0da9d52e7428cb11f411a85f29
148f9751352ff0cbc58b103baf014385178bc3487bf6453762e4949f4aee627d
050bdda9600272fb4f9c7be8b02dfa8054b490b9679b973bd0731ec8ccb048e8
5babb3fb8d2bee851b64a9a7b21dcf3129daf63deae2794b638bffe8723952f0
4b0a41dc63ede417ba4437afe73e6b1de0ef5f5fcae296b1abb3930c270bd371
3d002e6db34c1ef853c20d6a1f2643c7e4ab93b00566d9d2c44945bf47d0b6e3
27d81edb9dbe3b87b11f4a1ba37fe80eb76aad5282bb6a8b4639ee088ce70788
297399b1c21d2f36274e6cf9d1ec3eac8ad4ec47a5fb6eed429afffb1a85a9c5
711f3d6ea51b3acf9d120a5609bd677f011a7e88d538d9452c5f3335e35c1a16
b868e9ab9db03a12081259f702b9da936e719e6c010bab9d522fcc48c3dd6bd4
2582c5d87390211a4ca0cf0b641f9a7faaecfd8c24b198c7fa0ae42b65b51747
ac5ec4154fd2c1965ca92896e681d4e5e498a1ef6d891a2ddcdb75cbca1b408f
6fce813141a3f836c620a233231efd3d2964ef98064f1c442ba3bb59dd7dc280
84c05b64f922f21cdee7ebbdc7effc3b2ba212f962372b363036914c53e2e443
1eeb274deff558ad94034973c24bc909f7d86ad79d45a188452e5492da620204
8e40d06181c9a0e4d8a7888c36f8be9327e59ece33219b66c444a61a50fb3fa6
7c0e2de9f0ce1ec5c1995d6fc4018de9ef87d95b10e9cd062286ebc29cac2c40
90e5fd9b617e2e0976a140f7bf5b1a22b9054e15d11c5a8404356b9105a6c6bc
76412191ccdbf0078e630d9d09a4f03c1c888f19ad043a7faa19c890fe6fcd1b
00a7d6645cf4a8e427bf69241451738e782281920ce7ab3ef93486c2363c1255
156aa652b522cc7845788f77d37cf003672b1d2079cc8432597aaf812e941536
dca1e6798e082827246e901bddabf53d8e183e83462e18aa8ab2cbd74cb2c240
dafc007ca7ba56a95da01a2c3042835f6fba22d1100e261f3225189aa49a068c
41c1cddf222c95052c5b3a53d68ef8272ccb937dd038c6a9f4dfffbe77d8b97f
a951f2ffd4ec201aa9f235f4e427652201f145bcbbf74483110859ee738fa0d5
54fe4b039586790e9af0854599a88f2f2293e12cd8fad83b08cf817df1bd5e02
9a3a2c0bf7624bd10e93277934c64bab8e91e4a058c8ff9d1f9bf44db3b829f9
c359a9cccece11d66b196bd50b7408306373ef605acfd1a1afe107d2d23a2168
a079c4e5eb09aed9ade61ccf231a0defdd366ca28aab0f9af6522ac7117244af
3de4683f1766c0e2c20858a4dc8b21190ae1ce15b7750817a7034d2febfaa505
9adcf83810b61685b72cf0ea20a963ac5ab0facdc9cb492997bd2886ee09a2a5
94dc37e2a03c2eb9cc05d792c249ce9024a6497cd410b0e0079b9bb90bcb9dc4
cc0ee26af421e6e42e36e24d78c1157c4157c707dd989e509f125951c0f253b7
784a31f3c1d387818122225b86298c900831095a976a4cd660fc555846c1aa45
feac172926a853d1f638ebc15d543a2825cd9e4e1179ffa1d17a20f14c795164
f585979f5b0a0932471bf4c1dedb85b5549475ddac6eb5e4c00db151a4f2c172
21bfc5588766141b8e9d9993cef91bf8856fefc193be40f93445c523f608feaa
721915b5b839664b9223154644d0da44735314f4b5beaaaa2b43ab53009c7e1f
1e1e7e2c7db43a98424deaebbc0a7babb7c827caf90d3d3ddc80edda338699b5
b940cb0e3d52daf28b55f0d50f558da7b8cb6e459e21b2d8b1689e30bbbbf42e
```

## Appendix B. Blind reading

An independent AI agent read all 150 sampled results under the rules above. It did not see the parser code or predictions.
No person made the labels. The sample and labels stay on the development server.

| Private input | SHA-256 digest |
|---|---|
| Reader's sample | `04405149dfc0633bc6909cc8263d09e173d634d8f478e04b3018481bb1f0bfc3` |
| Reader's labels | `378384c56cfdb0aefda1a881a3d5f0fdd57c2815f1490c6323e47dcd1bcb9d79` |

A second independent AI agent read the 50 sampled arm B results under the same rules. It got only the sample and the label rules.
No person made the labels. The report recorded these two digests before the comparison ran.

| Private input | SHA-256 digest |
|---|---|
| Reader's arm B sample | `610516c3c3f656de38fe70ea8938220df51b8596a796f1a435aa107ddc5cfa51` |
| Reader's arm B labels | `e5e99638d3b8002699f1e47e4f3956411d61d6882aec3f9b0f94313c7a021e77` |
