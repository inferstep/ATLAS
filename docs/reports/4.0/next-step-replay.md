# Next-step hints in calibration sessions

**Evaluation class:** [Class 1, internal development benchmark](../README.md#evaluation-classes). This result is not a comparison result and supports no external performance claim.

Date 2026-12-04. Issue #1093. Part 8, section 8.8, row 0.5.
The development server used its central processing unit (CPU) only. Graphics processing unit (GPU) hours were 0.

The table predicted 150 of 222 hints correctly (67.57%). It gave a hint on 222 of 787 steps (28.21%).
**The entry rule does not hold.** The hint does not qualify for a live comparison.

## Data

The folder `~/phase0-gf258/calibration` on the development server contains 60 arm A runs with 918 work requests.
Each of the 60 files under `requests/` gives one session. A step is a client tool call with a recorded result.
Repeated copies of a tool result in later requests count once. Four withheld calls never reached the client.
The repository omits the records because the development split is private.

## Decision and measurement

Part 3b, section 3b.7 requires at least 70% correct hints and a hint on at least 40% of the steps.

| Step kind | Steps |
|---|---:|
| Run | 348 |
| Change | 218 |
| Look | 216 |
| Web | 0 |
| Other | 5 |
| Total | 787 |

| Measure | Result |
|---|---:|
| Sessions | 60 |
| Steps with hints | 222 of 787 (28.21%) |
| Correct hints | 150 of 222 (67.57%) |
| Correct baseline answers, across all steps | 309 of 787 (39.26%) |
| Correct baseline answers, when a prior step exists | 309 of 728 (42.45%) |

## Replay method

Research note 10, section 8 defines the method. The script fixed the method before the run. This was the only round.
Each session starts with an empty table. The table predicts before it learns the current step.
Shell commands count as runs. Edits and writes count as changes. Reads and searches count as looks.

The full state records the previous two steps, their failure marks, and whether a change call followed the last run.
The P0-1 success parser supplies each failure mark. A new user row shifts the history by one position.
A change call sets the change flag, including a failed change. A run clears it.

The table tries the full state, then the last step alone, then all prior steps in the session.
It takes the first level with two or more examples. A tie favors the kind observed first at that level.
It gives a hint if the leading kind has at least 70% of the examples.
The baseline always selects the most frequent kind so far in the same session. It has no answer on the first step.

## Limits

These are benchmark sessions. They can test the frozen method, but cannot train a table for another session.
Part 3b, section 3b.7 also proposes a table initialized from other sessions and weights derived from outcomes.
Both need training sessions outside the benchmark. The stored sessions of the owner's personal model are no longer on the agent host or the development server.
This replay did not run either method. It measures the next observed action. It gives no evidence about the effect of showing a hint.

## How to run it again

Run these commands from the repository on the development server.

```sh
python3 scripts/research/next_step_replay.py --self-check
python3 scripts/research/next_step_replay.py ~/phase0-gf258/calibration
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
