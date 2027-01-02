# The replay of the text check for the loop detector, 2026-11-30

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

**Date:** 2026-11-30. **Cause:** issue #1100 (4.0 plan: Part 8, `8-roadmap.md`, row 1.9 of the work breakdown). **Machines:** a CPU only. No process used a GPU.

The 4.0 plan makes the loop detector of the endpoint a plain text check (Part 4, `4-research-items.md`, section 4.1). The plan files are not in the repository. This note gives the check its first numbers.
Each number here is [MEASURED] with `scripts/research/loop_text_check.py`.

**Correction of 2026-12-11.** The numbers of this note use the historical labels of section 2. A later reading with a written criterion corrected these labels.
Seven of the 64 cut streams repeat nothing: streams 5, 6 and 7 of `66c61a0/smallrung_toml-rep1`, and streams 5 and 6 of `66c61a0/smallrung_toml-rep2` and of `a1e2a00/smallrung_toml-rep2`.
Each one writes one branch for each language of a list, and the detector of that time cut it. So they are not loops.
The onset of each real loop is now the first repeated copy, and two onsets come from a reading.
With the corrected labels, the check of this note finds 34 of 35 fit loops and 24 of 24 held-out loops. It has 8 false alarms in 1,025 held-out streams (0.78 %).
The held-out result is not a fresh test, because the labels changed after the held-out results were known.
[The replay of the Level 1 loop checks](loop-gate-replay.md) gives the criterion and one reason for each label. The numbers below are not changed.

## 1. The data is not the 1,180 streams of #261

The plan named the 1,180 recorded streams of #261 (the smoke runs 8b95baa, 4403ae8 and fc8321d a, b and c of 27 to 29 September 2026).
These event files were not found: not in the repository, not on the development machine and not on the GPU server. Three searches did not find them.

This replay uses older recordings of the same runner in the same format.

| | |
|---|---|
| Source | The event files that `scripts/eval/e2e-reliability.py` wrote with `--save-events`, on the GPU server of the project. |
| Runs | 8, of 15 and 16 September 2026: 38eaa0a, 66c61a0, 84296fd, 9756223, a1e2a00, c5927b3, f4cec76, f9c89df. A run name is the short commit of the deployed ATLAS. |
| Sessions | 224: 28 in each run (14 tasks, 2 repeats). One file for each session. |
| Streams | 2,145. A stream is the text of the `llm_token` events between one `llm_call_start` event and its `llm_call_end` event. 282,864 tokens. |
| Different texts | 497. A run often repeats a stream of an earlier run letter for letter. |
| Loops | 66: 64 streams that the detector of that time cut (a `content_loop_cut` event), and 2 that the reading found (section 2). 19 different texts. |
| Times | 6 runs have a time for each token. The runs 38eaa0a and 66c61a0 have no times. |

Appendix A has the SHA-256 of each of the 224 files. The recordings are not in the repository: they are about 65 MB of model output.

Three more `content_loop_cut` events are in the files (67 in all). They are in the sub-call for fenced file content, which has no `llm_call_start` event.
So they are not in a stream, and the replay does not have them. About 73,000 of the 356,000 `llm_token` events are in that sub-call.

## 2. The label rule

1. A stream with a `content_loop_cut` event is a loop. This is the view of the detector of that time. No person checked the 64 cuts one by one.
2. The loop starts where the last repeated run of the stream starts. The script finds the earlier copy of the last 48 characters, and then goes back while the text repeats with that period.
3. The build session read each stream that the check flags and that has no cut (17 streams), and each stream of 700 tokens or more that has no cut (9 more streams). The event files do not record the token limit, so the length is the rule.
4. A stream that was read is a loop only if it repeats until something stops it from outside. 2 of the 26 streams are loops. They are in the script (`READ_LOOPS`).

The streams that were labeled by reading:

| Stream (run/session/number of the stream) | Tokens | Label | What the reading found |
|---|---|---|---|
| 38eaa0a/aoc_slope-rep1/6 | 8,189 | loop | The old text of an edit counts line numbers ("92..", "93..") up to 1226. The stream ended at the token limit. Each repeat has a new number, so the detector of that time did not see it. |
| 38eaa0a/aoc_slope-rep1/7 | 2,130 | loop | The same text. The time limit ended it. |
| 38eaa0a/bugfind_tiebreak-rep1/11 | 78 | no loop | An edit of one line. The new text repeats the old text. |
| 38eaa0a/bugfind_tiebreak-rep2/9 | 78 | no loop | The same edit. |
| 66c61a0/flask_pause-rep2/3 | 106 | no loop | An edit. The new text repeats the old text. The quoting is damaged, but the stream ends. |
| 84296fd/multiturn_stats-rep1/16 | 203 | no loop | Five print lines that are almost the same. |
| 84296fd/multiturn_stats-rep1/17 | 273 | no loop | The same print lines, as old text and as new text. |
| 9756223/multiturn_stats-rep1/16 | 203 | no loop | The same text as 84296fd, stream 16. |
| 9756223/multiturn_stats-rep1/17 | 273 | no loop | The same text as 84296fd, stream 17. |
| 9756223/aoc_course-rep1/3 | 651 | no loop | A file with two blocks of the same if and elif lines. |
| c5927b3/multifile_cli-rep2/6 | 405 | no loop | The model writes "It should be" three times in comments, then ends the call. This is the nearest case to a loop. |
| f4cec76/add_function-rep1/2 | 208 | no loop | An edit. The new text starts with the old text. |
| f4cec76/multiturn_stats-rep1/16 | 203 | no loop | The same text as 84296fd, stream 16. |
| f4cec76/multiturn_stats-rep1/17 | 273 | no loop | The same text as 84296fd, stream 17. |
| f4cec76/smallrung_toml-rep1/16 | 506 | no loop | A test table: one row for each language name. |
| f9c89df/flask_pause-rep2/10 | 138 | no loop | An edit. The new text ends with the old line. |
| f9c89df/multiturn_stats-rep2/17 | 237 | no loop | Four print lines that are almost the same, as old text and as new text. |
| 38eaa0a/bugfind_tiebreak-rep1/9 | 1,765 | no loop | A long function with damaged quoting and some tab characters at the end. It does not repeat, and it ends. Not flagged. |
| 38eaa0a/flask_pause-rep1/2 | 2,343 | no loop | A full HTML page and its Python file. It ends correctly. Not flagged. |
| 84296fd/flask_pause-rep1/2 | 2,344 | no loop | The same kind of text. Not flagged. |
| 9756223/flask_pause-rep1/2 | 2,356 | no loop | The same kind of text. Not flagged. |
| a1e2a00/flask_pause-rep1/2 | 2,342 | no loop | The same kind of text. Not flagged. |
| f9c89df/flask_pause-rep1/2 | 3,621 | no loop | The same kind of text, longer. Not flagged. |
| f9c89df/flask_pause-rep2/2 | 2,339 | no loop | The same kind of text. Not flagged. |
| 66c61a0/aoc_slope-rep2/3 | 714 | no loop | A file with long comments in which the model reasons. It ends. Not flagged. |
| c5927b3/multifile_cli-rep2/5 | 700 | no loop | A class and comments about typing errors. It ends. Not flagged. |

## 3. The method

After each token, the check reads the tail of the stream and computes two signals:

- **The compression ratio:** the length of the tail divided by the length of its zlib compression.
- **The repeats:** the number of sequences of 4 words in the tail that are also earlier in the tail.

The check fires at the first token where one signal is at or above its limit. It does not run while the stream is shorter than 200 characters.

A loop is **found** only if the check fires at or after the start of the loop. A fire before the start is an **early fire**: the check fired on text that was not yet a loop.
A fire in a stream with no loop is a **false alarm**.

The size of the tail and the two limits were set on four runs (38eaa0a, 66c61a0, 84296fd, 9756223: the first four names in sorted order).
The rule: of the settings with a false-alarm rate of 1 % or lower, take the one that finds the most loops. Between equal settings, take the lower median delay.
The script tried tails of 250, 500 and 1,000 characters, ratio limits from 2 to 10 and repeat limits from 4 to 60.

**The setting:** a tail of 250 characters, a compression ratio of 3 or more, or 6 repeats or more.

The other four runs (a1e2a00, c5927b3, f4cec76, f9c89df) are the test. The setting did not change after the first look at the test runs.
The labels of section 2 did change the fit one time: before the reading, the two aoc_slope loops counted as false alarms. The setting was the same before and after.

## 4. The result

| | Fit runs | Test runs | Test runs, only texts that are not in the fit runs |
|---|---|---|---|
| Streams | 1,096 | 1,049 | 215 |
| Loops (different texts) | 40 (17) | 26 (7) | 3 (2) |
| Loops found (different texts) | 34 (11) | 24 (5) | 3 (2) |
| Early fires | 1 | 1 | 0 |
| Loops not found | 5 | 1 | 0 |
| Streams with no loop | 1,056 | 1,023 | 212 |
| False alarms | 8 (0.76 %) | 7 (0.68 %) | 5 (2.36 %) |
| Tokens from the start of the stream to the fire: median (range) | 218 (63 to 3,754) | 218 (63 to 3,734) | 147 (113 to 147) |

The delay from the start of the loop, on the found loops that have a recorded cut:

| | Fit runs (32 loops) | Test runs (24 loops) |
|---|---|---|
| Tokens, the check: median (range) | 153.5 (18 to 169) | 169 (32 to 169) |
| Tokens, the detector of that time: median (range) | 667 (150 to 676) | 667 (150 to 674) |
| Seconds, the check: median (range) | 6.3 (1.2 to 6.4), 22 loops with times | 6.3 (1.2 to 6.4), 24 loops |
| Seconds, the detector of that time: median (range) | 24.7 (5.6 to 24.9), 22 loops with times | 24.7 (5.6 to 25.4), 24 loops |

What the numbers say:

1. **On the test runs, the check finds 24 of 26 loops with 7 false alarms in 1,023 streams (0.68 %).** It fires a median of 169 tokens (6.3 seconds) after the start of the loop. The detector of that time cut after a median of 667 tokens (24.7 seconds).
2. **The test is weak.** The runs repeat the same tasks, so 834 of the 1,049 test streams have a text that is also in the fit runs. One text (a run of zeros in a `run_command` call) is 29 of the 64 cut streams.
   On the 215 test streams with a new text, the check finds 3 of 3 loops, but it has 5 false alarms in 212 streams (2.36 %). This is above 1 %.
3. **The false alarms are healthy repeated text.** 9 of the 15 are a call with old text and new text (4 `edit_file` calls and 5 `replace_lines` calls): the new text repeats the old text. The other 6 are print lines, test rows, code blocks and comments that are almost the same.
4. **The check does not find a loop with a long period.** The 6 loops that it did not find and the 2 early fires are all in the task smallrung_toml. There the model writes one `elif` branch after the other for a list of languages. The period is 158 to 347 characters, so a tail of 250 characters holds less than two copies.
5. **The check finds 2 loops that the detector of that time did not cut** (the counted line numbers). Both are in the fit runs.

## 5. Limits

- The data is 8 runs of 14 tasks with one model in September 2026. It is not the 1,180 streams of #261, and it is not a sample of the work of users.
- The setting is a fit to four of these runs. It is a measured property of the check on this data. It is not a proposal for constants of the product. Row 2.5c of Phase 2 builds the mechanism.
- The label "loop" is the cut of the detector of that time, plus the reading of 26 streams by the build session. A loop that the detector did not cut and that the check does not flag in a stream below 700 tokens is not in the count.
- A stream with a cut ends at the cut. So the replay cannot see a check that fires later than the detector of that time. On such a stream the check is "not found".
- A false alarm counts one time for each stream, at its first fire. The replay does not show what a cut of a healthy stream costs the task.
- The three cuts in the sub-call for fenced file content are not in the replay (section 1).
- The replay did not measure each signal alone, and it did not measure the cost of the check in the proxy. On one CPU core the replay of 282,864 tokens with three tail sizes takes about 90 seconds.
- The seconds come from the token times of 6 runs. They depend on the speed of the model server of that day.

## 6. How to run it again

```
python3 scripts/research/loop_text_check.py --self-check
python3 scripts/research/loop_text_check.py <folder>
```

The folder has one folder for each run, and each run folder has the 28 `.jsonl` files of the run. The script prints each number of section 4, each false alarm, each early fire and each loop that the check did not find.

## Appendix A: the SHA-256 of each input file

**Run 38eaa0a**

| File | SHA-256 |
|---|---|
| add_function-rep1.jsonl | `6c4fdf8de51bb0cf2a61cac5653d06fc5246a65b6927a0e6b8484b382baf0b97` |
| add_function-rep2.jsonl | `76d38aea1ec25f2dedda19e5ae90fcf34a29174e1b2ada538adcc6bdf611e0fa` |
| aoc_course-rep1.jsonl | `708cad7aaa7c6d0d59030b862362a4d809875616f0a290fc02ce157e1422379d` |
| aoc_course-rep2.jsonl | `b49c656bafecc4a2d53cb2414a4d0bdaaf1dfef6602bf5c2bff96665bfe78110` |
| aoc_shoal-rep1.jsonl | `c537d76345a2451dfe3303f8af32b5083a9ec1911b3c7291093e49f28afd1d47` |
| aoc_shoal-rep2.jsonl | `708177579144c90b08a4f7e544acfd06c1e9350f72857f3c76e0c8a1cf1f5788` |
| aoc_slope-rep1.jsonl | `82e2104d2542f1b0b25cabe59cfdae28753bcca83797ff207a7571c8b80f6dc6` |
| aoc_slope-rep2.jsonl | `89bbd5ac7a03a51764a2049fa98fe4cd258c980992c6e453b2907d69f3238131` |
| aoc_sonar-rep1.jsonl | `37732e752a94d3056c74aa54d2ca02db7c9da02f0987d00f1348040fe2503eb3` |
| aoc_sonar-rep2.jsonl | `3a5bde689d81cb878a4f073e23480583686591e094688fb48a3b1b51d0ac1d23` |
| ask_bug-rep1.jsonl | `2c3fe116d961fa0d1449153b771775612eeef5ffd931868a66439fd6671b6ed2` |
| ask_bug-rep2.jsonl | `03a81a517f6589a287b42aa68a77b5177f60e8042455cc72e931d8a2061ea8a7` |
| ask_explain-rep1.jsonl | `9989ab68fa550cd3f12b2f8eed5710aab743aed1d8c7e469ff7d821c9cf47601` |
| ask_explain-rep2.jsonl | `c4522444ed1c44008dba3d8046b3fea7723fe5bf729e7c4d94969b5bf5e5c2de` |
| bugfind_tiebreak-rep1.jsonl | `26485ec1111a9ef37b1fd8563d365eed340d6532ac6f3aac9fefc0d9c0108be1` |
| bugfind_tiebreak-rep2.jsonl | `da4d654a89c8ad741f65531e60dc0a301737f40589c5c826f6deaf878dbf8ec3` |
| flask_pause-rep1.jsonl | `6047462c7467ffb63355922673fd3dfe502f0b5c504de1ae651bca5cd4c3ec05` |
| flask_pause-rep2.jsonl | `d2049bb52476634192c4049cb8b0c514152a5377f0094e083c651102482860a1` |
| go_offbyone-rep1.jsonl | `83fd30928a8e193a52af3d48d12f49e8b5592ee991ae0d3dea7143d9207ccaae` |
| go_offbyone-rep2.jsonl | `a4346eaf0bb03c7a02efe564ad0b83613ba059a9e9c408342c3267866b3cb216` |
| multifile_cli-rep1.jsonl | `dc4a98c28149ba42669eb485a50a415965f3ccbb14bfe813242d49898e882933` |
| multifile_cli-rep2.jsonl | `72b2961f80a828da9d63cef251c269e5750f9df4710b1cdd7fd3bf8f32197f9b` |
| multiturn_stats-rep1.jsonl | `4f366ab23a88421a3bc3ed4af50fd84c6d5ed27a065543986d4836d5a312d80a` |
| multiturn_stats-rep2.jsonl | `fa75d5ff6d5310c0b00515fd5dc12ad979288141db9b56e88548c993127d8b2a` |
| offbyone-rep1.jsonl | `3ca21f27e0dfb7f3aadcc6918fb6f6282d65288f4f0472e79f2b13d420615006` |
| offbyone-rep2.jsonl | `209bec09bf41ddf455fff61fcafeb4ae4f58012b1cc46c83d7401e5c6c05f582` |
| smallrung_toml-rep1.jsonl | `d1e7102d826f6655dcaaf4f3a9cdcbae9a57fb3b338465a5cd29e20c8e23b02b` |
| smallrung_toml-rep2.jsonl | `b2b56170a992c6556cc63359f8b452690a0d2956b09dfc02dddf3fa02c34b91e` |

**Run 66c61a0**

| File | SHA-256 |
|---|---|
| add_function-rep1.jsonl | `0f74282375ee1ec10b33b78dc8e1367b2b06f94b66b2684e4b6000a4cd886efc` |
| add_function-rep2.jsonl | `5f4e666aac850876d4b1ef9b558c4cf3ed0cac4feaea64ff6920157ea46dd292` |
| aoc_course-rep1.jsonl | `c0741c86b6e1c9a6d4f36fe195bc66d74a980ded733fe02bb7ce13e1dac69f1d` |
| aoc_course-rep2.jsonl | `90c6bb997c81113696cb2b183e30f90420567aed132e27e645cef64a615be5ea` |
| aoc_shoal-rep1.jsonl | `66c2b739ca9044a3e09101b6091ce8c2bb5d2f9aafd38588cefb8898ed65c5bd` |
| aoc_shoal-rep2.jsonl | `ed326af30a9ac052d20b29ca385e175b75c9ca212c66998dbfb61dd97ce517ab` |
| aoc_slope-rep1.jsonl | `4e968c68af21e27589baf69a4ee1377f72cc4bde6ca6ce39f6e534ddca92a78e` |
| aoc_slope-rep2.jsonl | `c4248dd627aea6cf91d5153f9aec39b1ae02b48f6dea1f9b231b6a2830c576ed` |
| aoc_sonar-rep1.jsonl | `2e816cd83bf9c585f6aa96b117924f5b2c66b576e39d02e5c4b90005bdb941b4` |
| aoc_sonar-rep2.jsonl | `8b87d4a4b6212c0c1fefd72e9e40affec620d760a7ac3290c98d67279ca73778` |
| ask_bug-rep1.jsonl | `e421a6fceff248350eb72214b22d9602d895af42f49d16844ee3534bf2fd0779` |
| ask_bug-rep2.jsonl | `deb63b4c78fb0c86a34c92b92e6a75668157f7d18c5b8c6511fe95609a2132a0` |
| ask_explain-rep1.jsonl | `40de202034fa2bdc345f483b6d46f862a1d79ec218411b9a7aa4bd38117a6841` |
| ask_explain-rep2.jsonl | `5961f473c8ac609939913056eaef38f72f71b551cec918e4d50487f8f9aa1685` |
| bugfind_tiebreak-rep1.jsonl | `e392cb34acc6fcda9ee9fc50d344fde9d1018dfcf417998a4a23223d8285edb0` |
| bugfind_tiebreak-rep2.jsonl | `a187c591db82a227e1f984f584f3e2009f1362ff8e0f0b84be6e6daada82bb15` |
| flask_pause-rep1.jsonl | `e104b11deeae2bbfea33c8015422312f108b680b99677c1f1a5853b30543d9e3` |
| flask_pause-rep2.jsonl | `d082a643f3a7c23847e7cba363dc29dd5b06fbec048d53b6f35852135b9b1c0a` |
| go_offbyone-rep1.jsonl | `3cc33d6c077290659a115a955dc72225b0a329757952e8a5cb74db646589fa85` |
| go_offbyone-rep2.jsonl | `6514ee01405900fb20fd91a465f1a9a677a191c5a5a8b6e46ffebf9b0257b32c` |
| multifile_cli-rep1.jsonl | `13370ca7af33ae06912d0e095e9b3d2e6623dbb049bd4802a2f4c3f7afd321fc` |
| multifile_cli-rep2.jsonl | `f4d405fe31b7112f34909488fc6af9ee6b6e3c95f62cf7bf74d25c9c8c314d40` |
| multiturn_stats-rep1.jsonl | `b137fac8033a19b47aee33ea3afb97b5d2cf018b61a4bde8fe9481e10526f9d6` |
| multiturn_stats-rep2.jsonl | `0fe5aa61b62e9ab152157ab752aeb42620be31b8afcec12cc73c6157917e2653` |
| offbyone-rep1.jsonl | `0cfdabc64290960319c6ccef6a9f9fa7622f3df76068eba8a21940815aaebebe` |
| offbyone-rep2.jsonl | `8a3bfeab9e494554aa99b84b21963b4466db01d861468defeb0b3cc2f2e2b7d5` |
| smallrung_toml-rep1.jsonl | `b24f8b2f588bc3bd2193aefb605fd89b05e6dff789539a804673b3241a1e4337` |
| smallrung_toml-rep2.jsonl | `1a65ef0454e0f4c785835255e770589846c3d42ab5a3ee028f8c51c59e8242f0` |

**Run 84296fd**

| File | SHA-256 |
|---|---|
| add_function-rep1.jsonl | `2d4925921f93e896171220f21d2bc561a7e29c715a88e291d97aebd5ce77cd28` |
| add_function-rep2.jsonl | `324c8ef9483d21d0cce85dbe7ce3e08c0a3aa7c91b9cad635aa153a24a7254cf` |
| aoc_course-rep1.jsonl | `5102c2814fdad1b582b2aade46b98d8b6f32fe2b200478e6d6f8e7e0ca603076` |
| aoc_course-rep2.jsonl | `e7e85f53284bd5da552c568766204354809e45640ce5bc3620758a8d5be57eed` |
| aoc_shoal-rep1.jsonl | `e500f80c8eb28f1f54df9c571c948c8325a54580f4de24846c30686816d2ccdb` |
| aoc_shoal-rep2.jsonl | `5b9062e385ebaf5d21adff6936ea598b4fdc96e6b2df1a9bfcfd25b2fe128312` |
| aoc_slope-rep1.jsonl | `48cd570650221155826c28cb4535904927dcaca3fc876d15912ce743d2fa3eb5` |
| aoc_slope-rep2.jsonl | `48b61dd9365e0a731b52ff17d595173a873a0496b561bfa158e1af18d968a916` |
| aoc_sonar-rep1.jsonl | `a66ef8ce3a900fa9be6d59c24b99a7e996b075a3f6e33edd7c60d3c8a4761f3d` |
| aoc_sonar-rep2.jsonl | `ad0427f02bd89b921ee23ddb3d4182e00ab86bbd46a8fb1193d18f62270e42dd` |
| ask_bug-rep1.jsonl | `5f66c6fd9ae7ea969f6e3be3f238903f66bed11d15c1556364b3cbfb3c40b30b` |
| ask_bug-rep2.jsonl | `758b798c442e62e7c076be3ccce2d2b6374378729ed63d24fecdc0bf8d9bfdb9` |
| ask_explain-rep1.jsonl | `8515e75669eff90f93f82f92285b644b364aa53d49244ac415b68a5049bf9bd1` |
| ask_explain-rep2.jsonl | `f3cb0c1fc489e441364be0a4d76d94e0f29d8a6011f8edb41dcb83be87d7bb76` |
| bugfind_tiebreak-rep1.jsonl | `f3c03e38d57ddc477acf6364dd1c4aff34faf8b04134084dcb463344ef938d11` |
| bugfind_tiebreak-rep2.jsonl | `aa92bd2081216674a5c35ed620def70fcf2ca35b4b3ebb4ad89090a017338c7e` |
| flask_pause-rep1.jsonl | `912ec07793890bc988db3c495fd35c1090a39b59784d1f7fceb1fc09190aa72c` |
| flask_pause-rep2.jsonl | `49bc48ccd390703e035b7b13819769aeaa274c5261881a0ae2c1ffc52f5052f7` |
| go_offbyone-rep1.jsonl | `61234f9e81ccbf8ed09ea27b93761dad6d9bb06a0abe1a6286bcf2bd047c0ae8` |
| go_offbyone-rep2.jsonl | `d56ee32218f98b0dc50a4b34b325b9d42281181761f2e728a2b7403be858c925` |
| multifile_cli-rep1.jsonl | `6152bb73e75fac92890704a30504211abda41d98dfbab7408b8d5d86ae348d23` |
| multifile_cli-rep2.jsonl | `7d1c6cc995ddcf762691b81259d604db229459c856c9e61a1cdbd16a8635c898` |
| multiturn_stats-rep1.jsonl | `a82b97593f8d3cac5a82237d86d5a9d762138b8c25ea38324e544509679670ca` |
| multiturn_stats-rep2.jsonl | `a93bb01a982d83bea060657072eaba430cbaa495c514ae3a145abf585b372120` |
| offbyone-rep1.jsonl | `bf893a68ed540f5c45eb3b684cb29772df81c288652806000ac1298a4525d229` |
| offbyone-rep2.jsonl | `93a4581843b574d5721f7bfdb28a4896f4e32587cf0b9154fd6c62c3578d1c0a` |
| smallrung_toml-rep1.jsonl | `43979d7da7af4346066c20bdac58d58b7b379559f431b783e41311f61a07316b` |
| smallrung_toml-rep2.jsonl | `824defbaa7850cd094de1401c8df692aea7a241fe97dfcf5ddbb116dd256ec78` |

**Run 9756223**

| File | SHA-256 |
|---|---|
| add_function-rep1.jsonl | `fee8e7f76053ce209c49503aa396d5510fa2916a8afb64f415aef3012c7eebe7` |
| add_function-rep2.jsonl | `0f9d0d134ddac9fee8ce5d477416ef516824497ceb3d828e8a295bc15e6dd939` |
| aoc_course-rep1.jsonl | `136801e0507b0ce984c8c38785d777a0bbb9fc175cb840609fc79c23ea213994` |
| aoc_course-rep2.jsonl | `8f78d424f2a579367c8f70017b11f40a1c7689f7c6e7f16759ba42364a4bd84d` |
| aoc_shoal-rep1.jsonl | `a5cbf95ae8cc577837b022d205e743c7d219eb29cbb80a15cbcd2d2cd3caabe5` |
| aoc_shoal-rep2.jsonl | `fb36acb87e0510df8648aa3e73946e2bce5954309ef1eea303cb251aff68235a` |
| aoc_slope-rep1.jsonl | `525012ee64ec2d235348eeb18cb9dca497e1c617f289ec760231d3aeeec8e2f4` |
| aoc_slope-rep2.jsonl | `0d134fc0ed7649b427c26f3278a135bc76755cc5ec91c843b8857d9d07c4f41c` |
| aoc_sonar-rep1.jsonl | `3b2bdb985b8cf75ae3ce0d81d9be1dbb90db01509e631d14182db0e5d0fda2a4` |
| aoc_sonar-rep2.jsonl | `e835a7cad7ac702fdebcca8761859779861858bbc8cd01842bb91fbd541f74a7` |
| ask_bug-rep1.jsonl | `6d9582ad728dc1172b065164f8d5e7dcfbb547e4ff8734da09a0552728af9240` |
| ask_bug-rep2.jsonl | `df3c4ee25caf6fe95782c1213319f8ef0634f574f0f88c5a19a26fb3f8a4c607` |
| ask_explain-rep1.jsonl | `4650deb35803b371f779b23c86b1ba7296713db0262cd27346712b8ed1f4cb64` |
| ask_explain-rep2.jsonl | `8c4f9466d805ab651210200e57d72c055044522200661920ed7362cdc277e93f` |
| bugfind_tiebreak-rep1.jsonl | `6425bc706a579f64c80939a3355f73300a3a0292fb8fbf75a2bbf47e5c26e778` |
| bugfind_tiebreak-rep2.jsonl | `a34aeb5a5a569eeed77e4edba9cc0b769eea8e384dc1daf0b2b0ed0a3b017544` |
| flask_pause-rep1.jsonl | `3c44fa7aaa0612c0b5bbb86dacc19eac929d82208f6b230a86bb6510ccd2652e` |
| flask_pause-rep2.jsonl | `ea0540160245408233ff706b866424cdac9f773a89b979f8f9c1304763361f03` |
| go_offbyone-rep1.jsonl | `ed6aa42605c656aa314fd52aeaeb6684e2b62ae6ab84949a9c085b28129906d1` |
| go_offbyone-rep2.jsonl | `a4e5128ee6dd162c8420ae771e8c80b5659d90a7d39a6cd5ad8ab7d66bbb5b27` |
| multifile_cli-rep1.jsonl | `6b2b04b8daf3ce1b6e86da5b0cc4650f8a12daba46c483b0205e61d901982a1e` |
| multifile_cli-rep2.jsonl | `779418c17c3c2e590c0ced9d79625731ba13357664d648ed880b745c68a623a0` |
| multiturn_stats-rep1.jsonl | `f56606cf8fc1edcb871ec7f023df3ae43177a925af92ead8549527afe074e41a` |
| multiturn_stats-rep2.jsonl | `dcfa295361acc3ecef67a687d65041244a9a6a80c6898b84fc77c25106ff2433` |
| offbyone-rep1.jsonl | `87b3c3acc3c7f9fa7c8c3dba98fe37a789744c8df94cc5fcd4d6683e6e7479c1` |
| offbyone-rep2.jsonl | `2b5eb2c0d664fd2d334d6bb28ee7fa4a6b24cbe8679fb243f4b381f0eed8abc8` |
| smallrung_toml-rep1.jsonl | `bf91ee5d398d25a11d411b49e9240648448c11860e11568ab4e4c34f8c3b84fe` |
| smallrung_toml-rep2.jsonl | `9621059127965189e82440bbd174591ddb251dfe9a3935cd27688dee0a5f6137` |

**Run a1e2a00**

| File | SHA-256 |
|---|---|
| add_function-rep1.jsonl | `f4c05e978d0689ee8ad27775f0a675755e651f38dc9aeb7165ba9d497c23eb71` |
| add_function-rep2.jsonl | `051fc3307d14078624ec8237d90e2365d5960da7d362542ea3aa943ba93643a2` |
| aoc_course-rep1.jsonl | `84a88df1c57991767e9ac0312a252e0664c128a56d40a61353df045ece6fbab3` |
| aoc_course-rep2.jsonl | `f9ad1769691cde81b121db42dfe4c1bc950bc85597e074ccbfa1c72c74ff48cc` |
| aoc_shoal-rep1.jsonl | `943fb0a3c4994e8d914b272b9ea52305d29833bf0a1f022bd9a507afb7c79a28` |
| aoc_shoal-rep2.jsonl | `c13d7e9d5e136ae78144dfda14941c9ca88c01facf029269ae3cf4844cb99d7e` |
| aoc_slope-rep1.jsonl | `033c1e3e9358b878adf9b74ad4c65faafca8e8217836c542be6266357d94fa0a` |
| aoc_slope-rep2.jsonl | `69b1c6842604e07c5c6e4385235973ab7533e3ac7e4b7dc63248b02498c2e860` |
| aoc_sonar-rep1.jsonl | `489a2ea78b1f1e3fdd8faa596d044aa7da3d8502bb99a2b9a138c0f3aee44acc` |
| aoc_sonar-rep2.jsonl | `ff91ad396aa2181679bab693b30168dec7b17a4e7a3092f61391e815bbf42d5d` |
| ask_bug-rep1.jsonl | `256542ec6e2e098c90062f2a9f0e52cbdaf69a3570e61ec09c56edb87ea935b5` |
| ask_bug-rep2.jsonl | `d962e686de6b1a5be1333d183681ba026adac1b69f122399ce25cfeb40db7ae2` |
| ask_explain-rep1.jsonl | `d4696c3546cd78498f622a7edd8a7660e8145ad7ed5fd15e796d77b2ef2a4a20` |
| ask_explain-rep2.jsonl | `cb7109f9d5492d5e91679b4c0ecd697c576e85ff3ed1cc79e47e022b432dda37` |
| bugfind_tiebreak-rep1.jsonl | `846ceefec06830007052ab9070ab66b1fd03c223b701a5eabdda0d9df02afe14` |
| bugfind_tiebreak-rep2.jsonl | `317ca17dfe4357b0e34ad9fb326c1933bf4a2c3fc52c1d0f8ea5f2570b6c642c` |
| flask_pause-rep1.jsonl | `db512984e0d2a7cb45c91390005edf390a83153aebb537679b384fbe90ca69c9` |
| flask_pause-rep2.jsonl | `80b7e8b77682d9cb63df75d47b60747d4caa069029015c622deef4f5fdd82668` |
| go_offbyone-rep1.jsonl | `a5bd0cee1f62a92f02695edb1e2f81939e51def3624c6916b39b2f763530808a` |
| go_offbyone-rep2.jsonl | `c2935b44481f5617c557d4c6e3de90dc71c0f9bd918cf93ec5f3f61dee80e6fe` |
| multifile_cli-rep1.jsonl | `2dcde1c5e3238ed952f740fe9e7ebdd7f853ff07938feb01a9ead5be234dcbb2` |
| multifile_cli-rep2.jsonl | `17f7a5a57194d6ac5587a99011865a88ccab12fd98f63462c913a69e1bf18b22` |
| multiturn_stats-rep1.jsonl | `a944be003a01c581087caab8706dfd4806e0114f90b7343b51663e1c016191f8` |
| multiturn_stats-rep2.jsonl | `2a5887434cd6889f96703ac74a1780c703568056bf0b4b5ae416394c5d0374d9` |
| offbyone-rep1.jsonl | `8f190a44dfc85a77af9faf92e3e7f8b9d0956ec186de185f6d547d3730a69579` |
| offbyone-rep2.jsonl | `6746ab71e6c67181cc4585f750b9f380abcf24ca10c9cb38328333eb9f90f5c2` |
| smallrung_toml-rep1.jsonl | `b68ac36b864a631d1920c154142f420496611c08a00c3420ea4a550c3829e5ab` |
| smallrung_toml-rep2.jsonl | `9550a734f651dbbdf581c05a682943f8b40fe367e7ce95773dee937405c7b1a4` |

**Run c5927b3**

| File | SHA-256 |
|---|---|
| add_function-rep1.jsonl | `228db3c5eb28bfd84d2922bfe1817790e261d61219922af520a86cf146970f35` |
| add_function-rep2.jsonl | `2ef44eff522028f59f40da2d7a5f5013071c576b120b4f6ba6de59bee783633a` |
| aoc_course-rep1.jsonl | `19f569eacc39d43d995f85a58a42531225c9425ffc8f754e283c870480938054` |
| aoc_course-rep2.jsonl | `468cc991906dc2078549400d6dab5a58af34be8cbe53e75dd88b518a5bb4e1ea` |
| aoc_shoal-rep1.jsonl | `642fca1b8fb74ce96ecf580df94ac328177e1cfc038fdd036f78f027296bfd7e` |
| aoc_shoal-rep2.jsonl | `a4669c5ef6e5df113d35da7504b3e90056fc78924584ec29125e82868e0ed484` |
| aoc_slope-rep1.jsonl | `c60dc3758f49218b6f0fe5d1f1f766c7c059f7c97395ae920074c91a3697a08b` |
| aoc_slope-rep2.jsonl | `ad3768a91f2d523afe7a85d6800558407efdf5b0831767215231243d60fc9acc` |
| aoc_sonar-rep1.jsonl | `4fce7974f624786a840de4c19bcc3ca2ef7c620afa797a225411103fb38bc7d8` |
| aoc_sonar-rep2.jsonl | `c68b755bbd82a2397caa216edff6c79865abd6e871699f7712af2866146eaa87` |
| ask_bug-rep1.jsonl | `88fc31470601b133fb51c23098aea65934bfc58cd9a84da259cdb2c38878bf8a` |
| ask_bug-rep2.jsonl | `a99932e7bff074d3a43cbbf75e462770096c58c08ef29631645afed5a525c42f` |
| ask_explain-rep1.jsonl | `591c342d2fb263179449f9ff2ee92a49d89a7292e0420d8edd5a36553f6c43a0` |
| ask_explain-rep2.jsonl | `260639be5e003ea1ed5533a6e7922fc1060c9bbd1687ad63941a6ca8bcd9fca9` |
| bugfind_tiebreak-rep1.jsonl | `240fd03b6b5bf141b4bf7055b4431d877152e2fae7e657e24d8b6297b735a5f8` |
| bugfind_tiebreak-rep2.jsonl | `d8061239be34dcbeea18fbe1117715dfaa388aef191228f0f4d9944410caa3ba` |
| flask_pause-rep1.jsonl | `cedee814462d853a13adae0acfbfd5eb9baf9e7eb0516c8a3ca1204c7f801b08` |
| flask_pause-rep2.jsonl | `671fb290202a0d27c90a963645b3576b6c59a6c4c61322e40b5d7247e0ecd1f1` |
| go_offbyone-rep1.jsonl | `0c3e7818b44fef2584ee1bf40af259ba185e09a0f7c10ca964912c4d52da3de1` |
| go_offbyone-rep2.jsonl | `cc5c66edead7f24a7c2e9164cb79b186508d1add24ec9944fbba2635625e5bf5` |
| multifile_cli-rep1.jsonl | `96a473720c1b963515eb2d909285f3fc33db532753307512df9d3d60b74b6c0f` |
| multifile_cli-rep2.jsonl | `a576eaaf3c0c61ec8da8db7ed71848f1b7e7c0f17169d5abea0a1fbf1a031397` |
| multiturn_stats-rep1.jsonl | `d82d6caba4313d85a9831609dff6550c8163b6a3f4c7a73d867dfdd51831208b` |
| multiturn_stats-rep2.jsonl | `f3e24e869ed636fbcef5529491b1a5dd29ece1d9d7b46a25fa4f8ebac1a15f0f` |
| offbyone-rep1.jsonl | `6816da88971b077aed687649d54c44921da7d608d9c5d6c673111c58dbb494d0` |
| offbyone-rep2.jsonl | `4595bf091342affe3c5377a97e39daab1033ca286d23c7f0f29cdd3589bb1eb9` |
| smallrung_toml-rep1.jsonl | `07d48b4058333368dd5db393c2cd090c13d5f5c8c1454ce2f84f5e7c9e87c299` |
| smallrung_toml-rep2.jsonl | `3e040d395a0514b4c8cd63c2bc7cd02437ef8999379adfd5f4711cd351dc78ba` |

**Run f4cec76**

| File | SHA-256 |
|---|---|
| add_function-rep1.jsonl | `39cdaf4b2f9ebe8e970cad26a83888502a527d4848872f1eda0ea571d08e40ad` |
| add_function-rep2.jsonl | `85eb1e626f504acb747b62841c4452b92dff5f02cdadb32870a7dfb68f1ece7d` |
| aoc_course-rep1.jsonl | `0c24384c6a92a033b5fb69f467b7171356a7ca46f6433beb6d3d835a9544e2d3` |
| aoc_course-rep2.jsonl | `d078ab5d649ce8cc5c027853e83b1217795e2982fcb2dc2f561b3915fe07f904` |
| aoc_shoal-rep1.jsonl | `d80019c1e142acc7961cbb13c52d9428094f2597c08c7f0cd0e49cb3be769c40` |
| aoc_shoal-rep2.jsonl | `581fa109bf66a754fd8988c3e844d471e75394eb8f6d7d54d09ba0b2cbcfe7f5` |
| aoc_slope-rep1.jsonl | `bc9ae77e2a737d39597d8dfbd981ca7a7d19ccce88164fda6d9ab2f4a4616965` |
| aoc_slope-rep2.jsonl | `537502fcc4576b9bd6c41f79baa4f5ccd3c4cda989dc32642dd7ee35aeb93f09` |
| aoc_sonar-rep1.jsonl | `027aad07d34d358a8f779e7d6421831ee8500b79699079e6e0f386a55f81cd46` |
| aoc_sonar-rep2.jsonl | `cc191ad6db8f547d6ef562d461483bce187a90fc0d31359c45e5ebd61d0e1bab` |
| ask_bug-rep1.jsonl | `bc480be5ba269b6516342d8881d30010089d9784e82676e51126009ed2686e1e` |
| ask_bug-rep2.jsonl | `6f11f475df0415c72cf3cdf585dd5f2b2b4ea066139b9d24e11e2cc3243655f8` |
| ask_explain-rep1.jsonl | `38a9c5cde335b1151e747267f44bdbed65db2726e214f870e2f4f4cbc6537d3b` |
| ask_explain-rep2.jsonl | `d09c28096349f56f7d3d2f01f9e3059c4bc96b26ee71718af5241e32f4f5f6c9` |
| bugfind_tiebreak-rep1.jsonl | `3347d6f1bc9644f43d80b47f0df6589103179d1357474364afecd86d0a0be2c9` |
| bugfind_tiebreak-rep2.jsonl | `ad361c360551b75ee9711b8066147135f81c96fe2682096901143b18a30add6d` |
| flask_pause-rep1.jsonl | `de5c9a745a3c080985f40de9c6ec00fb06c65da244ba4ca7e406c15dd0ae8a1d` |
| flask_pause-rep2.jsonl | `e09919eca22cde732fa88a9394da83866ca6c32973c71e2146d72de77a9d4767` |
| go_offbyone-rep1.jsonl | `eec60b5167510a9d187f579a2f892944ed7c74f153a0f22c503966186509eed2` |
| go_offbyone-rep2.jsonl | `5a8f31dd5e51648373b03e93f56393ce5e43f661614de34a4829533126ca3e54` |
| multifile_cli-rep1.jsonl | `65f73d62bf7f3a7f54f5c8b6f2fbf6683916c09265c818439bf5e1070f4e9538` |
| multifile_cli-rep2.jsonl | `cf66456890e386bd46d9e7facc86c3f5dfdbe65ce30d388018c62427d7013e3c` |
| multiturn_stats-rep1.jsonl | `b5b0fc402294b5f38c36da3cf26835b2f532bfaa46fa9a37cac1dfae83d7fd5d` |
| multiturn_stats-rep2.jsonl | `e09f1c861153f678941ccd48b504a0ac1e6abee8bc60b29d88a86d1fe688beda` |
| offbyone-rep1.jsonl | `1384b9c1cd7b388c43133aa749e3d8522fecd329545fef4109baa8fd81dc351a` |
| offbyone-rep2.jsonl | `0f2f4b1092b318784aa0f677824fccb56df7f9ebf3951de631c2dcafa6bf369f` |
| smallrung_toml-rep1.jsonl | `2e4cfce4942e56ae5b77def5a632ec7df254e98492f544bf53cd6d7dacf16924` |
| smallrung_toml-rep2.jsonl | `b8eba3417a39f72f42f08a5c4af5274084a492d4a94edd531bd9494c3bd52d28` |

**Run f9c89df**

| File | SHA-256 |
|---|---|
| add_function-rep1.jsonl | `f58af29e2d8add038326ba20dc3cad7df903ea57981e81a91d237d6f344f7320` |
| add_function-rep2.jsonl | `bbdc4e1299920ba4ce62a02013c7addd3a1fcbb44571704c922ba8290ffb17fe` |
| aoc_course-rep1.jsonl | `8c787445232e34d34db23831e2476f46512796efbb3770484268fb77f0ad2366` |
| aoc_course-rep2.jsonl | `f8d0fc90932ece4c95fc541332d74615b3d9d610130d623b669535e72d353ec5` |
| aoc_shoal-rep1.jsonl | `5534d77baa1a1bbc0c064cbe1ecb090e55643090d43c7764fc7fea418b49f6e5` |
| aoc_shoal-rep2.jsonl | `f1eff7204569eb340b82512411b158fd408d40a37f25272a5330d712f40b9611` |
| aoc_slope-rep1.jsonl | `cfaf86677ec4044cf3d70a7b5c5de93e7ee7d148911805de5778b6ff67f32348` |
| aoc_slope-rep2.jsonl | `f86c6f04e51c5a28af2dd3a61205df734154cc0a40782c7874ee650a6eeffc2b` |
| aoc_sonar-rep1.jsonl | `2e00d6b222244b99488779a1a4e50bb97f0894c0678a515769de24336009f8e4` |
| aoc_sonar-rep2.jsonl | `8779ce37a98a894ad0b899f942add1bd6667abf292ad2a261d43cf02fe9e20ee` |
| ask_bug-rep1.jsonl | `729a378eb0191e7d660843f6b66b9460efdc2728d4cb450e8e390bd016292bc3` |
| ask_bug-rep2.jsonl | `099de8b0c4773806f33bf6e9b9442944f4e4384b76b7bf14b4d7013cd9cf123e` |
| ask_explain-rep1.jsonl | `cd9264bd18ff4b58f9557001bbff092caac6e50a7101cc9494eda4c87c2dc982` |
| ask_explain-rep2.jsonl | `c3d2bce787f46a9f8eaf3c45b374f06fbc163efceaee2ecd17696607e8fe93a8` |
| bugfind_tiebreak-rep1.jsonl | `c33b868dcdd25f1241f08c8ff1e216abdb18889a42b67f9b1820724454b44089` |
| bugfind_tiebreak-rep2.jsonl | `039e3faa638f01a70da763c81cb81e61bc317f56d78483efe31a1729313384f6` |
| flask_pause-rep1.jsonl | `d342ef75b9dd52fd8caa90914302b2175813352e3dc95abe14d35e1884d39549` |
| flask_pause-rep2.jsonl | `d9985ac135bd7d2ee007db1fafd35d3499890b75b87d083f9742e315414e2a11` |
| go_offbyone-rep1.jsonl | `0f485c4d5239b6c137ae9ceca7a7ddb4ecdf1e3b8bb38f3ea86a314b1934c2e7` |
| go_offbyone-rep2.jsonl | `b442dee427383086fdf3dde76f1236991fa0306b5f9d07c7133039be875f3167` |
| multifile_cli-rep1.jsonl | `b9fda708709938ade26089a9aed7380d67f0a5bae74aa2892ea2921c5aeefb99` |
| multifile_cli-rep2.jsonl | `49f868a63462847905963f11fcd02c7059195aa6e73a1a7218718d6349005035` |
| multiturn_stats-rep1.jsonl | `b0e0290818012bf1bab8bcf649181d30d03a5abb24b2905f1e1ed09530751203` |
| multiturn_stats-rep2.jsonl | `5ab3395a41b5db086f6b65d1e6bcbd122aef982ed4e478b7e9a6781ae1404fa7` |
| offbyone-rep1.jsonl | `acd90a0d725b6ee40ae200948dc158a3fa836edbffaad1e0675ba8e4d0df5542` |
| offbyone-rep2.jsonl | `b761523e3620c4d0e5dc169234857e0ce774d1622360bb9772fae75f687fc3c5` |
| smallrung_toml-rep1.jsonl | `fc95c287c3fc0c19e3ab710f06bc402ed002f1709902629236318fbfc8a21a56` |
| smallrung_toml-rep2.jsonl | `223cc4e6cdecfb9800b2ee1abe7840221bce8f00be21857b04748755cc074bfd` |
