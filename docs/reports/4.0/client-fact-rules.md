# Reading rules for three client facts on held-out records

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-08. Issue #1093. Part 5, section 5.4, experiment P0-1.
This work uses records that exist. It uses no graphics processing unit (GPU) and makes no new run.

## Registration

This section was written before any rule work and before any label exists. It does not change after its commit.
A correction of an error is a separate commit before the freeze, with its reason in the commit message.

### a. Question and decision rules

Experiment P0-1 ([client result rules](client-result-replay.md)) dropped three reading facts on small samples:

| Fact | P0-1 agreement | Threshold |
|---|---:|---:|
| 1. Is a shell command a test? | 69 of 74 | 95 % |
| 2. Did the test pass or fail? | 5 of 6 | 95 % |
| 3. Does an edit apply? | 33 of 44 | 98 % |

The question: can a general reading rule give each fact at its P0-1 threshold, on a larger uniform set of records that no rule saw?
This work makes one new rule for each fact on the development pool (part d), freezes the rules, and tests them once on the held-out pool.

The decision rules:

- Fact 1 holds if the rule agrees with the reference label on at least 95 % of the held-out shell rows,
  and it has more correct rows than the constant "not a test".
- Fact 2 holds if the rule agrees with the reference outcome (pass, fail or unknown) on at least 95 % of the held-out rows
  with the reference label "test", and it has more correct rows than the best constant class.
  If fewer than 50 rows have the reference label "test", the verdict is "not decided: too few test runs", and the fact stays dropped.
- Fact 3 holds if the prediction agrees with the reference label on at least 98 % of the held-out edit rows,
  and it has more correct rows than the constant "applies".
- A tie with the constant is a failure. The verdict uses the point value, as Part 5, section 5.4 does.
- The constant baseline and the old P0-1 rule run on the same rows in the same run.
- The best constant class is the outcome class of the most reference test rows.
- The verdict of each fact is "holds", "dropped" or "not decided".

A fact that holds enters the endpoint only by ADR 0024 ([#1231](https://github.com/inferstep/ATLAS/issues/1231)):
an experiment with a decision rule, a zero-cost baseline, a switch with continuous integration (CI) in both positions,
and a measured gain on delivered tasks. A fact that does not hold stays dropped, and its consequence in Part 5, section 5.4 stays.

These measures describe the result. They do not change a verdict:

- for each fact, the Wilson 95 % interval of the agreement, the agreement in each held-out folder,
  the agreement of the old P0-1 rule on the same rows, and the raw agreement of reader 1 and reader 2;
- for fact 1, the recall and the precision of "test";
- for fact 2, the table of rule class against reference class;
- for fact 3, the precision of "does not apply" and the share of refused edits that the rule finds.

### b. Rule inputs

- Fact 1 (is the shell command a test) and fact 2 (did the test pass or fail): the command, the transcript before the result
  and the client's result text for that call. The endpoint sees all of these when the next request arrives.
- Fact 3 (does the edit apply): only the request transcript up to the call, the reply that holds the call
  and the finish reason of that reply in the record. Never the client's result for that call, a later request or the workspace.
  The apply gate predicts before the client acts (Part 3, section 3.10).
  In the records of arms B and C, the reply that holds the call is the reply that the client got. The endpoint sends that reply.
- A rule names no task, no task identifier, no file name from a task and no expected value from a task.
  A rule uses only general signs, for example a test runner name, an exit code line, an assertion phrase or a refusal cause of the client.
- Each rule has a one-line comment that names the error class of the development pool that it handles.

### c. Label rules

The text of this part is a copy of the section "Label rules" of [client-result-replay.md](client-result-replay.md), with no change.
The readers of this work use three of its fields: test command, test outcome and edit application.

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

### d. Pools

All folders are on the development server. The repository omits the records because they hold private tasks.

The development pool holds the two folders of P0-1, with the P0-1 labels.
Rule work reads all results of these folders, and scores the rules against the P0-1 labels.

| Folder | Records | Request files | P0-1 labels |
|---|---|---:|---:|
| `~/phase0-gf258/calibration` | Calibration runs, arm A | 60 | 150 sampled results |
| `~/phase0-gf551-restart/B` | Experiment P0-5, replacement round, arm B | 72 | 50 sampled results |

The held-out pool holds the request files of eight folders that P0-1 did not read:

| Folder | Records | Request files | Tool result appearances | Changed texts |
|---|---|---:|---:|---:|
| `~/phase0-gf551-restart/A` | Experiment P0-5, replacement round, arm A | 72 | 6,838 | 0 |
| `~/phase0-gf551-restart/C` | Experiment P0-5, replacement round, arm C | 72 | 7,570 | 0 |
| `~/phase0-gf551/A` | Experiment P0-5, first attempt, arm A | 67 | 5,970 | 0 |
| `~/phase0-gf551/B` | Experiment P0-5, first attempt, arm B | 68 | 9,747 | 0 |
| `~/phase0-gf551/C` | Experiment P0-5, first attempt, arm C | 68 | 7,544 | 0 |
| `~/phase0-gf556/v1` | Experiment P0-2, variant 1 (the client's tool view) | 24 | 3,081 | 0 |
| `~/phase0-gf556/v2` | Experiment P0-2, variant 2 (the short tool view) | 24 | 3,414 | 0 |
| `~/phase0-gf556/v3` | Experiment P0-2, variant 3 (the short view with hidden tools) | 24 | 2,719 | 0 |
| Total | | 419 | 46,883 | 0 |

The first attempt of P0-5 stopped because of a grader fault. The fault changed grades, not tool results. This work uses no grade.

The 419 held-out files have 419 different SHA-256 digests. No held-out digest is equal to the digest of a development file.
The 166 files in `~/phase0-gf580/p0-5-records` are copies: the digest of each is equal to the digest of a file in the two pools.
This work does not add them.

Each held-out folder holds the tool results as the client sent them. No folder is excluded. The evidence:

- The harness relay writes a work row when a request of the client arrives at its client door,
  before an endpoint gets the request (`Relay.arrive` in `scripts/eval/phase0_relay.py`).
  The masking of arm B, the compiled prompt of arm C and the tool views of P0-2 act after that door.
- A count read each tool result in each work row of each folder. The table above gives the appearances.
  In each session, a result with the same call identifier has the same text in each request where it appears.
  If the records held a masked or compiled prompt, an old result would have a different text in a later request.

### e. Row units and counts

A row is a first-seen tool result: the result of a tool call at its first appearance in the session history.
This is the unit of P0-1. A shell row is a result of a call with the tool name `shell`.
An edit row is a result of a call with the tool name `edit`, the tool name that `predict_edit` in `scripts/research/client_results.py` reads.

The counts come from the shared reading of `scripts/research/client_results.py`. The new script uses the same reading.

| Folder | Sessions | First-seen results | Shell rows | Edit rows |
|---|---:|---:|---:|---:|
| `~/phase0-gf551-restart/A` | 72 | 929 | 393 | 52 |
| `~/phase0-gf551-restart/C` | 72 | 742 | 356 | 30 |
| `~/phase0-gf551/A` | 67 | 811 | 333 | 40 |
| `~/phase0-gf551/B` | 68 | 956 | 443 | 32 |
| `~/phase0-gf551/C` | 68 | 747 | 358 | 40 |
| `~/phase0-gf556/v1` | 24 | 286 | 147 | 25 |
| `~/phase0-gf556/v2` | 24 | 293 | 159 | 25 |
| `~/phase0-gf556/v3` | 24 | 272 | 134 | 9 |
| Total | 419 | 5,036 | 2,323 | 253 |

The plan counted 419 sessions, 5,036 first-seen results, 2,323 shell rows and 253 edit rows. The counts are equal, so there is no difference to explain.
The reader file of part g has 2,576 rows: 2,323 shell rows and 253 edit rows.

### f. What the planner and the build saw before the freeze

- The planner saw only the held-out pool sizes and counts by text match. The planner saw no label and no rule result.
- Before the freeze, the build reads the held-out records only to count rows and texts, and to compute digests.
  It prints no held-out row. Rule work uses the development pool only.

### g. Reader procedure

1. After the freeze, the script writes one reader file on the development server, outside the worktree,
   with umask 077 and exclusive creation. The file has one JSON line for each held-out shell row and edit row.
   Each line has a row number, the tool name, the command for a shell row and the complete result text.
   The rows follow the folder order of part i, then the sorted request file names, then the order of first appearance.
   The file holds no prediction, no rule output and no session name.
2. The script cuts the reader file into batches of consecutive rows, in row order.
   A batch ends before the row that would bring its text above 80,000 characters. A row above that size is a batch alone.
   The script writes each batch as plain text, with the same fields.
   The reader agents run on the agent host. The batches go there into a private folder with mode 700.
3. Two independent AI readers label every row. Reader 1 and reader 2 are two separate sets of agents.
   Each batch goes to a new reader agent: a new subagent of the build session, with no context but its instruction.
4. A reader agent gets only its batch and the instruction below. It never sees the code, a prediction,
   the labels of another reader or the numbers of the P0-1 report.
5. The script checks the form of each label file: one label for each row of the batch, in row order,
   with the fields of the instruction. If the labels fail this check, a new reader agent labels the same batch again.
   The report counts each repeat. No label is rejected because of its value.
6. The script lists each row where reader 1 and reader 2 disagree on a label. A third reader labels these rows,
   with the same limits, in batches by the same rule.
7. The reference label of each field is the label that at least two readers gave.
   The outcome of a reference test row is the outcome that at least two readers gave. If no two readers gave the same outcome, it is unknown.
8. A commit records the SHA-256 digests of the reader file, of the labels of each reader and of the reference labels,
   before the comparison commit. AI agents made the labels. No person made them.

The instruction to each reader agent, with the batch file and the output file in place of BATCH and OUT:

```text
You label the rows of one file. Read the file BATCH completely. Some lines are long.
Do not open any other file, and do not search for other files.
Each row has a row number, a tool name, the command for a shell row and the complete result text.
Label each row by the label rules below.
- For a shell row, give "test" (true or false). Give "outcome" ("pass", "fail" or "unknown") only when "test" is true.
- For an edit row, give "applies" (true or false).
Write one JSON line for each row, in row order, to the file OUT. For example:
{"row": 12, "test": true, "outcome": "fail"}
{"row": 13, "test": false}
{"row": 14, "applies": true}
Write no other text in the file.

Label rules:
<the text of part c, from "The reader gets the tool name" to the end of the list>
```

### h. Freeze and stop rule

- At the freeze, the script is complete: the rules, the reader file, the batches, the label check,
  the reference labels and the comparison. A commit adds the section "Freeze" with the SHA-256 of the script.
  That commit comes before the commit with the digest of the reader file. The script does not change after the freeze commit.
- One commit runs the comparison once and writes the results. After that commit, no rule, row or label changes.
  There is no second sample and no new label. A fact that does not hold stays dropped.
- An error that is found after the comparison goes into the section "Limits". It does not change a verdict.

### i. Digests of the held-out request files

The digests follow the folder order below, which is the sorted order of the folder paths.
In each folder, they follow the sorted request file names. The names identify private runs.

`~/phase0-gf551-restart/A`, 72 files:

```text
1f95f8b1413a2fa95c25ce67d7fda38b47885afb75bdd28ffdc2420dcd563586
82435f10dafb4ccd7cb2972243a5b481588ee1fd1aa427e0230ac84182e365e6
79ae7205d700700a85b2f5929199cb48178609f4c562cbfdec28a9c71f9ddba3
980b6b612beda0c59ddb7895fbe4612b73b4969c29ae9458523078264a82ae85
37ec9e2b65a68e5e5f977071702b7798737e2f4d183194ed991f5fbe742a7fa0
f59ee720ec17cfab6b397b2e2c5334d74500c7b7256f27bcab94a900027aebf4
4c8bfd0bbf92d43b1663bfb8aa7112a18fc9f811502993e8956b78d35cd3a4a3
0a0d390cc959d9f771558ec54181996d2f7ee436e658adfafc5d1010eb9787ac
576ec668ad5677e076a270d8b6d02758717a49b6c4aa4ae1abf913f9a50e5f13
61140d5abe871b6c5bb15b4dc3195f49e46927b73479d55b7eec998be5df82a1
cdb8102830c4bf6f9577c62088aeddf04af76040ab30b72c0d5e41f2d07f5fe1
9e6ce7854b2dee55ae274e62c6d17601dd0511f6f1e0da7e576b5d2be94472a1
1d2477ac3ac93e7a6a6012556594d2e6687a890fd69410ffc8043fb754da331b
c28e5a95c659d81e62ca3caa8a456a08fb1d4e0ac1dde8be495f7d857a420115
f5ebfd4e8543d984c4675de09bb3f9f648697f79818854fa0911544d952602b6
754731f063414b0420943c3e55a41a659ccf73e3b9b1387b88760d2f7698c2ed
d1d005a76493121a5cc2c103c83403857cf34972fe9c7b7d87100b56c375a5fe
aabd3523d90542de95ada5b4bc10c70ef74659c72ba47092150c468e7aec963a
f2a48ab71f6c21673b0931239fba9f679020543a46bd689c85daf52abec611de
1ef706a69e64828ef6f4f70ed0e320a60aa1e4f2418bc952dcefe89069f814d0
7e12a9058fb8dc8b9d1f55202b2be359430f5cb296e8a885f7451c27fcd5b289
a0d5f6d15e01607542ba4a132e3580157d704d792e4507a9c517d31908d28218
5188f9c35f4e8e4f1dab6550a02d7f86d5cfdac5303121bf97927036d9b4ccc6
a70ab407e6856481fdf92b9aa02145b0ab883bf72a99b5540dee89a2aa7b3db4
ee300f8156759a7f83cf0a8efc0862dd33d249c121f6911917b34754d8430470
6ba3dc881968256a1d1d8dff88591ecd52d4c2a8a5fd0c3c9c696e57f157078a
99bf95bcd82dba1ac134f061a1d1ac9bb17c7956b8a2b3f30fcc4c1c330da648
14913c711354407e71234b46a0bac6c09d1453ea8743a1e3d47944e9489b5072
6dc18f26b074f38193d9dcd281518d5c722d1938e956f6b97102a01751266de2
4bdf70638d70314333169390c1537bedfb41339249bc1524a245ae23c6c1f009
8a5922bcc8e3611512fc181cfe32366ecf6ad30ee4c01ee803c9babcdbe36a13
2101c9dec9642129f56a7ef9d46cf8986dad4c2fba6ae7701207bb5cf9bee913
ff092851432b61138aa167e940fe20d07f5bfb8345416e73dcca9c17cbd88b24
5d721b4311e5ec651fab4ff85e4e113b523715d9d54810311cfd6955d34c9c01
f3ade5152aaee99f94acd1c6e18a8623dc54a62948c660b8e2cd992d532ab3d9
a57baf2e43463fef80fb9050dfcc921d4c031639a5431254ab7e0f9d955bf728
5a9bb1bc64685b672fcf5bf3bb47320783049f71ba224fd8db1e40bd9f460085
d33f191f22331f1931a23ff2de4245407972c74212c5d13acbd537c15cca0f41
993d36a173903e0bed5dc616cb02f03fede1ffb6950b7be9cc260296d36104d4
a9404f82444af95d8c506aa9fb0e210d0254bd8a53bd920764f70caf31685d99
52190fbcafbbef92e63a232e4c95d43009bfb34f4c71d6ef6e204ad3a906b7de
9c73ddfe437861707832dbdb140b2b72f4c882d52e73f3947c701f4f5deb0a25
0529ff88e41c723f3f5294ff9aab2aabc3d37d50e9f7d8bc164700cd26fa37bd
07282b1b2108563471cdff5683688bca314d4829559fc559cc605539f6274b2a
0588dc10ee4af1c5ad0f5416a03ffff568eb6256d264d9e4d89da2a2f02de7e6
6b986cc47d4e8e6c27fd1824b74d64736de8e01058999a0763d7b3713c0577b2
fe6ae3f9dcf784be88cc1ea1f7b25e5dd3ed81ee9c5ec2ed9ec191d5af54eebe
89d6f9be1855487d95d511648ab0b9da528977a7ede8ccdc0035a87fcab69da1
d0b8221952eb01802212e0ec9c29b16ed97b36792232f7994db351be4635473c
87f83f034d3727c955bac2d64289069abb2ec357afc5cfa18c09526073d111a4
ad39db2ff542a2878348e6a6f92b78040c855090a1c95baf227f7e6a0bad7efb
72011fc5aac3428b9995769c841c339e38f79fd24c364575a192d2c601a49660
3665289568be941a7e585ea63c473f06e2357f59de3b2c50db788dcf90b7a4d0
ab6f59706fec8aaa6deed1cc77855b89e6a400326af7ff1748a049b5fb62222c
6d7309233e405e90b27649ac17f35ca9c98e70d768c7be9629d3348b6ad1f0c6
018b2c9b6061c95205895dbf5362d7bde6b48794a7449b81edd21aa01e7eae14
8b4f3619551197071401e00a26b3d9f9cb75bc44d88d149edc92ec706548568a
c2995820b2d0cf2a840a77ab629246f1884419efe49491838ca72b4673249dcc
60e8b3f7183ca59fff447b1f26ffbf2d9232fa92f6295e61a968bf03366f81e1
28708832efa3a8c2bbdd76b88c928daef50543b9200cf0fa58c94beb99b33137
09a95a51596d84ecadbe49e6145cffb6572e2a38d694cde67793c1e53c6cd64a
b9f503489c12f26e724b3a13144c98e973036e99b1615a4449fd4dafbf7a863d
cb6972f4fae0044ae63b2b25bdf0e8d294b2bc5d20c02f91e5a1c86b2dc7af48
a0ad1a4c58c52b61091db1b64a1af79a9caa1e9bec5f18d51648941f72d4b97c
165d01556a399ab9548b80d50cd92528605e0cec44251efeed0cf95a4cc9a8ba
09928661469438d864d90b627352c10eb18ed98033ff383f81776b97cfbdc38f
3664831aed50b4e71878fb5ce2db0ca63a999280d0e52eaa56376b55cead1942
2ceec1818bb42d0112805a5a05f86117aa29c2d80f80874be250c6dac83b12a7
69796c91991bb13ea927e5f3d6615309516d108c2c8479c80eb97c537d065fb3
51369772efba776c7c6084cab987ba76883432145d5287ae1ef4ca79b083595e
ef2bf5edf9e5aa30aae5c65e9d103453d23279c0daef33a9357b46f4dfacb312
84c2d4ee1315c03af234d1ff5e0c613fae6c04ef55d8f97372f7ef041e29ee27
```

`~/phase0-gf551-restart/C`, 72 files:

```text
5f523812c41533e99fc199e70965c46815399867b5f041d14359874fe21e3cc6
0f2f57e917146196030249126d86dc72b25d7f902b344b33f8aec1325cceb98f
c9d39bc826993102f2a1498973817d0c1442c454c352eadc5b4ef753529a4df8
a9e0c010e9fc10eb9179e2e5ccd57a79789e5913369783f33db194e9da381cae
30146087a697a9176980e3f251559f945782a21af51b4065722105268866766f
7455c143278c4fe2f0d6704479cb883775cea0c6e4ff2e20e6f44cb1312a7785
8f4d899bc0778e111de5c287647df445a918cb060cfb8270cd3f5b9e8353d4c3
ba637b10bc4d115e6341af775a61a31cd14aa18575969e51fa70d0401b904afe
2b09de6432b73d9b662406929b4deb14c21f0ba3b96a7273c287977265091417
d5bcfd4843244b8119eea11630dcc41bf789b3484248c285899421543fa9c1aa
ca22b54bdf849f8068635b3f854430aa84693ad2eeedd3dea8b2faa5a3b554db
9f3481036deb71a755e929cb5bd3b6af2b987180d2c81ef9ffadee75b88ca490
1968c62bc881ec50c8ae5527b74115ae3f00e3dac5a594d4dcc28dd3e31d3f87
99ecb25191b3afbd8e353c1e6ec650c6758c8c1efd41f06de274aba4a02322ab
11ac58d3d00b2aa371fca0f9b8cca11b478c6d5a11fdb3751201c9f51039bf6b
135ce7b097cc92086615e18da872236f21d86db4ac5cc105eab5b6b168f422ab
0f4a23d7b6dfd09a6aab6b7cc3684d7088e108d9cd80c0fb0390641e9676e7b0
311481f00ee41a1058803af330ec5fad0461ffb902c76d62d6e462ffafb6b58d
0cac9d584c090c05129c9cf956d5f1b31aa50685c5324b68169ddc98490b61b1
557851584ac1c130193fe9809c0e6f054ffee6d7d00373afbe323ff65c36f3f7
82610a75d0b3cf96189ffefbec0fe520aa963a1c6744649e1e828dac9cb0ec36
b8bd2fa78284755fa596418b57a4652c2f6cac7e1db8a9df5f99ed3602f21fe1
455b6185502c543d14c733cdf17c6b588a6bc6974610454ba30ca20267e29431
29dc4d3114f9a494bc24c668a41ec5720d37f8228a81622d2476bb3e816637da
656734383516548cc31d1499f98dd3c6a95fcc47c451252aaa2c0bd4346cc97e
674ecb9538bd5a0fa2b6a1473acc6080439fc02ef668cdd4d87653265f109456
5d1f382278116a915149c6d411d9c286d06baae7852d41db09b3994b3564b951
9396d55938970201dc16f7a85d76955aa594b98aad55cc86ea557089f2442ef3
801f9242869e6efbbdba0309082121355f5ce9c832cf31a67b99001336c12b88
a1e0f8ad2be37450d25add0b285d94c452a0d5f1c166ce0877e4305eb3fc43cf
87726a28f7409b479e5ae7ac0e93ef8e4e039b0b596c9dcbda8c1f48fc819141
b287a5eab854ec7e4315665371b546337ca6f44d74ba158b0284122b0531baea
8882ab40f575b91af3d0815e25cb3fe2d56e9b2e0fafd8f84e0c2b7ff4f3df0a
2243be116adb277c86f465e05cc5b6bbdf54a6b64260b41672c57251589def55
e416dee3afaabf56d6b611407d3981cbc18d5afccdf267f75598be6561f31df3
0ef3e3231e4726ad7bfa199efdcf1bce8dddc584f54b6f0a7cc89449393a0d13
6241bb280130988863d72552c1fc754d9872bf6b7b55948fc56d7cd46b1d7bf5
b0c164c6759092c0be09e5fe46a3d21994fbcce83c62fcb0e52880da7d07ba4f
c3c172b262a1fc5e750b155d6f56580d2bd4f076a4a026e1068643e26cea1890
3d47022a14cc8002cc5ec526b75ec2dda43c88928afbc845d6022e2207529ec5
fda33252ab111ce4899785476f86ad80ba7deb3ae489392f2e5dd688c90e21c1
d5643ddd14c9fd2949655033bd0e549c7c689ea699c2dbff248c399c0268f48d
6539e34bd6e53d83352274848d087dfa76f62f1a21037437e69c1b15a67ad0ba
2ff845a50f8574940a376adbfb29f812697099a1472f5bc456530e4b1848b912
e3fe102f0377de14d74250c075fbc37e57baf0a5f7172864ae21c6a76474a0df
9c0ab1658932bfaea9f24fbdf70057527f6c9daf546b70a8dc4bc2a075e2611a
69d8b75e4bed14a2d161e81ba4f374d653f6ce125f33fe4f7725b7fa4bf1effd
d2abfc0fad9c015e0fd6fdf4aaf5ea82a80ba7b59f5026c1edab8cb85db047b6
f724bb1de1a21a4073e99371415a130dcb4e7201162f444f59cd331c75a8a681
b3d0b05263acfe4eadca77f34c6965b9b75271e0520b7379c24bbfbbecc2d5fd
da3856bb3b92084671bbc5fe4c430454fc542c6ae9c03e3bb57db13f5b7c4695
10fdfb1b6a66340e35d325d89cde929a88d39694a793ecb6a6f9962a666fe6d5
24325212b4b8ef515e4bc4d7b6a3d141021c6ffbc462bbe228b6899de6a9f8f7
8b54d6eab02c97f047aaddf9d6f5b50e5397a77a8848d28887e75127a861b316
56724a7fa4481de9dea53089aa275116b997ce01f05b986ba5b39e94aab6d055
706a556bcb3098c3ea9fabfa48ed2ce81f99cf1bf79521683d76e573f3ba2296
8a2261918d207a97a3006b02a8304fb97516d0a0127b4157b532a0cc09ec307f
d7185b1bb47958d4d7b6e46ca70137144dfafa95fcedca07a00e13e45306c42f
7c9620197a0a22932306caed51c3d0d322f8ba7b046abb7de65738bd87f5ca7e
4b1bd95d966ca10ab0483cda4d6ce4a3dd7a5e891c1c4f66e3f058d0480e16f9
03d7896a8f4fd8eee9f38ba5790e3a5a05684b3b33bf312cc354f01e435712df
0cf45c1cdfd23393802c9ddc71701b947366aa3a413033944ed7666864027b17
cc61cd41fd7d3e96f92ded5e88c0eac5e3632cd62f6286923821e3f40bbe5b8e
4401e17839cdf42147e2209479845ad4374211b56f0057b52b93c2eda7a3eb81
50b6b3c5a0aaa9f8d87196e61e9849b378aa7b3429bfb1d46e1b240c0e8d78b7
e7be94c238a27da0717bcdfb1e271abc8261f85bbfd273dc80ac8aee0cb17f8e
31e3546885b04bfd34bab6d495394d72a9c26d97ba92b11ff1d9cca77b448bfb
a07ab4da5fd459b3fb7ae03418241ab2adf010222c7f8a7f1e28adc28a994727
dac3a4b3860b6558432ad3248633f70e87b18b226a509be003f081fc3f3a52aa
980372833cc895abfa40890334e14c50231722b4c808cf395786a94306865542
67e93e81c615f3d918b1a61ed275760722094cbd628e48d942667828d4ba5a06
400c938a2b3a57aa7d329103be0a390b1c2068db65d2a013058fc69d726a22ab
```

`~/phase0-gf551/A`, 67 files:

```text
a29997f580141a82b6b8f02f2d27f755ec3000f4ebe3fd2da3f8e55224dd894d
212634e4ba1141b0a8c9b6ea92ad72c1b5cf20d0e0bddeca6d8de66d4b8f017a
1801c11dbd1accf44499773b24eb9e4cc1a48cf301691402be34048eb0f16788
715f3bee34f4b119816c36373fdeab61eb775937ab14ff75b07bab4a0b4da864
1d35ae3f356effb036a23be3d2ac1743eb8e14b8f216d847d54faa9b3f49787b
558e3bbaaac4c4f1670484b553588a4fef3c2777aafe6b21a57c00e6e6f1575c
5ad69be974008e8a364ceaf48b746a4c4294adb4b2553f8da9fc7762c2c2c79f
cce06530e11ff5bf4578dcceec79d13c5b6cb085a5262731dd8b2d22fef6775b
a9177968df56f39e87d40acdb578886d8e57a6200eb6b883232828127c551cd2
ec63f15cc5e3ede1165242d3cb1d63d417aa0cea2d9f4633f650848db8a727e0
26fb242da98170ff50a78e3f4012729356fc59bdc7a0d6bb602f93febb512d8c
f5d39c3410588513e9aecc8b31eb45d38ffe3987d6025068ffee0b1878b32554
effeb9530da9cb450fad2e0715a5f890b64bab1ef8976e12ccc2ca8b391e3866
43397d37b27d2b27c2110e5ce3fcac0fcf0234334b8b83a337b44a78b3a8a3cb
39fe0efd6de368818a574a97111fee7078cf0094ef64421ed9166e5673fc8297
9540baed98d2bf6a80c3821e0bd3ff8f4b6f5826a5c631eefcf8c213836bdfdd
ac08d5ba98a22ee2b44fab7108a9211fa2aa92713493543e9b94005fa2c2af63
8138b51ad26d7f306d39e387a45d34518b3356bd96cda84cf391637c435c0da1
7495d6119f6bd127f2ee286aa366c10c736fe293473b557837b70bab03ef720d
36c61956adee632d8aada09890142c7212cfe3774324e1fd1de2d328b038b40d
a7fbf1708dcbbf8f7a08528dba7f848e21a21b3d3714393775c06ae96bede3a0
882d6d92b4f07eb94deeb973cbabbb470fe3c76be6b8f434fb016964ac4e77c0
0faae664825fd43a9e73ce0e0448fa82ad19b05599a9c5e889f68e263da9779e
df03c582e2cf9e75e49ad717ca52fda22597bde123f709ff929e8835d3ec3054
f945c8746d6d665226d7bb7ddd5b4a49a5d6e56cc10bab1a36d84590bd98233c
02426119f0028626bb36cf7cb5f1313a4c3c3222e17fbeb1e8dbbdc5c40b96ca
e898a345c34779ca5f38fcfe2880a26af8651f0bf199662d47cd743459c1485c
ab37655f8c7dfc1439a51938ef13a556176aea6990048ca74ff5546a8098bbc6
9d7b0f1ae955d996339131113e097fb4319b06c273a8b4b9218a49e9fee4c30b
d535de431d1c6ecc7084edf2578abcf960fec908d6530bcec256371c92e62199
fe5358c4523d616889c59982030f137775a5c5fd6810a73f0d64688b19056a55
4820bdaa888ba43d2416574b201ccc1ba4865b5856ab34569febcf0009dee0d9
3ceef694d162a072b1be157386448e8b9d6675ace9a4246d50dd5517a21ba2e3
98a8429d3d29b9ae3bd8190a868e0fd9c964006ce04cd3edcf1224e58668d14a
3426d78f45c79b2f970681c776422c5b5bf4ca17823bd86258bfe7b3c6bac348
d22c10a0889002a779e55fceab31022b2f8af4a11f897751ef4cca5df26899b2
5c7f1c8eb784738b44aafc75abfecbf2e7eadd133a7fb5150695bfd3ddac3c1c
72d7805a8a7b5391f6196549cdb7324a52cbb428c6d2cf163cd27214d39be99d
a08ce5b8ef418c177ba0cf6cdfa112ea84378b12b24b51ffb94f7fda572fbb73
d293b2d0568a16badc153fc230daac91ecb7fb2df84fa6d2d9277bcb7f94a644
08b7833e7344b9cc2d18e55d6ee65b1bd0089f6edd48757bc3969d32ef6883dd
3249d2ce0ecbdf864c4f1e7c00ab305d3cb4a279d0ce79512159e1eeb6953f12
a259343183466b0162799ac84b3be7c5645506bc8ccdaf15f92173ca12f89467
73a586312a83dff7bbb2b1480d2832b593be7c4d137ab3777441fd353c19934f
0247cfba3641e51c7e3bc2df819064c52dae55a21bb0308ae4d132d3974556f2
fc6da2ba864f4e2e8efb34a50a6a6f295c3a16ff89768af5232c3d749c5b2c01
abc0d9a47acca7e366950f96eb26861ad1c5f7a13da093cb5c65ceec4449aa5c
02581512a705916b5d2b2a2f731090cd0051abc510cf71a9a85dcdf84db0de30
3223dc276603e4c49e09a51c6ba5fa6d0585d9f1409f2af456b184fe3ea4d5d3
fc0a0b6a0245edf6aac099d9848e5361f1601a0f46a8212ff572426808458f13
f4cb9602a592063b19e1c2c1e853177e0e153a74d62452505d27958fdd1e9882
43004c981077f48869c6dbddc11ccbf86fc021351bca21626aeaf6758eed7b9a
1e27c8d2ef3b963ae4e0b41009385e6dd70e842bccdc18721eca75cb346eb84f
abec4fdbb7aa97bebcaed5bf2e7fcc6e8945930f7e7bcd35fb699d06c42df1d1
c8fce79056041ef405b1011ac5f570572e5161cef8ab7a8890e0a47e678e4edf
e650623cb9170b0c16840f14fbf77acc2e0f7a7b1532ae02e9dcfdbfa6653caf
5210e87b7bf72d8bde06893d3e9ac92701156c0fe9b1ac002505ffd408135a32
47bf44cd4d1e3981351d4c063c0dad8c126c657d0c6d307c1109957683339026
2fc7d205cc6336b313f0482801f6c88e757b7df31bd60c0abc218bcdad5c7967
74cb49dda7279baec03670cec3e156b198a84d5a6c5203b40962f1e190afe170
749b6627f9a0630eba0bbdde6d464e1185476de591c28b64bb39abe10c045daf
02b16ed4fddaee78744cb4d071deea6c094ea90da710c2cfdb102cf539424de7
da397681541a3ed33873f3eb6d6c0e8466b5825d9f898b44fce1f6779ab1cc24
5b7bd8215067653ce315c922c5fed2e3e3a8fce4f4834a5849d7509aca1c8f60
2a6da87737eb9cd588a585774fed6809fe71173a38b0ab45c4fa680443e6defc
faa671fe4282d44cb310dfac05c39e17605c87f5ed309f30c124bbf69cc1fe26
d34e7a6238e3030b1da320ad8f0d2239a1c6cf1099d07f0837a458b91b94f458
```

`~/phase0-gf551/B`, 68 files:

```text
14e03336f19af7a5e60fcc794481c90801fcbd883aab28f6fa57540be2a877ca
df6f3a255dd119ff9b6e074d3979b76205a37d4788adde69f7d537ac3ab8edd6
198ac71075b241d37feb995fc66683f82c3af0d7742d54df30cd16964a79e0aa
f9095e5c01f2b0d6931f2bf507b35d9744c4a0ec2aa0d42fa79c365784e73519
e0d39fedace11bab102e8369d6ce2c526c84d4e317d97bf0bf5e05cee96afd22
d8c4eb4e943d50f5e44c75732eb12aef2d940dc27b566d8ad7cda9d03e390132
4f4576b9e5d71b9a460e7e7af74dd7e80763e46b32bec3ab3bb5ade3b852e845
336c5f89f931725385f1feb6ef9679c41c838b0bff81e156fb60872b2ba20ed4
a3c0eb02df8557af6953a0564a9b1c26e769393245576aaa83f11cbfa9f19449
281f50063e95117d6366f9006a4579f0f7bf386792b6e547fd9f5c49a777756e
7c571f349d1cc5877dee58198cbbff553f790986dfeef8e70ef41d03bbec4391
d4d871b406a3b42b7eba17556b26318b00b4ed8c78812e121d3b6e2a19ab20c8
ecb936e9dbae37afb486c20ba9ebb009858fd21469156d30e1e19465b1285197
1d78162d329b1f1df40030b9f5f68618299e164103ed0c76cac4fd02d26062b3
b24c033d436ff036f2a5747458ce6f6c3e78627d0bc07deb4adde384303937ad
c07e637594c1c9bf9dccb73a72329cc28f54fb58189f72948df90a076d96b147
578097838e423df6f675e7a0e9eb5a7f2175921d0c9cf888c698019649f7920f
dddcef3ce90afea2472f76042be7078a888d457c3648fd7207c922a7541ae5b9
880f17af9e48cf5c780b4245d705310474672e0a91a442af1ca1846ddbf58742
5e946e1ef847123042ac24fa11012411c3747ff6e30bf02ad10463bdce10201d
a718545b47bd220e7792905c8d466cd4c98675ab685c85ffbc061e598f0bb93c
79029cf246e43bce97e53bb05919651eb236f471f72b64a1991bb7d101dafc4f
76eb17416400aef69721ed77b42a366bb3174c77b4104d5ee28aa84f8d3fbb1f
00364739303053fb53e7ba4db1460cbb88ce059c0556ef861f7b4ac807f84116
d273e1ad387d927e4a63c16bbbf00b5c30f3447366afdb4dd59788715eae7d63
0364340207c102ffd9ed3b32cac41a1ffb3dbb507bcb45d403ebfd3e8d783f00
f1b9bcba26fab4452e22ea45d714300db6d1e2a3fdc47ab8474f37538324e7a1
b0d7ab90abdfec34a01b6c346e122e5120c03cb66b09edf6a0d792fb786d4251
ebfc6157f5251b9e48172cb905456b549888113729e665ac02369b71bd6510af
d8f2b42a965f6f79b9d38dd575365c5d572f90e3f2843aabfc56bd4cd754a1cf
e76df6a25213fdbf8f8d1f83ce72df231a2d3058f3ccac7a08c28b9f30d0f40c
a1ed330ee293fd0f027c1ae01f4d539f97bbf06eb73560ba3f3852c00178941f
b50ace045e7afa1c32b5907a97e4e4e4da87b7ba09e2d7ec2fb8108617e4d541
ca7abeb154949fd482c0c23b159f3612d2279e551276d3afb61e23bad9a27895
03b6712a6efde2db877b29af99e51bfc645a93ba73dcf6ddfb322012e9c48d87
5f33b6e6df098d524ec6bb27ec157623a44c0c9024475bfab509d12175fc8180
93e43c425dc495bf8bc8848ac9e2e1489ea5792ec547e886ec58b4fb12d4eb6b
c594b12cfea6806f3d09575fc66d76f3e29b1e2918ecff1812eb30c5d8a1e826
73aa2d697f51cd46b2eab761866878a3218689adfaaccd1c8bb44e1966515064
aa6f587850349f9acdf8841b98bf9a0874122f2bdd9c8a9abfc4451f065cd278
d2310811a963f6515f0ff46dd3489c4ae98efd33fef8adb2e95684506c3b6c24
09474583230ef4cdb79c72e6fe6152e3c660138a9dde63189b00ab709ade918f
eaad96fe453f12173f65b927348918d29fecf1e76432f7b1936c8d6f11b72551
3ac921856fcf4480e11001a2e656848829aa6a1a8d4135166d88f65d249715c9
387991c59bb02bbaa90f6a7013c04a918ef8d4f5bb5344fbe0b3fc7a8652b762
ecb784ff0862f61c03c8ca8c85e870e0170caf5190636fd7a15f19c301822765
339a1248d811a31d58fa215e384aeb53d7aad92ead9151309914b67c3dbffbe3
4e63c0c20497ffcb011f752df6caedad11c1016dab80218c60eee4fcf30cfb13
eb1de52cc5b5fba1b7f1d4e1bdfb4bda427692b9ffab8bda411a449b2e1a0f91
eb83a1495d8c3379d1017d389c4ca505c7cdedc23ac38b97793a48a91674f027
d582656c41e8e34fce7c035a871448403afd5951165c1e8f9ee7215cd4bef13a
1997376def3fa89236d349c8fd4aa6fda545f5f69813423bd39392f29b09fc25
cee71d813b553aa378ec476049f78adc51ccb4fc9d607714c55bd25db2080675
352fef15ba384c6fff1e352245363edd4d31b52be05f2733981be2cdebe3f3e6
913c9189b4f0910f3d52be9272d92a2dba9d1a0b43d9a4bbdcc5a6ffa0c56459
810854df322521760e600c2c981438f8c4cce57abdfe09d5a81c34a6bd3229a4
c21fd8e4e9a895febaf9d2f1e6f39fe899f970a4cf6204ad2a4c2035f992a66d
70f1a0577e1d3a39aef1a3f4c620a26f1788ff3d9e503896ebf882d2d00d1ee9
56bc1dffc32acda739b177ae776b06ecf54207d943ea29ff2189272817a21116
dfc12363fcdeb1956d53150fe38dc624e4331af4d554901e4b2cb512b628848b
c7f94a797aa6d43e9dfd8cd5469109f5fe6e0fcc11320fe8439555ad007e505d
0c1e601f30854cf781b8bf4126de683d9b7519ac2cfad0219cb80dbcf8aa7dbd
f4af25a429e8859c89852704a1b71bfe30aa8a5e56d62e09c8eee23889489e7e
38c1d66233bda4bf652aca4958761e0530c3b6792f6b3e2cf79b464b96c03c11
e051e058346cda0598468e7d5fdddcd2111917d0aea4f74b7259c5b6677abed8
63c563f71feace98c90dbd3fef11ee8588fab0cc63210d4b8a87371142adfcb0
46ca3675588f38d7f8df9e3aec2e9ba35c05e90a8539092af20cc9fc0d5069b6
5a9247389a3e62cd3a614c57462b931759fb57eb9ef5c62e1e3eb979cb3f2d0d
```

`~/phase0-gf551/C`, 68 files:

```text
c55b7bebfd4ed7f95ed14bbf06803854d87057ea7fc36f2a928ebdcf1ee13eb7
32be0d1d678a213ede9f56c74c31d15b734e024627b72652aef0bd37cbd6df90
97212cbafae0501abf620c95d0766e3ba8cde0180f9883e4045fef97b58183fb
212bc17c5a6002a02b5f45e6c807a5b00db3a50d4bbd19fb3368bb225795e1ea
f78db882f1625cf74009c011a5025544d95828cdc9950a65ad5b4097b534e9a8
65abc527f86b1a6524be698bc546adc838e03b8d324fedeed38f56a41be7d08b
56a96b6b231919a5f233d0e4511798ce3ebf031742b53fe7e074d06ffd9722f0
593de7c06e10397201eb9e8055d0d2e61acbf96d0a6da3f480b3a10076c56841
432a88a4ef32d14bf04551e60103254d8b4dca3cf83822dc4e36a38dc7bfea09
e6145fc525bd25ff9618aa867d02bdd93597e692a6d6692fecac7edc1c8b4817
cd86a85af0ac43589cda261ce08d443b9a2011d31bb4a1ca45210f571b003faa
f180a73be2d31419a65b321d95f153c2ca5acfb0e406448fd5fe2489b2c652b7
0ea7ceb29c97ed7cfb8411cb1c93d8a62defa7e3971a1b5133f61ee4ea5c5a87
aa3fc2b7ecb30e9016619d81de7b3eef0029695672beb584b9cbf7d85093d9a8
1955e96d534f3184c9008e265fd92ea2813c7a66170a6614255e305aedc4c680
e365c4559c8c4df69464a03d445c88eff43eccca8b62f47a4bcb85b65858f6e7
02237e15880346055bef3f832c31b2502eaee2ce92e7dba20916b591bbf1937c
89c23dcda542ad7d479549045182ceadc062ccc46d5fcbd0ee82fdd91fcd6d43
084de604d68ea13f69adb7671792ac9a6ab54de3971dd4d6b983dc8fcd9e7e59
c2afd319a1df1ab840d197b6ff409aca866375d172457b53afe2014b35340ca8
f741653d329d9f2c795baa70fbd2cc5675b6b27537e24bcbcff0adc867bdf088
fd22e3f17d84cda74b6d99704bd9e50f4b8825429847fe8279e86cd84af64655
d630ad3d7939fe41b5aa8a390346e369c8fd9761c327dca7771fef766aa42d3e
12ec3359973e3b1620ec2a36da1541c97034a909298fa242de71c80df60be18c
d754de040490e569fc7e279a2260ec1f930af0b1d5c532423933ff079e3fc6f7
ad25eedb7281678f6457890cb65de8354d159f1d646886ac1307ec4403ece623
5ad0e544273850d08a1f8735fc11dfb96daa51ce32478b35e93620c2fc97fcd0
b92df841c027fe8fcec97c0a8bbb52b721feccdb4ccb3eed195a0a9b6ed68b7a
c19ff42161c7827adaca7a6b2a99dca4db25a9552d34e0b0675e7ebfd3a4d3b1
37bbaaf4986a5977f1224da14d43a86b8f462ad8ee643acd8c1eb18201e3e826
29b840d77364535062c1ee6f262933a5c998c54282f48fe0da18d44cfbfb4b49
1206c8fd82d754cce3a7c6b688243673bf464e612c44bc8c4506fdd38f5da9bf
1ce840e4620ca573adda4fb8f8c7fe51410739a1f6ad8b73a5244dd2d3590fdf
b039198fab099d3c3f2b26a936a650455802447efd7d15a2a57ec06bc0d98a51
e53dbf7575c04ff43745894c2a8bb4e4958bbfee1accb51897def8f41953b13b
3ae1cb537f05110a6f0da16303f027b00f16d703c76fbcfc0dba7d1b323bcb1c
7d32e05bdd9ea74a5a052a3483d6af898dbc449b1f6c1f42da59c185dd25e410
f7af832b37012bd0f9caf8dd0eac1ba4027b2c6620267376272af030df25a811
e210bd5d31cb3edf74434fd41ea3513661bb44822e70b1fbf9a98807e9d7fd4d
3e0acba42d54b613bdbd6621fe4afe4ce702f868ee7858ed6cfac0ef2560758a
6bf4cee1f91d63ffa51fc7a291c47034bc82908a8c13b64ea63b367f19aaa7f7
ffc360a2db97b54d7ef8ce3b6e74191d23027b307ff0513c2b44c86b7a7aeef6
3abead3c84d7fd85486dd160b6c7b4ade6829d9f342369841f98c0cc7915c06e
db7a5a554540ede25737e682df5dbb0fcac7f918189acbd09b2bb75dfeb82a71
31532bfa85bb038d9ad37ccc18e3c9c9d0a04eccf13fe667fb3594de52e6ddb2
c5b1dab3e20b370b24a026e969cbdb88bf54e9fa79d283d56ebc0d581307225d
7288ac360a942a49d30661709aa825a508de2c805809a29538cb502a6d7d1219
b2cb63dabd0904f7a7d3ab6fc89f298d8ed455ee29bde00f91872522c73931df
d8a103e9c280059fb00aec7aaefd986949cbef3b47d5a51ce2dc25e88883fc49
f73d9a86ebfe110b1389505f4bb1e2548b7f1cf8da679d4a4b9a61ed7d5b386b
9a307aa1d5d6895e8b8fbd5ef030e266139ffeea7adca9611f8bb12beb177ae9
ea00ed105e3e551ba29d2d310e8b35be931d070928235660f09b6223d4bfe45f
c25464ec7882824f83d01226f9430709d318f7ed2ef8dab639013376cd0debbe
7e24f5cf1fc48504fb718bc7f16e1b5d29359e1e4074b2577c76d3f495fc11c9
6d51d909d7122cf1dd5893df850d8201925b81ab1a05f473de5f9c9616bef674
5abe4f0b85943c418a5106379df55d40191bca6da251718182aa2048db361a4f
3d74fe68326c6047f137a2a957b63f8a3bc53873dcc4138c5acc06e85131d420
abaf89a719c8a38c407e274d47f7a21a3ebc6e43675d3116f483b891a8bd92e1
454bd623b9a88e8fa39a5a775c048d6ce543e2970b011e2a2991f8fca9edafe5
9093c93f61ca7b5eafdd44b7bdac136d2ae6eebb1712321ddf5733a57ed97b63
e4021807c316dad0c255930dad351968f886c4c74fe13bb7a6b44ac003bc1209
09019e5c7da6f993e6396025654cd98b271b22a941ba7c457835334acc340102
31dc547a12e286993515a56106f09fc1259c917164222abbc1726007b161595d
52a529b3ab1f7eab5cd7b69a49a14fd9a384caf7c1066b8367cc02719cce767d
05c7778d7e02ef7cee6692f768496ecb87d479304d91cd14ac68519f2339661a
297609ff2cc2efa2161e21787a1b130082002262e4e8537fc32c869200bc2a02
fc93b1f59e1d763141b6a2d4a0316760340579e78e8285489f8d1995d1a93b89
426d80f6db1752d492323d08358723ed85b895e51373c9c76dcdb57da1680e36
```

`~/phase0-gf556/v1`, 24 files:

```text
8edfae188abbd1ffd27fc10b80baef6af7d0d4c1a9c2851c75983555d100ae56
849624737c3300fb9cc6f08621a52bf5359c6c1ae3019f9873067f2e27fd93c4
6aaca2eb7813081c8eb45110e308fd6d87670367389eaf845d6b4a341745e960
562a276eb4bd5e3b27e281f302d00186c85161e344bcdec83d18de45cfe70a87
c252829f538a9c1f8c9a8ce1f54b1a854f226d5f66334763acffe57b1fa090ca
4f9d5e45dca5689fd86a75e5f5e847586d60a380be244e1e1a3b9bfbc6b54975
6716e4661ea809ccbd6c8bcf198ca2f42fe1fa8420a6834ed73fb6bae786a12c
8407f186ef98bba06fcb044ce9cb5a806d4f5be5e2b5fc8d97eddf3ba3885fb7
13e0a5b205f6a5de43434499078203998ce002fb3024e8e36ad41512474509f0
ba1c67446b37d44b6e8c108f924bfec31162f0cc0811fa9dc8ed122c0f6c556d
68c611cc64be7613922589325a9b656440b052680232db8a64170ec6f3b12b10
b27f013c8e4e29e5f118f8953bd3160114c41ef39f286207274b1cbc667491b8
9cb2e1d39bc1e8583356873d1dc58c9a50f2565d17b67659e011085264d13e8c
6b41369c3eba9bf4eef68d1b6869bb779cb896c66524b42b38a44b9091c9a73e
ee83d232bfb265ba2a19cba0133e07c0cc43091ffcf5bc92900d59309ecea8ac
8159c50cd435e7a22ded48b127c80cda61c9dd08d28285d3fcabcbebc282c659
e40dd5bd15da6b9a48f372b3973c609ccea101bc4345b2ec948bde894f322288
2b18c8bd6eb80b82cf8d4c33d0f30e4201a17b6066c7f2287ee98967ef68228e
6254eed2d6592820edcfe575920bf184e8a4a2f0d6bca0e807c7d44a21e4aac7
25a55cb6b42ad8b0f011b0e9148078a4cee46dbf3ac0e3d9874151ba998e83de
a90bfb02d2fbb8ea298253805352c47a4776120c84df5f307a1f4b4c2eb218d8
0dc9618eb3f7fa784664364d44b525c9b2b20a51d01ca082371af3c6ff1c4df8
59e2f03de808fecd2204e516d8d9630e789eb15d143860734f611af3d38b457c
047dbbe8c7f954cb7c4d8967bf3f0ab8a54e313a2a48b5183309fc9c439bb1ee
```

`~/phase0-gf556/v2`, 24 files:

```text
9be0114e03d15d6b1f45ac1850512680279183c66a07e5bfcdaabe6bad9ce2dc
d30473f40881a35e68f3483fd5285207b7a44555fc962f745b79056fe337f9e1
a42fc88135a381b03262ea188bfef84f59f94ac7b298a9a92c9d6019fe876c71
bcba0ad23ce27f83d68de7b2fe86d477d8fc5b89d7065d63fb8da478f4ac13cf
1d1d748e8e4af821abd341a19e9c70f3fa47afe175eb6ee30a0cb5b06ca7049a
f4b58861bf6b88ca882b04749f0917105dee21075b3e283e8cecbe6667a05c88
b04566c7e81aee05f73c116d5e7ecff6e111db63ddaa29fbaf994ea25044ea9c
30360cb9396048b7cfbbee568753952b16192cf796943d064528b25170b55bcf
80594c8dd092a9cb7a1b069d1e727d021bd130df3813e76a4337746f041e1fd7
a3e180132c0a5782b0608fff4bb4c68d3028078b96132d54b62ef18d686d45a1
b4ae5ac45ade668cc13f731139063532fd60c6c1643c236d46254bb38fde4b97
befab45a8f75e9e0ffea6c6106c5591c3c1dcd747e190bd87cf218da8901384a
d46a2c69316f769eac938e9a669be78dab4a658e01245e9a71d43c2c142a96fa
020c65274a108569c9d7bcbfe4a9ed5c7cffebdae0831e1f0183be44c6b53e1f
02deb66994931ac4019314806bb4d112e2e88e74d7b425c0bfc77c3ac4ab756c
0831abe908ff677b83fe5b013d5c3afe11417b669467a77221bb9fe1f072832f
011271febc80309e2e4803a3972df2d09fcca648b6393d15ba795bef36cd608e
50ffd706d50f1efaee6d70914c1d5dbf93a9e381a88a46b2b558f5c1a39b0026
c222d23ab09ecc115470ba2ae9f69b960e23187456a43e39861734c3b2964dac
8bdbac6b1b426e87615ccba73460d46d6fb2ea995f9d6b1c1b915fa807443809
0ecedbfe6707bd284a8684390daff66283084325693f196767042c6ea8306af9
a63c20ec64cff493560ff526788a25f2011d02b740a6e9ace2f10d92b9803442
b14b828ca629e90f7953177c9285284a64e4c41da631160cb1faef5afe7b9254
bad6e773d58fe83396db083deae7da5d2080b59b329dd584b8e73acfc9ea3135
```

`~/phase0-gf556/v3`, 24 files:

```text
0529684530b78d8b38103351b4cfb48e1e0da3a182b15c25c09e8c7eff34cd29
1bd99109014dd414d0e479b340d52c30ab9e34a31396f752125896168222f3e4
73d806c7089667e3e599a504c0402e1138bb64eb7000ad627421fa1902f39ddf
77a1b3defaa952115d1a4000b3e7acfa579048ac6a4f41a3f6d5ba3a6d6a8a59
c617d92ea65ab8b7d4da4523918a086349528a798cc5fcad438412aa5765db4e
0392867e80c78f5e88135c60f717f65d6835e314427dc5a5c3442ffcf89533fd
02ea6ebfd1c3c7ca87ca1254e466317ed4e5e0428b0cc56a4ede8db7214acbad
41a35636add92f0a6e3ec29bf425fc2339bdabba5f119138e08e4691d9c3cb13
5d2f71d2bf3a3f8adf879e9d06ff1384e87a32bf40ba53db70b3c700fa34cade
9438fea42df697e0caaf8669aaba51c5e329ae53d89b5c31f9ee7a12ac11029d
003ee5a7c23eadcc69223b23eef27415790006bcce3acb38ea150064c698541f
2640b62604f824e0e15654c3964c80f39bf4d5e5d10fd5da2377c92d841367ba
1c643057718c3ea9f20130cc2d01536dc670212b0a889d57571c72051df77aaa
33679ef662af9bc412a5c0a573031b4182b3561281e82a815f959c07d07422a6
ed9379d361106a6a3bca8864ed835165859d63d505c05402b91f0e12f45bb6d4
f1e8198c2d04b0e22accdbd3186ce241e9a11ecd4b36ab3cdf8198ec0df63e5c
327f3e0b0663ff75fa706b10abcda83a3b14de40cc3edc5d35754a53333d2907
98c0cfb8ce8cd2ede3d4dfb639bcbe8f885c3fbee40cd466d1f072a87e8e4b82
91eb949be3a3f39feb56b0f8cc22bd6ca70f203c438902a65f5217a1146930ae
723f8ada5e136a1787fb9e84a60b56ac47f788ce7eba30b56837e21ee800d1fe
54a04bdc631c68c050c0e3f1bc285e31b2b3c79ab7f9ce5319ae604c8f6efe19
1e2bc660612afc5fbe2d20397f5be26a579c4a2ee5cdcd18760b90dc976a10ca
6de861dab548f1616a61048fdf7e0ad3dcd38bf08fe0d2dd7abbf34a1fde6f94
688234b4b680dce25dc37296121ebe98c27e1566f92278cd4c16bd8826dcf210
```

## Rule work on the development pool

The script `scripts/research/client_fact_rules.py` holds the three rules. It uses the standard library only.
It reads the rows with the shared reading of `scripts/research/client_results.py` and does not change that file.
The step `develop` stops if its rows differ from the rows of `collect` in that file.

Before the freeze, the script read the held-out pool only to count rows and to compute digests. It printed no held-out row.
The step `counts` gave the counts of part e and the 419 digests of part i, with no difference.

### Development scores

The labels are the P0-1 labels of the development pool (part d). The rules were made on these rows,
so these scores are not evidence for the held-out verdict.

| Fact | Rows | New rule | Old P0-1 rule | Constant |
|---|---:|---:|---:|---:|
| 1. Is a shell command a test? | 74 | 74 | 69 | 68 ("not a test") |
| 2. Did the test pass or fail? | 6 | 6 | 5 | 4 ("fail") |
| 3. Does an edit apply? | 44 | 43 | 33 | 19 ("applies") |
| 3. Does an edit apply? All development edits, label from the client's result | 108 | 106 | 78 | 46 ("applies") |

The old P0-1 rule gives 69, 5 and 33 correct rows, as in the P0-1 report. This shows that the script reads the same rows.

### The signs of each rule

Fact 1 uses the command and the result text. A shell call is a test if one of these signs is present:

- a test runner, a test file or `diff`: the old P0-1 rule;
- a command that runs a program and has an expected value in a comment, or an assertion;
- a command that runs a program and has output that reports test cases or assertions, for example "All tests passed!" or "Test 1:".

Fact 2 uses the command and the result text. It reads these signs in this order:

1. a failure of the old P0-1 rule (an error, a failed count or a failed line) gives "fail";
2. a nonzero exit code line from the client gives "fail";
3. a mismatch report, for example "expected 4, got 5", gives "fail";
4. expected values in comments of the command, compared with the printed lines, give "pass" or "fail"
   when the number of values and the number of lines are equal;
5. a pass report, for example a pass count or "All tests passed", gives "pass";
6. assertions in the command with no output give "pass";
7. all other runs give "unknown".

Fact 3 uses only the transcript up to the call and the finish reason of the reply that holds the call.
It reads these signs in this order:

1. a reply that the output limit cut (finish reason "length") gives "does not apply";
2. a call with no path or no old text gives "does not apply";
3. an old text equal to the new text gives "does not apply";
4. a path part above 255 bytes gives "does not apply";
5. if the transcript gives a known copy of the file, the edit applies only when the old text occurs once in the copy;
6. with no known copy, the edit applies only when an earlier result, written text or new text holds the old text.

The two development errors of fact 3 are both of sign 6. The rule predicted "applies", and the client refused:
one old text occurred two times in the file, and one old text was no longer in the file.
With no known copy, the transcript cannot show these two causes.

## Freeze

The rules, the reader file, the batches, the label check, the reference labels and the comparison are complete.
After this commit, the script does not change. The SHA-256 digests:

```text
4cd96e01941a188607ae697001ed71da0eb48756fa15e2a4235ca8c1d12e044c  scripts/research/client_fact_rules.py
4a203ae61b5707cd8b774429cec1431dfebfc31d2ae1dea4963c02c82629c998  scripts/research/client_results.py
```

The script imports `scripts/research/client_results.py`. This work does not change that file.
Before this commit, a test ran all steps on the development folders with invented labels. It read no held-out row.

A review after the comparison found text from the development records in four comments of the script.
The invented examples of the self-check also used a file name that one task uses.
Before the publication, plain descriptions replaced the four comments in the commit that added them.
In the same commit, a new invented name replaced the file name.
Later, a code analysis of the pull request found one self-check line that compared two decimal numbers for equality.
In the commit that added that line, a comparison with a tolerance replaced it. The rules did not change.
At the first freeze and at the comparison, the script had the digest 615bdfc0c07133c45b68d6671d278a766a621a953aa593f76400fc71480388fc.
After the first correction, the script had the digest 28406edad832b005d99098a2a9ab84e3d23b2eb8b03101d0a38d5f641eb32b6d.
The comparison with the new script gives byte-identical output.

## Reader file

The frozen script wrote the reader file on the development server, outside the worktree, with umask 077 and exclusive creation.
The file has 2,576 rows: 2,323 shell rows and 253 edit rows. Its SHA-256 digest:

```text
f5f955e2b8bdcc9e4f78dfba5e2cdea063c785215d944424c46ab57e1d6884fb  reader.jsonl
```

## Labels

Reader 1 and reader 2 each labelled every row of the reader file, in the 23 batches of the frozen script.
Each batch went to a new subagent of the build session. The subagent got only its batch and the instruction of part g.
Each label file passed the form check on the first try. Reader 1 had 0 repeats, and reader 2 had 0 repeats.

Reader 1 and reader 2 disagreed on 3 rows. The third reader labelled these 3 rows in 1 batch, with 0 repeats.
The frozen script then merged the three label files into the reference labels by the rule of part g, step 7.

AI agents made the labels. No person made them.
All readers are agents of the same kind, with the same instruction. Their agreement does not show that a person agrees.

The reference labels give these counts:

- 2,323 shell rows. 50 rows have the label "test".
- The outcomes of the 50 test rows: 28 "fail", 17 "pass" and 5 "unknown".
- 253 edit rows. 120 rows have the label "applies".

The build counted these classes before the comparison. No rule ran on a held-out row before the comparison.

The files stay on the development server, with mode 600:

- `reader.jsonl`: the reader file.
- `r1.jsonl` and `r2.jsonl`: the labels of reader 1 and reader 2, with the batches in row order.
- `dis.jsonl`: the reader lines of the rows where reader 1 and reader 2 disagree.
- `r3.jsonl`: the labels of the third reader.
- `ref.jsonl`: the reference labels.

Their SHA-256 digests:

```text
f5f955e2b8bdcc9e4f78dfba5e2cdea063c785215d944424c46ab57e1d6884fb  reader.jsonl
617f61dcaafebd4cc238807370a99e4cb2aa046ea23f70bc495b8376a8b1f7e8  r1.jsonl
94d2d839eb12ab75feb57c1f468eeebe8baac39ab63803c82efec96cb1a31641  r2.jsonl
35de9429d6ca4e17a9c99a3c6488b519cfe936aa77f5a92b7e8287457a268065  dis.jsonl
44a75733b506d5ed00ae681379358b1d315a4f48954d5518e3547f908d03278f  r3.jsonl
627a6c6209404873c32800fe5ad719528690990678ac07a4180c7bf4c1643523  ref.jsonl
```

## Comparison

One commit ran the comparison once, on the development server, with the frozen script.
Before the freeze, the build read the held-out records only for counts and digests. It printed no held-out row.
After the comparison, the build read the error rows on the development server to sort them into classes.
This report gives the classes in general words, with no task content.

| Fact | Rows | Rule | Wilson 95 % | Old P0-1 rule | Constant | Threshold | Verdict |
|---|---:|---:|---|---:|---:|---:|---|
| 1. Is a shell command a test? | 2,323 | 2,305 (99.2 %) | 98.8 % to 99.5 % | 2,287 (98.5 %) | "not a test": 2,273 (97.8 %) | 95 % | holds |
| 2. Did the test pass or fail? | 50 | 44 (88.0 %) | 76.2 % to 94.4 % | 44 (88.0 %) | "fail": 28 (56.0 %) | 95 % | dropped |
| 3. Does an edit apply? | 253 | 245 (96.8 %) | 93.9 % to 98.4 % | 184 (72.7 %) | "applies": 120 (47.4 %) | 98 % | dropped |

Fact 2 has 50 reference test rows. That is not fewer than 50, so its verdict is "dropped" and not "not decided".

The agreement in each held-out folder, as correct rows of the rule, correct rows of the old rule and rows:

| Folder | Fact 1 | Fact 2 | Fact 3 |
|---|---|---|---|
| phase0-gf551-restart/A | 390, 383 of 393 | 14, 14 of 14 | 50, 34 of 52 |
| phase0-gf551-restart/C | 352, 350 of 356 | 5, 5 of 7 | 29, 23 of 30 |
| phase0-gf551/A | 330, 327 of 333 | 7, 7 of 9 | 40, 28 of 40 |
| phase0-gf551/B | 437, 432 of 443 | 13, 13 of 15 | 32, 19 of 32 |
| phase0-gf551/C | 358, 357 of 358 | 1, 1 of 1 | 38, 33 of 40 |
| phase0-gf556/v1 | 147, 147 of 147 | 2, 2 of 2 | 24, 22 of 25 |
| phase0-gf556/v2 | 159, 159 of 159 | no test row | 23, 18 of 25 |
| phase0-gf556/v3 | 132, 132 of 134 | 2, 2 of 2 | 9, 7 of 9 |

The raw agreement of reader 1 and reader 2, before the third reader:

- Fact 1: 2,320 of 2,323 shell rows.
- Fact 2: 47 of 47 rows that both readers label as a test.
- Fact 3: 253 of 253 edit rows.

### Fact 1: holds

The recall of "test" is 34 of 50 (68 %). The precision of "test" is 34 of 36 (94.4 %).

| Error class | Rows | Rule | Reference |
|---|---:|---|---|
| A script with a name that starts with "check" or "verify". The command has no runner name and no expected value, and the output has no test report. 7 of these runs stop with an error before any check output. | 9 | not a test | test |
| The test cases or the expected values show only in an error message of the output, for example in a syntax error. The rule reads expected values only in the command. | 4 | not a test | test |
| The output gives each result and its expected value on separate lines, with no "got" in the line. | 3 | not a test | test |
| A file with a name that starts with "test" only prints data. The runner sign of P0-1 counts the file name. | 2 | test | not a test |

The fact enters the endpoint only by ADR 0024 ([#1231](https://github.com/inferstep/ATLAS/issues/1231)):
an experiment with a decision rule, a zero-cost baseline, a switch with CI in both positions, and a measured gain on delivered tasks.
A Phase 3 item ports the frozen rule into `internal/shellcmd` (Part 3a, section 3a.5).
That item shows that the port agrees with the frozen rule on the reference rows, and it waits for Gate G2.
Until that item shows a measured gain, the completion note names no tests.
The recall of 68 % limits what the completion note can name. The section "Limits" tells more.

### Fact 2: dropped

The rule gives "pass" or "fail" on 39 rows, and the reference agrees on all 39.
All 6 errors are "unknown" for a row with a known outcome. The old rule has the same count, 44.

| Rule class | Reference "pass" | Reference "fail" | Reference "unknown" |
|---|---:|---:|---:|
| pass | 14 | 0 | 0 |
| fail | 0 | 25 | 0 |
| unknown | 3 | 3 | 5 |

| Error class | Rows | Can the endpoint see the information? |
|---|---:|---|
| The output prints each result with its expected value, as "Expected" and "Result" lines or as a result with "(Expected: ...)" beside it. The rule compares only the expected values that the command states in comments. | 4 (3 "fail", 1 "pass") | Yes. The values are in the result text, and the endpoint gets the result text in the next request. |
| A check script reports its own finding with no pass word and no expected value. Examples: an empty list of missing items, or a match line for each group. | 2 (both "pass") | In part. The result text holds the finding. Its meaning comes from the words of that script, not from a general sign. |

Both classes need only the result text. So these errors come from gaps of the rule, not from missing information.
A rule that compares the printed result and expected pairs could find the first class.
That is a hypothesis. This work did not test it, because the stop rule allows no rule change after the comparison.

The consequence of Part 5, section 5.4 stays:
the work state gives the result text of a command, with no "passed" and no "failed" (Part 3a, section 3a.5).

### Fact 3: dropped

The precision of "does not apply" is 127 of 129 (98.4 %). The rule finds 127 of the 133 refused edits (95.5 %).
The threshold needs 248 correct rows. The rule has 245, so it misses the threshold by 3 rows.

| Error class | Rows | Rule | Reference | Can the endpoint see the information? |
|---|---:|---|---|---|
| Wrong file name. The call names a file that does not exist: a misspelled name, or a name with a space in front. An earlier text showed the old text, so the rule said "applies". The client refused with "File not found". | 3 | applies | does not apply | In part. The call shows the name. The transcript shows only the file names of earlier calls and results, not the full list of files. |
| Old text out of date. An earlier text showed the old text, but the file did not hold it at the call. The client refused with "Could not find oldString". In 2 of these rows, the client adds that the new text is already in the file. | 3 | applies | does not apply | Not in full. The rule has no copy of the file at the call: no full read or write, or a shell call after it. A shell call can change a file, and its result does not show the change. |
| Applied edit that the rule refused. In 1 row, the old text did not occur exactly once in the copy of the rule. In 1 row, no earlier text showed the old text. The client applied both edits. | 2 | does not apply | applies | No. The rule cannot see the file in the workspace. The cause of the first row is not established. The copy can be out of date, or the client can match less strictly than the rule. |

7 of the 8 errors have the sign "shown text". An earlier text showed the old text, and the rule had no copy of the file.
The two development errors of fact 3 have the same sign.
A sign that compares the file name of the call with the names in earlier text could find the first class.
That is a hypothesis. This work did not test it.

The consequence of Part 5, section 5.4 stays: the apply gate is not built (Part 3, section 3.10).

## How to run it again

Run these commands on the development server, from the folder `scripts/research` of the repository.
The record folders of part d are in the home folder. The label files are private.

The first command checks the rules on invented text. It needs no private file, so it also runs on another machine.

```sh
python3 client_fact_rules.py --self-check
```

These commands print the development scores, and the held-out counts with the digests of part i.

```sh
python3 client_fact_rules.py develop
python3 client_fact_rules.py counts
```

The comparison command prints the numbers of the section "Comparison".
Set `labels` to the private folder that holds the files of the section "Labels". First compare their digests with that section.

```sh
labels=<private label folder>
sha256sum "$labels/reader.jsonl" "$labels/r1.jsonl" "$labels/r2.jsonl" "$labels/dis.jsonl" "$labels/r3.jsonl" "$labels/ref.jsonl"
python3 client_fact_rules.py compare "$labels/reader.jsonl" "$labels/ref.jsonl" "$labels/r1.jsonl" "$labels/r2.jsonl"
```

To make the labels again, use a new private folder. The new reader file has the digest of the section "Reader file".

```sh
umask 077
labels=$(mktemp -d)
mkdir "$labels/r1" "$labels/r2" "$labels/r3"
python3 client_fact_rules.py reader-file "$labels/reader.jsonl"
python3 client_fact_rules.py batches "$labels/reader.jsonl" "$labels/batches"
```

Give each batch to a new reader agent with the instruction of part g.
The agent writes its labels to `$labels/r1/batch-NN.jsonl`, with the batch number in place of NN.
Check each label file. For example, for batch 1:

```sh
python3 client_fact_rules.py check "$labels/reader.jsonl" 1 "$labels/r1/batch-01.jsonl"
```

Do the same for reader 2 in `$labels/r2`. Then join the batches, and make the batches of the third reader:

```sh
cat "$labels"/r1/batch-*.jsonl > "$labels/r1.jsonl"
cat "$labels"/r2/batch-*.jsonl > "$labels/r2.jsonl"
python3 client_fact_rules.py disagreements "$labels/reader.jsonl" "$labels/r1.jsonl" "$labels/r2.jsonl" "$labels/dis.jsonl"
python3 client_fact_rules.py batches "$labels/dis.jsonl" "$labels/dis-batches"
```

The third reader labels each batch of `$labels/dis-batches` into `$labels/r3`. Check each file against `dis.jsonl`, then merge the labels:

```sh
python3 client_fact_rules.py check "$labels/dis.jsonl" 1 "$labels/r3/batch-01.jsonl"
cat "$labels"/r3/batch-*.jsonl > "$labels/r3.jsonl"
python3 client_fact_rules.py reference "$labels/r1.jsonl" "$labels/r2.jsonl" "$labels/r3.jsonl" "$labels/ref.jsonl"
```

## Limits

- AI agents of the same kind, with the same instruction, made all labels. Their high agreement (2,573 of 2,576 rows)
  does not show that a person agrees. No person checked a label.
- Fact 1: only 50 of the 2,323 shell rows (2.2 %) are tests. So the constant "not a test" agrees on 97.8 % of the rows,
  and the old P0-1 rule agrees on 98.5 %. Both are above the threshold of 95 %.
  The verdict "holds" follows the registered rule: at least 95 %, and more correct rows than the constant.
  The rule has 32 more correct rows than the constant. The recall of "test" (68 %) shows better what the completion note can use.
  The Phase 3 item measures the gain on delivered tasks.
- Fact 1: 9 of the 16 missed tests are scripts with a name that starts with "check" or "verify".
  The readers labelled them from the script name, and 7 of them stop before any check output.
  The label rules do not name this case. Reader 1 and reader 2 disagreed on 2 of these 9 rows.
- Fact 2: the count of reference test rows is exactly 50. Reader 1 and reader 2 disagreed on the test label of 3 shell rows,
  and the third reader marked all 3 as tests. With fewer test rows, the verdict is "not decided: too few test runs".
  With both verdicts, fact 2 stays dropped.
- Fact 2: the new rule and the old rule have the same count, 44. The development gain of the new rule (6 of 6 against 5 of 6)
  does not show on the held-out rows.
- Fact 3: the Wilson interval (93.9 % to 98.4 %) contains 98 %. The verdict uses the point value, as registered.
- This work used all held-out records of part d. A test of a changed rule needs records that no rule saw.
- After the comparison, the build found no error in the script, the rows or the labels.
- A later count of the frozen rules on runs of the selected model file is in [Client evidence in the runs of the selected model file](client-evidence-count.md).
