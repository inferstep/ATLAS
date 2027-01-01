# Client result rules on arm A and arm B

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

A later report, [Reading rules for three client facts](client-fact-rules.md), tests new rules for the three dropped facts on held-out records.

Date 2026-12-04, with the arm B results and the final verdicts of 2026-12-07. Issue #1093. Part 8, section 8.8, row 0.5.
The development server used its central processing unit (CPU) only. Graphics processing unit (GPU) hours were 0.

The verdicts are final. The path and success rules hold on 200 results.
The test command rule, the test outcome rule and the edit prediction do not hold.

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

### Arm B

Arm B is the design that repairs a tool call of the model before the client gets it.
The arm B records are the request files of the 72 arm B runs of the first comparison round of experiment P0-5.
They are in the folder `~/phase0-gf551-restart/B` on the development server.
The first attempt of that round stopped after 68 arm B runs because of a grader fault. This report does not use those runs.

The 72 runs contain 1,180 work requests. Of these requests, 1,136 have a recorded reply. The client returned 1,042 tool results.
The sample is a uniform random draw of 50 of the 1,042 results, without replacement.
The script uses seed 555 and traverses the request files in name order. This draw does not add all edit results.

| Tool | Sampled results |
|---|---:|
| Shell | 20 |
| Read | 15 |
| Write | 10 |
| Edit | 2 |
| Execute | 1 |
| Search by content (grep) | 1 |
| Search by name (glob) | 1 |
| Total | 50 |

## Decision and measurement

Part 5, section 5.4 requires 98% agreement on paths, success and edit predictions, and 95% on test commands and outcomes.

| Rule | Eligible results | Arm A | Arm B | Pooled | Threshold | Final verdict |
|---|---|---:|---:|---:|---:|---|
| Path | All results | 147 of 150 | 50 of 50 | 197 of 200 (98.50%) | 98% | final: holds |
| Success or failure | All results | 149 of 150 | 50 of 50 | 199 of 200 (99.50%) | 98% | final: holds |
| Test command | Shell results | 50 of 54 | 19 of 20 | 69 of 74 (93.24%) | 95% | final: does not hold |
| Test outcome | Shell results labeled as tests | 4 of 5 | 1 of 1 | 5 of 6 (83.33%) | 95% | final: does not hold |
| Edit applies | Edit results | 32 of 42 | 1 of 2 | 33 of 44 (75.00%) | 98% | final: does not hold |

Part 1 of this work gave provisional verdicts on arm A alone. The 50 arm B results did not change a verdict.
The path and success decisions allow at most four errors in 200 results. The path rule has three errors and the success rule has one.
One of the two arm B edit calls got the default prediction, because the predictor had no copy of the file.

## Consequences for the design

Part 5, section 5.4 gives the consequence of each rule that does not hold.

- **Path.** No change to the design.
- **Success or failure.** No change to the design.
- **Test command.** By Part 5, section 5.4, the completion note does not name tests.
- **Test outcome.** By Part 5, section 5.4, the work state gives the result text of a command with no "passed" and no "failed".
- **Edit applies.** By Part 5, section 5.4, the apply gate is not built.

## How the rules work

Parser development used results outside the sample. Earlier calibration trials supplied examples of edit results because every arm A edit entered the sample.
The parser reads the client result for the target path and for signs of failure. It reads the shell command to identify tests.
For a labeled test, it classifies the output as pass, fail or unknown, regardless of its test-command prediction.

At the assistant's edit call, the predictor checks earlier transcript rows for the latest file text.
It uses successful writes, numbered reads from line one, and successful edits to known text.
It clears its file copies after a shell or execute call because either can change the workspace.
With known text, it predicts that the edit applies if the old string occurs exactly once.
With no known text, it predicts that the edit applies. This default covered 18 of 42 arm A calls and 1 of 2 arm B calls.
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

## Counts across all runs

The counts cover the 60 arm A runs and the 72 arm B runs.

| Observation | Arm A | Arm B |
|---|---:|---:|
| Replies to the client with more than one tool call | 0 of 888 | 0 of 1,136 |
| Engine replies with more than one tool call | not recorded | 0 of 1,212 |
| Client-written user rows | 92 | 87 |
| Recovery after a length stop | 48 | 44 |
| Compaction checkpoint | 22 | 17 |
| Request for a summary | 22 | 22 |
| Second request for a summary, after a reply without the template | 0 | 4 |
| Edit results with language server errors | 0 of 42 | 0 of 66 |
| Write results with language server errors | 0 of 176 | 0 of 214 |

In arm A, the engine reply is the reply to the client. In arm B, the two can differ.
The arm B records hold the reply of the model before the repair in the engine call rows. Each such row is one call to the engine.
The work rows hold the reply that the client got, after the repair. The script counts both kinds.
The 1,212 engine replies include the 72 replies to the client's side requests and the replies to repair calls.

The user-row count excludes repeated history in later requests.
The first issue of this report counted 20 summary requests for arm A, because the script did not know the client's second summary prompt.
The parser found no language server error marker in the returned edit or write results.

## Arm B differences

The 50 sampled arm B results show no form that arm A did not show. The parsers read the path and the success of all 50.
A private check compared the first line of all 1,042 arm B results with the 787 arm A results, with paths and numbers masked.
It found two forms that arm A did not show, in three results:

- One edit refusal uses a second wording for an edit that changes nothing.
- Two edit calls got the client's refusal after the output token limit. Arm A showed this refusal on shell and write calls only.

Both forms are refusals of the client in its error format. No result has a form that is specific to a repaired call.
Four work requests had a repair call to the engine, and one of them gave the client a tool call.

## Limits

For each arm, one AI reader supplied the reference labels. No person made or checked them. Agreement with a second reader is unknown.
Only five arm A shell results qualified as tests. The reader labeled four as fail and one as unknown.
The reader identified a target path in 76 of the 150 arm A results. The path score includes agreement on the absence of a path.
The predictor cannot see the workspace. A numbered read can omit text beyond its displayed lines or the final newline.

The arm B sample adds these limits:

- The pooled sample contains six test runs: five from arm A and one from arm B. The arm B reader labeled its one test as pass.
  Six runs cannot show 95% agreement with confidence in either direction.
- The arm B reader identified a target path in 27 of the 50 results.
- The sample is 50 of 1,042 arm B results. The uniform draw contains only two edit results.
- The arm B reader did not read each line of one result of about 51,000 characters. It read the start, the end and five parts between them.
- The arm B reader reported four labels that the rules did not clearly decide: one path and three test commands.
- The check of forms in "Arm B differences" used a private script that is not in the repository. It reads only the first line of a result.

## How to run it again

Run these commands from the repository on the development server. The label files are private.
The first command checks the script.

```sh
python3 scripts/research/client_results.py --self-check
```

The two scoring commands print the agreement counts and the input digests, first for arm A and then for arm B.

```sh
python3 scripts/research/client_results.py ~/phase0-gf258/calibration --labels ~/phase0-gf261/part1/labels.jsonl
python3 scripts/research/client_results.py ~/phase0-gf551-restart/B --arm-b --labels ~/phase0-gf555/reader/labels.jsonl
```

To reproduce a blind sample, use a fresh private directory on the same server. Add `--arm-b` and the arm B folder for the arm B sample.

```sh
umask 077
reader_dir=$(mktemp -d)
python3 scripts/research/client_results.py ~/phase0-gf258/calibration --sample "$reader_dir/sample.jsonl"
sha256sum "$reader_dir/sample.jsonl"
```

## Appendix A. Arm A input file digests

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

## Appendix C. Arm B input file digests

The 72 SHA-256 digests below follow the sorted request file names. The names identify private runs.

```text
5cb0f39dca21e4ddf887f6cdf152bc2f513565889cf289c85d6a75592b30179f
2de041bc4e2b015cb7094aed23d49d028dae690ebf6329f1c1ef9efaf6687f15
8f04c2d72a6a65d1dc14e62a5b5ea41592a4e9dadc98bbc69fc647c25bac1d75
7b6b24d7fb91190f48a1cc54f810d9777d0c0124641f65a8dfe784bff5a2e4bb
a2644956b874f9a324738c726592f6b3418ea6d74b998f6b8ec8a1b41dc33fb4
8ec9820b281ed77b5da514c87000e70107cfc526d6123dceb591cade68d2da3a
86423862ee010893b9b53ecb2e26e43e37394232f51ceee835585b04db3f8cad
f09e78184e475b54f12d7fa83ffc2a7dce6af136b71cc52a2f1e93239bbf6075
a68c98e61509d256d4defa93f7fb76a1304cbf480f3870c07f478a323fd2ca26
c4ee74818a79cafd26c92dd5baa95719868f9ce50ee2ffb33cda46549828a5b4
c35c8c42456797b68de4df3400f801474c8dcd57db2d9b8924f860b35300a8c6
d83a887b4ff4ba1d4ff0e1a7f2a0f14e79fe4e546a49bacb01f7d6c5641d121f
dcb86d0d3b46a7863dbdfb66e612b2323233498eae03ee2bf1a5a613bd9eb9f3
00a3dffc21db710909c3f0bace032d295a592d99cac68d04a93240916276da43
6db39723d6079373991624d44317693a0a79b0fe587ff5e1c5b963388a61ee52
51edefbc0255e63970ce71fc5107493801e31dc71e8a020697476b687cebb53d
995d61afed6fdcd13d299c6ecfa89de9c573542685d71ab49abe5cb399df1430
1a9b1855797e3e90ed3dea3b74b354d9f883274a995deae6c7ae2db474b42300
80fdc1066f63312b01c48efa3982ef8735f08762bd4131c1a747296c2776103d
b85bf2a2dc633b43062659f6e45327ea904cd2387254de2c57a4b03c43330753
4c6f156868a00ba36621f9562fab20dfcdef1639ee4ac49d50af138500d7bae7
2cfad9c3b655a5e98f0b4392ab1021dc8b8608495a376b11767335b9de56ce1f
44734c86bfdb079dc1b157e02d88e2f499a321dde1e27634f42bde0d328ad3af
74c45f1d660f081e13ae3d7acadb2d1e70fecb8332d6bb46755538b2b0de7d0f
bd5a4e35b4029b89602b022354d5feb2ae1bb1fad2bad75821af82e68f255fa9
4e2c30128c588d7791cae0307e6706e9f9b511736a2f842f75dc3469b466d687
370ab9af2e3ccb370e356533cda187edf2e4576f2ef8cf363277390049181126
68851dbf055ef4c943b15dd1aab4fc9c6218934c75bdc99daf14561129bc4266
c3ba46809bf49b1283547a845c06393171f453575a2f93838c3e834fcf9b5a60
ee0a1f3c062932bf00dd112bd84e4557bb0a604dfab8ca074e1ee0309283eaf8
c7e3f4aad388c5b9a2bbb0f855c53ff2ee4b0d5e260f41f3b0975863516ec9c9
64e7c024867e0b0767e2ce2f553b474213005101bd4182ef125b6dba25dc5a91
36c0dbef11b86df53e1a2f68e4bae03409db53383986ebdaafac2e1b69b08e23
54e555bdd7bdec9f3488fce758a82cd34902388be9965251058282b195914cb1
d33762db6218e72560e368da452ccdc49afb84d02209e70f75de53745cb6b1ff
6f00b0cdde2baf014d3fb7bc2c496a010ad6b0b955e63088135777526c879649
850deac230f4926de111ea3dc1c539cba8a61afbc0dd64e61cbaf3a5721cd838
a0ec0b5700099c7cc7fdae2b1644bb78f495b4601f5c47ba8bf027c215951996
4d8df56ca716bea6b3b854da5b7c30ea5307953fc0cd38f77009e07e12575bd4
bb8152f75a0c0fd8e3d4ab6dac0068b39f53d0a2c37ce9304ff292fbdf831406
b5a0b9ae16372e8c70f858eecc6bf851ea1f83f0b9dbec25ac3f3e64c2024e60
9320378a632dbd8176dca8d684305746ab82827c1b1edaafafa94d0cf9d5fb45
cfa7355e3507969a3e7294c7d00803117158400ff0a76e3a2c5000ebf6fe4892
aa0bae9538ff6e9aea1a8f136a09b8534daf6cd88c9f427e49020e4e3a8c6b82
9f31b7aad5aa12675d5ce503ac016c84e6373bf217e87910dae37646e4bd1afe
95a32e3f5bf04c5283ac3a56b254e7fe0fa84f6f04f3ee833cc7ba67b3551184
150f2340b9af97ea3cd95b03679cb7e7d5ddb5c91fd416016fea7edda7e063cf
95acd87c2315711e4f9b98274aca2da1fb9089f55930f4a3083c5e980e07c1d3
58ce6bad22c4826563af51ad3129a156ea8907132a625fbbab29b0b30447acf9
3384ec8f19f06980ed9e2eacaf5542e8f98e38a19cbd9d207cdc2a46920d3147
9f50136abcbf87dbb66722d330bd652a60732ff151cb84fb05425d7bec6a7f59
c7f339618fdb38e1bca4df64903c9c925583004179a890f4e4d0cf5ef4f45341
c064b79da9bb7c5ee21ae56bb9530ca886c7211391c72e195e42feccf4206fb4
29e8b4342f8d1eae1fa0b3a0c44c463ece44f369c106b120d6da7629c1997be5
5c90ed9cd73a9bb26648bddc84ebc2bbf80249f08cd1ffbfe7d5e2bcbf22606e
7c38be0a36812731ea8a97477295860c3396b2e7c11c63d7738dc143d9729e57
dfaddffcc3a69a9ff1e499fb21bf92a70ecfb3c9d93ca8747bedddac0d64d87c
935eba09f442b59792271d273c8439e3520e4e9036b9317e2b361ec5e31c3a39
7bdc48f266ca4b128d6ec664f97e44f3ecfb4da07410fb9e1b012131442f3eb2
1d332fa15a8065c276334d6fa299bafaeeb5e1236a63a4d6cbd7b770c8f6dd24
dff3974c80ed2303bb56f39eab1214fe5e662ff971e93e7bf7c070fbfea9b4c1
c32d4c2273b0e64dd0a97fd06ee6aba898b7d72104001485f55ed29a2e94e708
3b47ecd1d1f83a8c8158f5f933072994bf5b612ae9d7e5578d83135bc40b8db5
f3ac2c3b87dd2c893715fc1cde63e0a6aa44b459d31a4074210590320e4efd7b
426330f1f8594b4d29fe7b068fb3c33495d33558db46fb4280617458cd94bbab
6ea65fea2777016ab024103a678ef3cbfe0f392ea71c6eff297d8d3ab67224f3
bbeb9749f0e289ee24e8b3b1ff1826f5e19024d91948817acb5f3be8b74342d3
2d27ba6bc0a0585cb82a28e86174d5c44c756564cffce8d369fc552b27e8e71a
a96197ba58874cf617cb200b9a499f1d7781d0d05d737f799bcc207afc54c3f7
f9bd6568005ac22755bae3c25619bfba4eaaa58e75437b605e7792f9e83dd013
bebc58c5a5a3203d2d4ebb7704962c4c84e1a30d6ba2b57876bb8f1f5453a972
cf6f39b2804de8e24afb51178ebe71b991eb2c9be80de44d664e0288a7735cfd
```
