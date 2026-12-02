# Merged pull requests and linked issues, December 2, 2026

The audit covered all 756 merges through **2026-12-02 17:12:00 UTC**, including the cutoff second.
164 merges referenced at least one verified ATLAS issue. The other 592 had no verified issue reference.
The tables below identify 250 references to 126 distinct issues.

Three issues closed as completed during this review. GitHub shows 69 completed, 54 open, two not planned and one duplicate.
The 54 open issues include one that the audit briefly closed and then reopened under the release hold.

| Target branch | Merged | With a verified issue link | Without one |
|---|---:|---:|---:|
| `dev` | 725 | 154 | 571 |
| `main` | 30 | 10 | 20 |
| `hotfix/3.1.7` | 1 | 0 | 1 |
| **Total** | **756** | **164** | **592** |

A verified link means the pull request referred to that particular ATLAS issue. It can describe a dependency, a partial change, or an outstanding limitation.
Only the issue's requirements and later maintainer decisions determine completion. The second column in each issue table lists referencing merges. The last column can cite additional evidence.

## Issues closed during the review

The maintainer checked the live state before each closure and read the issue again afterward.
Each comment below appears on the issue, and GitHub records all three as completed.

| Issue | Referencing merges | Completion evidence and issue comment |
|---|---|---|
| [#351](https://github.com/inferstep/ATLAS/issues/351) | [#437](https://github.com/inferstep/ATLAS/pull/437), [#446](https://github.com/inferstep/ATLAS/pull/446), [#447](https://github.com/inferstep/ATLAS/pull/447), [#451](https://github.com/inferstep/ATLAS/pull/451), [#455](https://github.com/inferstep/ATLAS/pull/455) | The default-branch schedule runs the same command that fails when a required check disappears or goes green. [scheduled run](https://github.com/inferstep/ATLAS/actions/runs/46417460216) [closure comment](https://github.com/inferstep/ATLAS/issues/351#issuecomment-7353338229) |
| [#1088](https://github.com/inferstep/ATLAS/issues/1088) | [#1117](https://github.com/inferstep/ATLAS/pull/1117) | The reviewed command records requests, grades workspace copies, limits calls and tokens, and distinguishes grader errors. The good and bad controls separated in the reported run. [grader controls](https://github.com/inferstep/ATLAS/blob/29512c1011533c359c0d87a27f0571732e80cc21/tests/e2e/test_eval_driver.py) [closure comment](https://github.com/inferstep/ATLAS/issues/1088#issuecomment-7353348072) |
| [#1100](https://github.com/inferstep/ATLAS/issues/1100) | [#1233](https://github.com/inferstep/ATLAS/pull/1233) | The merged detector record contains the written result. The maintainer recorded the replacement for the missing original streams. [result](https://github.com/inferstep/ATLAS/blob/ae95a1d83cfd5f7a2470e221fc95636df7025910/docs/reports/4.0/loop-text-check-replay.md) and [dataset decision](https://github.com/inferstep/ATLAS/issues/1100#issuecomment-7326172476) [closure comment](https://github.com/inferstep/ATLAS/issues/1100#issuecomment-7353357633) |

## Issues still open

The owner paused release 3.2.0 and its milestone. A hold in the table applies even when the linked engineering work is complete.
The owner also stopped work on proxy pull requests 1069 and 1046 and on step 2 of issue 982.
The canary remained a draft with 30 failing checks at handoff. [Milestone](https://github.com/inferstep/ATLAS/milestone/2), [#1069](https://github.com/inferstep/ATLAS/pull/1069), [#1046](https://github.com/inferstep/ATLAS/pull/1046), [#982](https://github.com/inferstep/ATLAS/issues/982), [canary](https://github.com/inferstep/ATLAS/pull/357).

| Issue | Referencing merges | Outstanding work or hold |
|---|---|---|
| [#35](https://github.com/inferstep/ATLAS/issues/35) | [#145](https://github.com/inferstep/ATLAS/pull/145), [#153](https://github.com/inferstep/ATLAS/pull/153), [#343](https://github.com/inferstep/ATLAS/pull/343), [#454](https://github.com/inferstep/ATLAS/pull/454), [#479](https://github.com/inferstep/ATLAS/pull/479), [#485](https://github.com/inferstep/ATLAS/pull/485), [#501](https://github.com/inferstep/ATLAS/pull/501), [#504](https://github.com/inferstep/ATLAS/pull/504), [#531](https://github.com/inferstep/ATLAS/pull/531), [#534](https://github.com/inferstep/ATLAS/pull/534), [#545](https://github.com/inferstep/ATLAS/pull/545), [#550](https://github.com/inferstep/ATLAS/pull/550), [#700](https://github.com/inferstep/ATLAS/pull/700) | Stage 6 still needs the rest of the live PyCharm acceptance run. The proxy failure blocks it. [maintainer update](https://github.com/inferstep/ATLAS/issues/35#issuecomment-6785902367) |
| [#115](https://github.com/inferstep/ATLAS/issues/115) | [#673](https://github.com/inferstep/ATLAS/pull/673) | The Vulkan build covers part of ARM64. The CUDA variant, small service images, and device validation remain. [reason](https://github.com/inferstep/ATLAS/issues/115#issuecomment-4870413810) |
| [#148](https://github.com/inferstep/ATLAS/issues/148) | [#345](https://github.com/inferstep/ATLAS/pull/345), [#645](https://github.com/inferstep/ATLAS/pull/645), [#646](https://github.com/inferstep/ATLAS/pull/646), [#673](https://github.com/inferstep/ATLAS/pull/673) | The maintainer kept this issue for a second planning experiment. The comparison using the revised planner remains due. |
| [#163](https://github.com/inferstep/ATLAS/issues/163) | [#700](https://github.com/inferstep/ATLAS/pull/700), [#1075](https://github.com/inferstep/ATLAS/pull/1075) | The single-file execution route still fails for compiled Go, C, C++ and Rust programs. [measured results](https://github.com/inferstep/ATLAS/issues/163#issuecomment-6536577273) |
| [#191](https://github.com/inferstep/ATLAS/issues/191) | [#438](https://github.com/inferstep/ATLAS/pull/438), [#450](https://github.com/inferstep/ATLAS/pull/450), [#544](https://github.com/inferstep/ATLAS/pull/544), [#650](https://github.com/inferstep/ATLAS/pull/650) | All child issues must close. The translation refresh is still open. [#546](https://github.com/inferstep/ATLAS/issues/546) |
| [#202](https://github.com/inferstep/ATLAS/issues/202) | [#1044](https://github.com/inferstep/ATLAS/pull/1044), [#1245](https://github.com/inferstep/ATLAS/pull/1245), [#1247](https://github.com/inferstep/ATLAS/pull/1247), [#1250](https://github.com/inferstep/ATLAS/pull/1250) | Record the public Scorecard result after 3.2.0 reaches main. The earlier development score cannot satisfy that requirement. [measurements](https://github.com/inferstep/ATLAS/issues/202#issuecomment-7336655084) |
| [#211](https://github.com/inferstep/ATLAS/issues/211) | [#1039](https://github.com/inferstep/ATLAS/pull/1039) | 3.2.0 hold. The guide describes rollback. The real upgrade and rollback need results with cached and missing images, then on the 3.2.0 candidate. |
| [#212](https://github.com/inferstep/ATLAS/issues/212) | [#699](https://github.com/inferstep/ATLAS/pull/699) | 3.2.0 hold. A VS Code task must complete with the service token. Record any unauthorized responses and test rejection without a token. |
| [#235](https://github.com/inferstep/ATLAS/issues/235) | [#534](https://github.com/inferstep/ATLAS/pull/534) | The extension sends the contract. A live run from VS Code still needs to show V3 candidates. |
| [#252](https://github.com/inferstep/ATLAS/issues/252) | [#1036](https://github.com/inferstep/ATLAS/pull/1036) | 3.2.0 hold. Verify the signed image list and its signature on the 3.2.0 candidate and release. The maintainer accepted one list for all images. [reason](https://github.com/inferstep/ATLAS/issues/252#issuecomment-5876903737) |
| [#261](https://github.com/inferstep/ATLAS/issues/261) | [#1233](https://github.com/inferstep/ATLAS/pull/1233) | The replay measured detection. The cause of loops in long tool calls still needs a controlled test. [reason](https://github.com/inferstep/ATLAS/issues/261#issuecomment-7326177157) |
| [#262](https://github.com/inferstep/ATLAS/issues/262) | [#1039](https://github.com/inferstep/ATLAS/pull/1039), [#1042](https://github.com/inferstep/ATLAS/pull/1042), [#1045](https://github.com/inferstep/ATLAS/pull/1045), [#1047](https://github.com/inferstep/ATLAS/pull/1047), [#1058](https://github.com/inferstep/ATLAS/pull/1058), [#1061](https://github.com/inferstep/ATLAS/pull/1061), [#1071](https://github.com/inferstep/ATLAS/pull/1071), [#1112](https://github.com/inferstep/ATLAS/pull/1112), [#1113](https://github.com/inferstep/ATLAS/pull/1113), [#1126](https://github.com/inferstep/ATLAS/pull/1126), [#1216](https://github.com/inferstep/ATLAS/pull/1216), [#1252](https://github.com/inferstep/ATLAS/pull/1252), [#1254](https://github.com/inferstep/ATLAS/pull/1254) | The parent still has open complexity, package and verification work. [#976](https://github.com/inferstep/ATLAS/issues/976) and [#982](https://github.com/inferstep/ATLAS/issues/982) |
| [#265](https://github.com/inferstep/ATLAS/issues/265) | [#1121](https://github.com/inferstep/ATLAS/pull/1121) | The events package is one part. The requested split of the agent loop, tools, checks and server remains incomplete. |
| [#266](https://github.com/inferstep/ATLAS/issues/266) | [#1056](https://github.com/inferstep/ATLAS/pull/1056) | The shared context still needs division by concern. The issue also requires proof of unchanged behavior after each split. |
| [#281](https://github.com/inferstep/ATLAS/issues/281) | [#294](https://github.com/inferstep/ATLAS/pull/294), [#700](https://github.com/inferstep/ATLAS/pull/700) | The install, development server and evaluation stacks need matching lens file hashes and a labeled test of scoring on the install. |
| [#312](https://github.com/inferstep/ATLAS/issues/312) | [#356](https://github.com/inferstep/ATLAS/pull/356), [#380](https://github.com/inferstep/ATLAS/pull/380), [#469](https://github.com/inferstep/ATLAS/pull/469) | 3.2.0 hold. Normal, malformed, cut-off and looping cases exist. The workflow covers main and dev. A proxy hotfix had no replay check. [#614](https://github.com/inferstep/ATLAS/pull/614) |
| [#313](https://github.com/inferstep/ATLAS/issues/313) | [#420](https://github.com/inferstep/ATLAS/pull/420), [#1061](https://github.com/inferstep/ATLAS/pull/1061) | 3.2.0 hold. The size and risk labels landed. The merge excluded the repository setting that limits open pull requests for contributors without write access. |
| [#314](https://github.com/inferstep/ATLAS/issues/314) | [#383](https://github.com/inferstep/ATLAS/pull/383), [#397](https://github.com/inferstep/ATLAS/pull/397), [#417](https://github.com/inferstep/ATLAS/pull/417), [#444](https://github.com/inferstep/ATLAS/pull/444), [#449](https://github.com/inferstep/ATLAS/pull/449), [#1127](https://github.com/inferstep/ATLAS/pull/1127), [#1234](https://github.com/inferstep/ATLAS/pull/1234) | 3.2.0 hold. The December 2 nightly status reports 36 tests and a trend result. Reconciliation with all seven original suites and their collection counts remains due. [nightly status](https://api.github.com/repos/inferstep/ATLAS/commits/1980dbc36ad00e039aa82ab2b985bf91264ec4bf/status) |
| [#315](https://github.com/inferstep/ATLAS/issues/315) | [#437](https://github.com/inferstep/ATLAS/pull/437), [#451](https://github.com/inferstep/ATLAS/pull/451), [#455](https://github.com/inferstep/ATLAS/pull/455), [#1062](https://github.com/inferstep/ATLAS/pull/1062) | 3.2.0 hold. The November 30 cleanup failed. A successful weekly update and a recorded review of rule bypasses remain due. [weekly run](https://github.com/inferstep/ATLAS/actions/runs/46429771089) |
| [#316](https://github.com/inferstep/ATLAS/issues/316) | [#381](https://github.com/inferstep/ATLAS/pull/381), [#391](https://github.com/inferstep/ATLAS/pull/391), [#404](https://github.com/inferstep/ATLAS/pull/404) | 3.2.0 hold. The counts and decisions are complete. The owner holds this milestone open. The audit corrected its initial closure. [#503](https://github.com/inferstep/ATLAS/pull/503) and [hold correction](https://github.com/inferstep/ATLAS/issues/316#issuecomment-7353357364) |
| [#323](https://github.com/inferstep/ATLAS/issues/323) | [#432](https://github.com/inferstep/ATLAS/pull/432), [#443](https://github.com/inferstep/ATLAS/pull/443), [#449](https://github.com/inferstep/ATLAS/pull/449), [#456](https://github.com/inferstep/ATLAS/pull/456) | 3.2.0 hold. Conditional refusal text can use a replay alone. The change to V3 prompt labels also lacked a real smoke result. The broad issue remains held. |
| [#361](https://github.com/inferstep/ATLAS/issues/361) | [#475](https://github.com/inferstep/ATLAS/pull/475), [#1035](https://github.com/inferstep/ATLAS/pull/1035) | 3.2.0 hold. The release guide describes the safety steps. A released image still needs a successful attestation verification. [latest release](https://github.com/inferstep/ATLAS/releases/tag/v3.1.7) |
| [#365](https://github.com/inferstep/ATLAS/issues/365) | [#680](https://github.com/inferstep/ATLAS/pull/680) | 3.2.0 hold. The regular-file checks landed. The other requirement limits how long a stuck file operation can delay shutdown. [two-part scope](https://github.com/inferstep/ATLAS/issues/365#issuecomment-6454622858) |
| [#442](https://github.com/inferstep/ATLAS/issues/442) | [#727](https://github.com/inferstep/ATLAS/pull/727) | Keep the pinned contributor instructions available. The first link now points to the moved guide. [current guide](https://github.com/inferstep/ATLAS/blob/ae95a1d83cfd5f7a2470e221fc95636df7025910/.github/CONTRIBUTING.md#when-a-check-is-red) |
| [#445](https://github.com/inferstep/ATLAS/issues/445) | [#1062](https://github.com/inferstep/ATLAS/pull/1062) | The weekly job updates this standing issue. Closing it stops the updates. The last scheduled run failed. [weekly run](https://github.com/inferstep/ATLAS/actions/runs/46429771089) |
| [#517](https://github.com/inferstep/ATLAS/issues/517) | [#518](https://github.com/inferstep/ATLAS/pull/518), [#825](https://github.com/inferstep/ATLAS/pull/825), [#831](https://github.com/inferstep/ATLAS/pull/831), [#832](https://github.com/inferstep/ATLAS/pull/832), [#834](https://github.com/inferstep/ATLAS/pull/834), [#837](https://github.com/inferstep/ATLAS/pull/837) | The scan still lists fixable critical findings in released 3.1.7 images. The development image updates cover only part of the list. [release scan](https://github.com/inferstep/ATLAS/actions/runs/41626302373) |
| [#679](https://github.com/inferstep/ATLAS/issues/679) | [#680](https://github.com/inferstep/ATLAS/pull/680) | Later session readers still need the regular-file check or a documented exception, plus a time-bounded test for each reader. |
| [#697](https://github.com/inferstep/ATLAS/issues/697) | [#699](https://github.com/inferstep/ATLAS/pull/699), [#700](https://github.com/inferstep/ATLAS/pull/700) | 3.2.0 hold. The K3s installation still needs token mounts, authenticated calls from each service and a test of rejection without a token. |
| [#976](https://github.com/inferstep/ATLAS/issues/976) | [#1042](https://github.com/inferstep/ATLAS/pull/1042), [#1047](https://github.com/inferstep/ATLAS/pull/1047), [#1063](https://github.com/inferstep/ATLAS/pull/1063), [#1071](https://github.com/inferstep/ATLAS/pull/1071), [#1109](https://github.com/inferstep/ATLAS/pull/1109), [#1114](https://github.com/inferstep/ATLAS/pull/1114), [#1116](https://github.com/inferstep/ATLAS/pull/1116) | Product functions still exceed complexity 15. The baseline lists the agent loop among them. [size and complexity exceptions](https://github.com/inferstep/ATLAS/blob/ae95a1d83cfd5f7a2470e221fc95636df7025910/.github/code-health-baseline.json) |
| [#977](https://github.com/inferstep/ATLAS/issues/977) | [#1045](https://github.com/inferstep/ATLAS/pull/1045), [#1067](https://github.com/inferstep/ATLAS/pull/1067), [#1109](https://github.com/inferstep/ATLAS/pull/1109) | Test functions still exceed complexity 15. A documented exception for a uniform Go test table covers only that form. [size and complexity exceptions](https://github.com/inferstep/ATLAS/blob/ae95a1d83cfd5f7a2470e221fc95636df7025910/.github/code-health-baseline.json) |
| [#978](https://github.com/inferstep/ATLAS/issues/978) | [#1128](https://github.com/inferstep/ATLAS/pull/1128) | The explanation of one complexity rule leaves other Sonar findings without a fix or an accepted reason. |
| [#979](https://github.com/inferstep/ATLAS/issues/979) | [#1058](https://github.com/inferstep/ATLAS/pull/1058) | CodeQL still reports open findings on dev, including the unused import and path finding. [alert 1426](https://github.com/inferstep/ATLAS/security/code-scanning/1426) and [alert 1425](https://github.com/inferstep/ATLAS/security/code-scanning/1425) |
| [#981](https://github.com/inferstep/ATLAS/issues/981) | [#1112](https://github.com/inferstep/ATLAS/pull/1112), [#1237](https://github.com/inferstep/ATLAS/pull/1237), [#1252](https://github.com/inferstep/ATLAS/pull/1252), [#1254](https://github.com/inferstep/ATLAS/pull/1254) | The file checks landed. Kotlin still needs function checks. The bootstrap changes address individual exceptions. |
| [#982](https://github.com/inferstep/ATLAS/issues/982) | [#1056](https://github.com/inferstep/ATLAS/pull/1056), [#1119](https://github.com/inferstep/ATLAS/pull/1119) | Step 1 moved the proxy. The owner stopped step 2, which separates its shared state. [#1096](https://github.com/inferstep/ATLAS/issues/1096) |
| [#1086](https://github.com/inferstep/ATLAS/issues/1086) | [#1117](https://github.com/inferstep/ATLAS/pull/1117), [#1125](https://github.com/inferstep/ATLAS/pull/1125) | The hypothesis test still needs the development tasks, three-arm experiment and written Gate G0 decision. |
| [#1087](https://github.com/inferstep/ATLAS/issues/1087) | [#1105](https://github.com/inferstep/ATLAS/pull/1105), [#1106](https://github.com/inferstep/ATLAS/pull/1106), [#1108](https://github.com/inferstep/ATLAS/pull/1108), [#1121](https://github.com/inferstep/ATLAS/pull/1121), [#1233](https://github.com/inferstep/ATLAS/pull/1233) | Gate G1 still needs the paper check, the engine revision decision, cleared exceptions and the first architecture comment period. |
| [#1090](https://github.com/inferstep/ATLAS/issues/1090) | [#1125](https://github.com/inferstep/ATLAS/pull/1125) | The specification exists. The 24 tasks need passing reference solutions and a bare-engine pass rate between 20% and 60%. |
| [#1091](https://github.com/inferstep/ATLAS/issues/1091) | [#1117](https://github.com/inferstep/ATLAS/pull/1117) | The harness tested a scripted endpoint. The throwaway three-arm endpoint still needs its P0-5 acceptance result. |
| [#1099](https://github.com/inferstep/ATLAS/issues/1099) | [#1108](https://github.com/inferstep/ATLAS/pull/1108) | The stock image passed six engine checks. The separate E-1 experiment still needs a written revision decision. [#1232](https://github.com/inferstep/ATLAS/pull/1232) and [conformance results](https://github.com/inferstep/ATLAS/blob/ae95a1d83cfd5f7a2470e221fc95636df7025910/docs/reports/4.0/engine-conformance.md) |
| [#1101](https://github.com/inferstep/ATLAS/issues/1101) | [#1109](https://github.com/inferstep/ATLAS/pull/1109), [#1114](https://github.com/inferstep/ATLAS/pull/1114) | The kept code still has size or complexity exceptions. Two partial refactors do not clear the list. [size and complexity exceptions](https://github.com/inferstep/ATLAS/blob/ae95a1d83cfd5f7a2470e221fc95636df7025910/.github/code-health-baseline.json) |
| [#1102](https://github.com/inferstep/ATLAS/issues/1102) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | The diagram and 12 comment requests exist. The decision files, completed comment periods and acceptance after Gate G0 remain due. |
| [#1103](https://github.com/inferstep/ATLAS/issues/1103) | [#1125](https://github.com/inferstep/ATLAS/pull/1125) | An independent author must freeze and hash the confirmation set after an eligible Gate G0 result and before Gate G3. |
| [#1104](https://github.com/inferstep/ATLAS/issues/1104) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | The comment period runs through December 7. Acceptance also requires the Gate G0 decision. |
| [#1221](https://github.com/inferstep/ATLAS/issues/1221) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0014 has a comment period through December 8. Acceptance still requires the documented gate result. |
| [#1222](https://github.com/inferstep/ATLAS/issues/1222) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0015 has a comment period through December 8. Acceptance still requires the documented gate result. |
| [#1223](https://github.com/inferstep/ATLAS/issues/1223) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0016 has a comment period through December 8. Acceptance still requires the documented gate result. |
| [#1224](https://github.com/inferstep/ATLAS/issues/1224) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0017 has a comment period through December 8. Acceptance still requires the documented gate result. |
| [#1225](https://github.com/inferstep/ATLAS/issues/1225) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0018 has a comment period through December 8. Acceptance still requires the documented gate result. The verifier also needs a written result from experiment 2.14. |
| [#1226](https://github.com/inferstep/ATLAS/issues/1226) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0019 has a comment period through December 8. Acceptance still requires the documented gate result. |
| [#1227](https://github.com/inferstep/ATLAS/issues/1227) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0020 has a comment period through December 8. Acceptance still requires the documented gate result. |
| [#1228](https://github.com/inferstep/ATLAS/issues/1228) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0021 has a comment period through December 8. Acceptance still requires the documented gate result. |
| [#1229](https://github.com/inferstep/ATLAS/issues/1229) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0022 has a comment period through December 8. Acceptance still requires the documented gate result. |
| [#1230](https://github.com/inferstep/ATLAS/issues/1230) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0023 has a comment period through December 8. Acceptance still requires the documented gate result. |
| [#1231](https://github.com/inferstep/ATLAS/issues/1231) | [#1235](https://github.com/inferstep/ATLAS/pull/1235) | Decision 0024 has a comment period through December 8. Acceptance still requires the documented gate result. |

## Existing closures

The closure links point to the live issue timeline. Where an issue already had a closure comment, the table links it.
GitHub's administrative closure reason and evidence of technical completion can differ.

| Issue | Referencing merges | GitHub reason and record | Finding |
|---|---|---|---|
| [#12](https://github.com/inferstep/ATLAS/issues/12) | [#13](https://github.com/inferstep/ATLAS/pull/13) | completed · [closure](https://github.com/inferstep/ATLAS/issues/12#event-24214447820), [comment](https://github.com/inferstep/ATLAS/issues/12#issuecomment-4190369762) | The staging fix used the supported image inspection command. The maintainer recorded it before the equivalent pull request merged. |
| [#21](https://github.com/inferstep/ATLAS/issues/21) | [#41](https://github.com/inferstep/ATLAS/pull/41) | completed · [closure](https://github.com/inferstep/ATLAS/issues/21#event-24683454710) | The benchmark runner uses the correct lens port. |
| [#22](https://github.com/inferstep/ATLAS/issues/22) | [#110](https://github.com/inferstep/ATLAS/pull/110) | completed · [closure](https://github.com/inferstep/ATLAS/issues/22#event-25117361361) | The benchmark runner no longer uses the Fox paths. |
| [#23](https://github.com/inferstep/ATLAS/issues/23) | [#42](https://github.com/inferstep/ATLAS/pull/42) | completed · [closure](https://github.com/inferstep/ATLAS/issues/23#event-24919582433) | The proxy forwarder and its local variables use model-neutral names. |
| [#26](https://github.com/inferstep/ATLAS/issues/26) | [#119](https://github.com/inferstep/ATLAS/pull/119), [#436](https://github.com/inferstep/ATLAS/pull/436), [#455](https://github.com/inferstep/ATLAS/pull/455), [#700](https://github.com/inferstep/ATLAS/pull/700) | completed · [closure](https://github.com/inferstep/ATLAS/issues/26#event-26870952924), [comment](https://github.com/inferstep/ATLAS/issues/26#issuecomment-4732769304) | The maintainer recorded the released AMD backend and documented hardware setup. |
| [#29](https://github.com/inferstep/ATLAS/issues/29) | [#136](https://github.com/inferstep/ATLAS/pull/136), [#140](https://github.com/inferstep/ATLAS/pull/140), [#141](https://github.com/inferstep/ATLAS/pull/141), [#700](https://github.com/inferstep/ATLAS/pull/700) | completed · [closure](https://github.com/inferstep/ATLAS/issues/29#event-27913643435), [comment](https://github.com/inferstep/ATLAS/issues/29#issuecomment-4959061496) | The Java and Kotlin changes both landed. Ruby and PHP were separate work. |
| [#30](https://github.com/inferstep/ATLAS/issues/30) | [#141](https://github.com/inferstep/ATLAS/pull/141), [#700](https://github.com/inferstep/ATLAS/pull/700) | completed · [closure](https://github.com/inferstep/ATLAS/issues/30#event-28019822950), [comment](https://github.com/inferstep/ATLAS/issues/30#issuecomment-4981512386) | The Ruby and PHP runners, language registration, smoke tests and documentation landed together. |
| [#32](https://github.com/inferstep/ATLAS/issues/32) | [#700](https://github.com/inferstep/ATLAS/pull/700), [#1055](https://github.com/inferstep/ATLAS/pull/1055) | completed · [closure](https://github.com/inferstep/ATLAS/issues/32#event-25871576349), [comment](https://github.com/inferstep/ATLAS/issues/32#issuecomment-4523212955) | The maintainer recorded the Apple Silicon installation test. Later documentation links describe that result. |
| [#39](https://github.com/inferstep/ATLAS/issues/39) | [#125](https://github.com/inferstep/ATLAS/pull/125), [#645](https://github.com/inferstep/ATLAS/pull/645), [#700](https://github.com/inferstep/ATLAS/pull/700) | completed · [closure](https://github.com/inferstep/ATLAS/issues/39#event-27499719839), [comment](https://github.com/inferstep/ATLAS/issues/39#issuecomment-4870410480) | The maintainer recorded the call graph and reachability implementation. The later documentation changes describe its history. |
| [#118](https://github.com/inferstep/ATLAS/issues/118) | [#564](https://github.com/inferstep/ATLAS/pull/564) | completed · [closure](https://github.com/inferstep/ATLAS/issues/118#event-25871585233), [comment](https://github.com/inferstep/ATLAS/issues/118#issuecomment-4523214927) | The maintainer recorded the fix for competing local and container proxies. The linked test covers that failure. |
| [#120](https://github.com/inferstep/ATLAS/issues/120) | [#124](https://github.com/inferstep/ATLAS/pull/124), [#645](https://github.com/inferstep/ATLAS/pull/645), [#646](https://github.com/inferstep/ATLAS/pull/646) | duplicate · [closure](https://github.com/inferstep/ATLAS/issues/120#event-31956890442), [comment](https://github.com/inferstep/ATLAS/issues/120#issuecomment-5861877479) | The maintainers removed the experiment after measurement and transferred the design to [#148](https://github.com/inferstep/ATLAS/issues/148). |
| [#204](https://github.com/inferstep/ATLAS/issues/204) | [#439](https://github.com/inferstep/ATLAS/pull/439) | completed · [closure](https://github.com/inferstep/ATLAS/issues/204#event-32919733021), [comment](https://github.com/inferstep/ATLAS/issues/204#issuecomment-6092053651) | The Japanese README and architecture guide identify the English revision they follow. |
| [#205](https://github.com/inferstep/ATLAS/issues/205) | [#700](https://github.com/inferstep/ATLAS/pull/700), [#1055](https://github.com/inferstep/ATLAS/pull/1055) | completed · [closure](https://github.com/inferstep/ATLAS/issues/205#event-35669190064), [comment](https://github.com/inferstep/ATLAS/issues/205#issuecomment-6764866059) | The Korean README and architecture guide were brought back into sync. |
| [#206](https://github.com/inferstep/ATLAS/issues/206) | [#246](https://github.com/inferstep/ATLAS/pull/246) | completed · [closure](https://github.com/inferstep/ATLAS/issues/206#event-32116545422), [comment](https://github.com/inferstep/ATLAS/issues/206#issuecomment-5899497370) | The Chinese README and architecture guide were brought back into sync. |
| [#222](https://github.com/inferstep/ATLAS/issues/222) | [#282](https://github.com/inferstep/ATLAS/pull/282) | completed · [closure](https://github.com/inferstep/ATLAS/issues/222#event-32182757396) | The recorded-session tests exercise interruption and retention of defects and partial summaries. |
| [#231](https://github.com/inferstep/ATLAS/issues/231) | [#290](https://github.com/inferstep/ATLAS/pull/290) | completed · [closure](https://github.com/inferstep/ATLAS/issues/231#event-32472577493) | The merge explains the neutral lens score in the code and documentation. |
| [#233](https://github.com/inferstep/ATLAS/issues/233) | [#288](https://github.com/inferstep/ATLAS/pull/288) | completed · [closure](https://github.com/inferstep/ATLAS/issues/233#event-32536503972) | The merge corrects the loss description in the training provenance and model-card text. |
| [#244](https://github.com/inferstep/ATLAS/issues/244) | [#154](https://github.com/inferstep/ATLAS/pull/154) | completed · [closure](https://github.com/inferstep/ATLAS/issues/244#event-32203666012) | The tested workspace endpoint is documented. The extension consults it before using the command-line fallback. |
| [#245](https://github.com/inferstep/ATLAS/issues/245) | [#1037](https://github.com/inferstep/ATLAS/pull/1037) | completed · [closure](https://github.com/inferstep/ATLAS/issues/245#event-37950156925), [comment](https://github.com/inferstep/ATLAS/issues/245#issuecomment-7343726360) | The test jobs use the Python version of the service they exercise. |
| [#253](https://github.com/inferstep/ATLAS/issues/253) | [#272](https://github.com/inferstep/ATLAS/pull/272), [#405](https://github.com/inferstep/ATLAS/pull/405), [#413](https://github.com/inferstep/ATLAS/pull/413), [#416](https://github.com/inferstep/ATLAS/pull/416), [#423](https://github.com/inferstep/ATLAS/pull/423) | completed · [closure](https://github.com/inferstep/ATLAS/issues/253#event-33158855788) | The merged parser and command-policy fuzz tests supply the fix. The later bot examples describe mistaken claim handling. |
| [#255](https://github.com/inferstep/ATLAS/issues/255) | [#289](https://github.com/inferstep/ATLAS/pull/289) | completed · [closure](https://github.com/inferstep/ATLAS/issues/255#event-32472575674) | The Japanese setup and troubleshooting guides record their English source revision. |
| [#256](https://github.com/inferstep/ATLAS/issues/256) | [#260](https://github.com/inferstep/ATLAS/pull/260) | completed · [closure](https://github.com/inferstep/ATLAS/issues/256#event-32077054770), [comment](https://github.com/inferstep/ATLAS/issues/256#issuecomment-5889919250) | The Korean setup and troubleshooting guides record their English source revision. |
| [#257](https://github.com/inferstep/ATLAS/issues/257) | [#287](https://github.com/inferstep/ATLAS/pull/287) | completed · [closure](https://github.com/inferstep/ATLAS/issues/257#event-32458339865) | The Chinese setup and troubleshooting guides record their English source revision. |
| [#259](https://github.com/inferstep/ATLAS/issues/259) | [#439](https://github.com/inferstep/ATLAS/pull/439) | completed · [closure](https://github.com/inferstep/ATLAS/issues/259#event-32102073778), [comment](https://github.com/inferstep/ATLAS/issues/259#issuecomment-5895674899) | The issue records measured results after the verification change. The linked translation describes the incident. |
| [#274](https://github.com/inferstep/ATLAS/issues/274) | [#276](https://github.com/inferstep/ATLAS/pull/276) | completed · [closure](https://github.com/inferstep/ATLAS/issues/274#event-32114384765), [comment](https://github.com/inferstep/ATLAS/issues/274#issuecomment-5898851049) | The driver resolves the suite path before invoking the grader. Its regression test uses a relative path. |
| [#277](https://github.com/inferstep/ATLAS/issues/277) | [#280](https://github.com/inferstep/ATLAS/pull/280) | completed · [closure](https://github.com/inferstep/ATLAS/issues/277#event-32122102387) | The scoring code removes a leading path component while preserving hidden-file names. The change includes path tests. |
| [#297](https://github.com/inferstep/ATLAS/issues/297) | [#295](https://github.com/inferstep/ATLAS/pull/295) | completed · [closure](https://github.com/inferstep/ATLAS/issues/297#event-32552025664) | The merge fixes indentation of structural method edits and includes regression cases. |
| [#317](https://github.com/inferstep/ATLAS/issues/317) | [#435](https://github.com/inferstep/ATLAS/pull/435) | completed · [closure](https://github.com/inferstep/ATLAS/issues/317#event-33023830095), [comment](https://github.com/inferstep/ATLAS/issues/317#issuecomment-6119011197) | The expanded Python lint rules cover scripts and detect swallowed exceptions. |
| [#318](https://github.com/inferstep/ATLAS/issues/318) | [#366](https://github.com/inferstep/ATLAS/pull/366) | completed · [closure](https://github.com/inferstep/ATLAS/issues/318#event-32649500341) | The extension lint job checks function size and complexity. |
| [#319](https://github.com/inferstep/ATLAS/issues/319) | [#342](https://github.com/inferstep/ATLAS/pull/342) | completed · [closure](https://github.com/inferstep/ATLAS/issues/319#event-32617960796) | ShellCheck checks all tracked shell scripts at warning level. The maintainer confirmed that 25 warnings were fixed. |
| [#320](https://github.com/inferstep/ATLAS/issues/320) | [#376](https://github.com/inferstep/ATLAS/pull/376) | completed · [closure](https://github.com/inferstep/ATLAS/issues/320#event-32649833732) | The change covered Dockerfile lint and the inference image scan. Later scan work added the ROCm image. [#1060](https://github.com/inferstep/ATLAS/pull/1060) |
| [#321](https://github.com/inferstep/ATLAS/issues/321) | [#377](https://github.com/inferstep/ATLAS/pull/377) | completed · [closure](https://github.com/inferstep/ATLAS/issues/321#event-32654043781) | Both workflow checks run in continuous integration. The merge records fixes and exceptions. |
| [#322](https://github.com/inferstep/ATLAS/issues/322) | [#350](https://github.com/inferstep/ATLAS/pull/350) | completed · [closure](https://github.com/inferstep/ATLAS/issues/322#event-32644044514), [comment](https://github.com/inferstep/ATLAS/issues/322#issuecomment-6027072062) | The maintainer recorded the planted failures and disabled-check detection. Pull request 357 is the standing test. |
| [#324](https://github.com/inferstep/ATLAS/issues/324) | [#418](https://github.com/inferstep/ATLAS/pull/418) | completed · [closure](https://github.com/inferstep/ATLAS/issues/324#event-32841085653), [comment](https://github.com/inferstep/ATLAS/issues/324#issuecomment-6073076941) | Dependency review enforces the license list. The issue form and maintainer instructions cover the cause field. |
| [#325](https://github.com/inferstep/ATLAS/issues/325) | [#341](https://github.com/inferstep/ATLAS/pull/341) | completed · [closure](https://github.com/inferstep/ATLAS/issues/325#event-32617968040) | The setup script and release guide describe the live branch rules. |
| [#326](https://github.com/inferstep/ATLAS/issues/326) | [#1063](https://github.com/inferstep/ATLAS/pull/1063) | completed · [closure](https://github.com/inferstep/ATLAS/issues/326#event-35669193511), [comment](https://github.com/inferstep/ATLAS/issues/326#issuecomment-6764866892) | The ordered table merged. All 75 replay tests passed before and after migration. The separate replay issue remains open. |
| [#331](https://github.com/inferstep/ATLAS/issues/331) | [#345](https://github.com/inferstep/ATLAS/pull/345) | completed · [closure](https://github.com/inferstep/ATLAS/issues/331#event-32634128403) | The maintainer reviewed the index and the disposition of documents. The contributor recorded both corrections. |
| [#333](https://github.com/inferstep/ATLAS/issues/333) | [#661](https://github.com/inferstep/ATLAS/pull/661) | completed · [closure](https://github.com/inferstep/ATLAS/issues/333#event-34509250589) | The service images install Python packages from hashed lockfiles. |
| [#334](https://github.com/inferstep/ATLAS/issues/334) | [#660](https://github.com/inferstep/ATLAS/pull/660), [#693](https://github.com/inferstep/ATLAS/pull/693) | completed · [closure](https://github.com/inferstep/ATLAS/issues/334#event-34531196977) | GitHub records completion. The NVIDIA test passed. The required Vulkan hardware result is missing. See the evidence gap below. |
| [#335](https://github.com/inferstep/ATLAS/issues/335) | [#407](https://github.com/inferstep/ATLAS/pull/407), [#516](https://github.com/inferstep/ATLAS/pull/516), [#1044](https://github.com/inferstep/ATLAS/pull/1044) | completed · [closure](https://github.com/inferstep/ATLAS/issues/335#event-37950160487), [comment](https://github.com/inferstep/ATLAS/issues/335#issuecomment-7343727413) | The remaining test installs use hashed locks. The merges also cover extension install scripts and the training extras decision. |
| [#336](https://github.com/inferstep/ATLAS/issues/336) | [#406](https://github.com/inferstep/ATLAS/pull/406), [#409](https://github.com/inferstep/ATLAS/pull/409), [#1237](https://github.com/inferstep/ATLAS/pull/1237), [#1242](https://github.com/inferstep/ATLAS/pull/1242), [#1246](https://github.com/inferstep/ATLAS/pull/1246), [#1248](https://github.com/inferstep/ATLAS/pull/1248) | completed · [closure](https://github.com/inferstep/ATLAS/issues/336#event-37950163923), [comment](https://github.com/inferstep/ATLAS/issues/336#issuecomment-7343728504) | The installer added download checks. Later corrections documented their scope and pinned the EPEL fallback. See the timing below. |
| [#337](https://github.com/inferstep/ATLAS/issues/337) | [#1074](https://github.com/inferstep/ATLAS/pull/1074) | completed · [closure](https://github.com/inferstep/ATLAS/issues/337#event-37950168647), [comment](https://github.com/inferstep/ATLAS/issues/337#issuecomment-7343729862) | The host-mode proxy resolves and retains the absolute shell path at startup. |
| [#349](https://github.com/inferstep/ATLAS/issues/349) | [#353](https://github.com/inferstep/ATLAS/pull/353) | completed · [closure](https://github.com/inferstep/ATLAS/issues/349#event-32643514958) | The proxy reports the actual reason when it cannot ask about deletion. |
| [#352](https://github.com/inferstep/ATLAS/issues/352) | [#354](https://github.com/inferstep/ATLAS/pull/354), [#413](https://github.com/inferstep/ATLAS/pull/413), [#423](https://github.com/inferstep/ATLAS/pull/423) | completed · [closure](https://github.com/inferstep/ATLAS/issues/352#event-32769983713), [comment](https://github.com/inferstep/ATLAS/issues/352#issuecomment-6056865830) | The fix reports the actual refusal before a deletion prompt. Later bot reports used this closure as an example. |
| [#358](https://github.com/inferstep/ATLAS/issues/358) | [#400](https://github.com/inferstep/ATLAS/pull/400) | completed · [closure](https://github.com/inferstep/ATLAS/issues/358#event-32892313344), [comment](https://github.com/inferstep/ATLAS/issues/358#issuecomment-6085047771) | The check runs regression tests against the base code and reports the outcome. |
| [#359](https://github.com/inferstep/ATLAS/issues/359) | [#386](https://github.com/inferstep/ATLAS/pull/386) | completed · [closure](https://github.com/inferstep/ATLAS/issues/359#event-32653765236) | The original merge verified all four upload flags on the pull request. A later merge verified receipt on dev. [#402](https://github.com/inferstep/ATLAS/pull/402) |
| [#360](https://github.com/inferstep/ATLAS/issues/360) | [#382](https://github.com/inferstep/ATLAS/pull/382) | completed · [closure](https://github.com/inferstep/ATLAS/issues/360#event-32654044034) | The two Go jobs cache builds and run the tests independently of the test result cache. |
| [#362](https://github.com/inferstep/ATLAS/issues/362) | [#421](https://github.com/inferstep/ATLAS/pull/421) | completed · [closure](https://github.com/inferstep/ATLAS/issues/362#event-32841088241), [comment](https://github.com/inferstep/ATLAS/issues/362#issuecomment-6073077559) | The gates guide records the review rules and explains the two-round review rule. |
| [#364](https://github.com/inferstep/ATLAS/issues/364) | [#462](https://github.com/inferstep/ATLAS/pull/462) | completed · [closure](https://github.com/inferstep/ATLAS/issues/364#event-33691674977), [comment](https://github.com/inferstep/ATLAS/issues/364#issuecomment-6278902713) | The proxy rejects an invalid sandbox subdirectory. The merge includes tests. |
| [#378](https://github.com/inferstep/ATLAS/issues/378) | [#387](https://github.com/inferstep/ATLAS/pull/387) | completed · [closure](https://github.com/inferstep/ATLAS/issues/378#event-32653324304) | The check reports a workflow awaiting approval as waiting. |
| [#379](https://github.com/inferstep/ATLAS/issues/379) | [#1075](https://github.com/inferstep/ATLAS/pull/1075) | completed · [closure](https://github.com/inferstep/ATLAS/issues/379#event-37950172185), [comment](https://github.com/inferstep/ATLAS/issues/379#issuecomment-7343731187) | The scan of the rebuilt sandbox found zero fixable high or critical findings in the installed Go and npm components. |
| [#384](https://github.com/inferstep/ATLAS/issues/384) | [#681](https://github.com/inferstep/ATLAS/pull/681) | completed · [closure](https://github.com/inferstep/ATLAS/issues/384#event-34852949694) | The sandbox checks process supervision at startup and reports when it is degraded. |
| [#385](https://github.com/inferstep/ATLAS/issues/385) | [#833](https://github.com/inferstep/ATLAS/pull/833) | completed · [closure](https://github.com/inferstep/ATLAS/issues/385#event-35020771383) | The setup and security guides document the missing container boundary for bare-metal installations. |
| [#388](https://github.com/inferstep/ATLAS/issues/388) | [#390](https://github.com/inferstep/ATLAS/pull/390) | completed · [closure](https://github.com/inferstep/ATLAS/issues/388#event-32656255070) | Checks that compare a change with its base use the current base revision. |
| [#395](https://github.com/inferstep/ATLAS/issues/395) | [#402](https://github.com/inferstep/ATLAS/pull/402), [#413](https://github.com/inferstep/ATLAS/pull/413), [#423](https://github.com/inferstep/ATLAS/pull/423) | completed · [closure](https://github.com/inferstep/ATLAS/issues/395#event-32769988403), [comment](https://github.com/inferstep/ATLAS/issues/395#issuecomment-6056866947) | The dev push reuses the merge queue results and publishes them. The merge verifies the resulting test counts. |
| [#398](https://github.com/inferstep/ATLAS/issues/398) | [#406](https://github.com/inferstep/ATLAS/pull/406), [#413](https://github.com/inferstep/ATLAS/pull/413), [#423](https://github.com/inferstep/ATLAS/pull/423) | completed · [closure](https://github.com/inferstep/ATLAS/issues/398#event-32731080711) | The installer retries a failed download before stopping. |
| [#401](https://github.com/inferstep/ATLAS/issues/401) | [#405](https://github.com/inferstep/ATLAS/pull/405), [#413](https://github.com/inferstep/ATLAS/pull/413), [#416](https://github.com/inferstep/ATLAS/pull/416), [#423](https://github.com/inferstep/ATLAS/pull/423) | completed · [closure](https://github.com/inferstep/ATLAS/issues/401#event-32769991781), [comment](https://github.com/inferstep/ATLAS/issues/401#issuecomment-6056867748) | The assignment clock uses the current assignment. The follow-up fixes interpretation of quoted closing lines. |
| [#408](https://github.com/inferstep/ATLAS/issues/408) | [#414](https://github.com/inferstep/ATLAS/pull/414) | completed · [closure](https://github.com/inferstep/ATLAS/issues/408#event-32769994867), [comment](https://github.com/inferstep/ATLAS/issues/408#issuecomment-6056868477) | The uninstaller lists the projects path before removing it and refuses an empty path. |
| [#411](https://github.com/inferstep/ATLAS/issues/411) | [#430](https://github.com/inferstep/ATLAS/pull/430) | completed · [closure](https://github.com/inferstep/ATLAS/issues/411#event-33491109291) | The installer and setup guide explain the privileges of Docker group membership. |
| [#426](https://github.com/inferstep/ATLAS/issues/426) | [#427](https://github.com/inferstep/ATLAS/pull/427) | completed · [closure](https://github.com/inferstep/ATLAS/issues/426#event-32841090934), [comment](https://github.com/inferstep/ATLAS/issues/426#issuecomment-6073078215) | The server build specifies the processor level and documents the resulting hardware requirement. |
| [#429](https://github.com/inferstep/ATLAS/issues/429) | [#433](https://github.com/inferstep/ATLAS/pull/433), [#434](https://github.com/inferstep/ATLAS/pull/434), [#444](https://github.com/inferstep/ATLAS/pull/444) | completed · [closure](https://github.com/inferstep/ATLAS/issues/429#event-32841092718), [comment](https://github.com/inferstep/ATLAS/issues/429#issuecomment-6073078629) | The sandbox reports timeout outcomes and the proxy distinguishes them from test failures. |
| [#980](https://github.com/inferstep/ATLAS/issues/980) | [#1047](https://github.com/inferstep/ATLAS/pull/1047), [#1115](https://github.com/inferstep/ATLAS/pull/1115) | completed · [closure](https://github.com/inferstep/ATLAS/issues/980#event-37865671499), [comment](https://github.com/inferstep/ATLAS/issues/980#issuecomment-7320998556) | Both files were split. The maintainer cited the pipeline merge and the sandbox merge in the same closure. |
| [#1085](https://github.com/inferstep/ATLAS/issues/1085) | [#1107](https://github.com/inferstep/ATLAS/pull/1107), [#1125](https://github.com/inferstep/ATLAS/pull/1125), [#1233](https://github.com/inferstep/ATLAS/pull/1233), [#1238](https://github.com/inferstep/ATLAS/pull/1238) | not planned · [closure](https://github.com/inferstep/ATLAS/issues/1085#event-37891837550), [comment](https://github.com/inferstep/ATLAS/issues/1085#issuecomment-7328519084) | The owner decided to keep the plan local. The later merge removed the published copy. |
| [#1089](https://github.com/inferstep/ATLAS/issues/1089) | [#1117](https://github.com/inferstep/ATLAS/pull/1117), [#1125](https://github.com/inferstep/ATLAS/pull/1125) | completed · [closure](https://github.com/inferstep/ATLAS/issues/1089#event-37950175617), [comment](https://github.com/inferstep/ATLAS/issues/1089#issuecomment-7343732436) | The task specification merged. The later removal of the plan folder changed its location. [published specification](https://github.com/inferstep/ATLAS/blob/ae95a1d83cfd5f7a2470e221fc95636df7025910/docs/project/task-specification-4.0.md) |
| [#1094](https://github.com/inferstep/ATLAS/issues/1094) | [#1105](https://github.com/inferstep/ATLAS/pull/1105) | completed · [closure](https://github.com/inferstep/ATLAS/issues/1094#event-37950178689), [comment](https://github.com/inferstep/ATLAS/issues/1094#issuecomment-7343733504) | The baseline of tests, timings and checks merged before the refactor. |
| [#1095](https://github.com/inferstep/ATLAS/issues/1095) | [#1106](https://github.com/inferstep/ATLAS/pull/1106) | completed · [closure](https://github.com/inferstep/ATLAS/issues/1095#event-37950182240), [comment](https://github.com/inferstep/ATLAS/issues/1095#issuecomment-7343734561) | The observe-only feasibility code and its call sites were removed. |
| [#1096](https://github.com/inferstep/ATLAS/issues/1096) | [#1119](https://github.com/inferstep/ATLAS/pull/1119) | completed · [closure](https://github.com/inferstep/ATLAS/issues/1096#event-37950186226), [comment](https://github.com/inferstep/ATLAS/issues/1096#issuecomment-7343735890) | The loop moved into one package. The protected proxy pull requests stayed open. |
| [#1097](https://github.com/inferstep/ATLAS/issues/1097) | [#1121](https://github.com/inferstep/ATLAS/pull/1121), [#1215](https://github.com/inferstep/ATLAS/pull/1215), [#1219](https://github.com/inferstep/ATLAS/pull/1219) | completed · [closure](https://github.com/inferstep/ATLAS/issues/1097#event-37950189684), [comment](https://github.com/inferstep/ATLAS/issues/1097#issuecomment-7343737099) | The events, staging contract and tier classifier moved. The events merge added the check that rejects imports of the loop package. |
| [#1213](https://github.com/inferstep/ATLAS/issues/1213) | [#1107](https://github.com/inferstep/ATLAS/pull/1107) | not planned · [closure](https://github.com/inferstep/ATLAS/issues/1213#event-37891843156), [comment](https://github.com/inferstep/ATLAS/issues/1213#issuecomment-7328520535) | The owner withdrew the repository roadmap update when the plan moved out of the repository. |

## Differences between closure and evidence

- **Issue 316.** This audit verified the completed counts, closed the issue, then found its 3.2.0 milestone. The maintainer reopened it and documented the hold. [Initial comment](https://github.com/inferstep/ATLAS/issues/316#issuecomment-7353329676), [correction](https://github.com/inferstep/ATLAS/issues/316#issuecomment-7353357364), [counts and decisions](https://github.com/inferstep/ATLAS/pull/503).
- **Issue 334.** GitHub shows completed. The maintainer demonstrated model loading and a completion on NVIDIA. The same comment excludes Vulkan. The later deployment change explicitly left the Vulkan device check for release. That acceptance result is still missing. [Issue](https://github.com/inferstep/ATLAS/issues/334), [hardware test](https://github.com/inferstep/ATLAS/pull/660#issuecomment-6483371232), [deployment change](https://github.com/inferstep/ATLAS/pull/693).
- **Issue 359.** The original merge verified receipt of the pull request's test results at Codecov. The issue closed before the required receipt on dev was documented. The later merge records 6,541 results on dev. [Closure](https://github.com/inferstep/ATLAS/issues/359#event-32653765236), [original verification](https://github.com/inferstep/ATLAS/pull/386), [later measurement](https://github.com/inferstep/ATLAS/pull/402).
- **Issue 336.** The closure comment cites the initial installer change. Two more merges had already corrected the changelog and supplied a pinned, verified fallback package. Read all three when assessing the installer. [Closure](https://github.com/inferstep/ATLAS/issues/336), [initial change](https://github.com/inferstep/ATLAS/pull/1242), [documentation](https://github.com/inferstep/ATLAS/pull/1246), [package verification](https://github.com/inferstep/ATLAS/pull/1248).
- **Issue 1085.** An earlier merge published the plan. The owner subsequently withdrew publication. The removal and the existing “not planned” comment explain the final state. The same decision applies to issue 1213. [Owner decision](https://github.com/inferstep/ATLAS/issues/1085#issuecomment-7328519084), [removal](https://github.com/inferstep/ATLAS/pull/1238), [roadmap update](https://github.com/inferstep/ATLAS/issues/1213#issuecomment-7328520535).

## Reproduce the review

Run these read-only GitHub queries in an empty directory with Bash, the GitHub CLI and jq.
The first query includes every target branch, without the search API's result limit.
The issue query includes closed issues, issue comments, cross-references, and closure events.
Each outer query follows every cursor. For a long child list, the second query reads it again from page one.
Use the full child list in place of its first page. Group child rows by their parent number.

```bash
set -eu
repo='repository(owner:"inferstep",name:"ATLAS")'
cursor='pageInfo { hasNextPage endCursor }'

pages() {
    gh api graphql --paginate -f query="$1" --jq '.data.repository | .[] | .nodes[]'
}

pages "query(\$endCursor:String){$repo{
  pullRequests(states:MERGED,first:50,after:\$endCursor,orderBy:{field:CREATED_AT,direction:ASC}){
    $cursor nodes{number baseRefName mergedAt title body mergeCommit{oid message}
      closingIssuesReferences(first:30){$cursor nodes{number repository{nameWithOwner}}}
      commits(first:30){$cursor nodes{commit{oid message}}}
    }
  }
}}" > pulls.jsonl
pages "query(\$endCursor:String){$repo{
  issues(first:50,after:\$endCursor,orderBy:{field:CREATED_AT,direction:ASC}){
    $cursor nodes{number title body state stateReason closedAt milestone{title}
      comments(first:30){$cursor nodes{url body}}
      timelineItems(first:30,itemTypes:[CROSS_REFERENCED_EVENT,CLOSED_EVENT,REOPENED_EVENT]){
        $cursor nodes{__typename ... on CrossReferencedEvent{url source{
          __typename ... on PullRequest{number repository{nameWithOwner}}
        }} ... on ClosedEvent{url createdAt closer{__typename ... on PullRequest{url}}}}
      }
    }
  }
}}" > issues.jsonl

# Exhaust each nested connection separately. Each output row carries its parent number.
child_pages() {
    file=$1 parent=$2 field=$3 selection=$4 filters=$5
    jq -r --arg f "$field" 'select(.[$f].pageInfo.hasNextPage) | .number' "$file" |
    while read -r n; do
        gh api graphql --paginate -F n="$n" -f query="query(\$n:Int!,\$endCursor:String){$repo{
          $parent(number:\$n){number $field(first:100,after:\$endCursor$filters){$cursor nodes{$selection}}}
        }}" --jq ".data.repository.$parent | {number, nodes: .$field.nodes}"
    done
}
child_pages pulls.jsonl pullRequest commits 'commit{oid message}' '' > all-commits.jsonl
child_pages pulls.jsonl pullRequest closingIssuesReferences 'number repository{nameWithOwner}' '' > all-closing.jsonl
child_pages issues.jsonl issue comments 'url body' '' > all-comments.jsonl
child_pages issues.jsonl issue timelineItems \
    '__typename ... on CrossReferencedEvent{url source{__typename ... on PullRequest{number repository{nameWithOwner}}}} ... on ClosedEvent{url createdAt closer{__typename ... on PullRequest{url}}}' \
    ',itemTypes:[CROSS_REFERENCED_EVENT,CLOSED_EVENT,REOPENED_EVENT]' > all-events.jsonl

jq -s --arg end '2026-12-02T17:12:00Z' '
  map(select(.mergedAt <= $end)) | group_by(.baseRefName) |
  map({branch: .[0].baseRefName, merges: length})' pulls.jsonl
```

The first pass returned 16 pull-request pages and nine issue pages, with 406 issues.
The extra commit pages were for pull request 626. Four issue timelines needed more pages, for issues 262, 1085, 1133 and 1134.
A second query of the REST interface returned the same 756 numbers, branches and merge times.

```bash
gh api --paginate 'repos/inferstep/ATLAS/pulls?state=closed&sort=created&direction=asc&per_page=100' \
  --jq '.[] | select(.merged_at != null and .merged_at <= "2026-12-02T17:12:00Z") | [.number,.base.ref,.merged_at]' |
  jq -s 'sort_by(.[0])' > rest.json
jq -s 'map(select(.mergedAt <= "2026-12-02T17:12:00Z") | [.number,.baseRefName,.mergedAt]) | sort_by(.[0])' \
  pulls.jsonl > graphql.json
diff -u rest.json graphql.json
```

1. Read the title, description, commit messages, merge message, GitHub closing links, and issue timeline cross-references.
2. Look for issue URLs, qualified repository references, local numbers, and phrases such as “issue 314.” Resolve the object type against the issue list.
3. Read the surrounding text and any referenced discussion. Confirm that the issue belongs to this repository, including links under its former owner.
4. Expand an explicit range when the text identifies every issue in it. Pull request 1235 names all eleven consecutive comment requests, 1221 through 1231.
5. Compare the distinct pairs with the first two columns of the issue tables. Count a merge only once per target branch.
6. Read each issue's scope, milestone, acceptance conditions and later decisions. Follow the merge to the files, tests and operational evidence it identifies.
7. Before changing state, re-read the issue and its comments. After a closure, verify the state, reason, and comment URL.
8. Start the next pass at the cutoff second. Recheck that second for late records and skip previously recorded pairs with the same evidence.

For example, these commands show the representative merges, issue states, comments and later merges. Replace the example numbers to inspect another row.

```bash
for n in 1219 1245 1235; do
    gh pr view "$n" --repo inferstep/ATLAS --json number,mergedAt,baseRefName,mergeCommit,body
    gh api --paginate "repos/inferstep/ATLAS/pulls/$n/files?per_page=100" --jq '.[].filename'
done
for n in 1097 202 1102; do
    gh api "repos/inferstep/ATLAS/issues/$n" --jq '[.number,.state,.state_reason,.milestone.title,.body]'
    gh api --paginate "repos/inferstep/ATLAS/issues/$n/comments?per_page=100" --jq '.[] | [.html_url,.body]'
done
gh api --paginate 'repos/inferstep/ATLAS/pulls?state=closed&per_page=100' \
  --jq '.[] | select(.merged_at != null and .merged_at >= "2026-12-02T17:12:00Z") | [.number,.base.ref,.merged_at]'
```

The second pass found the same closure comment on issue 1097 and the same outstanding release measurement on issue 202.
It added no comment to either issue. The architecture index in pull request 1235 verifies the twelve requests. Its text explicitly leaves the records and acceptance open.
[Closure of 1097](https://github.com/inferstep/ATLAS/issues/1097#issuecomment-7343737099), [measurements for 202](https://github.com/inferstep/ATLAS/issues/202#issuecomment-7336655084), [partial merge for 1102](https://github.com/inferstep/ATLAS/pull/1235).

### References rejected during review

| Example | Reason |
|---|---|
| Dependency updates 132, 183, 453, 493, 685 and 1080 | The quoted numbers belong to upstream release notes. Follow the destination of the link. |
| Pull requests 615, 622 and 626 | `&#27;` represents a character. Issue 27 concerns Intel hardware. |
| Pull requests 779, 786, 792, 795 and 799 | These numbers identify code-scanning alerts. A later issue can have the same number. |
| Pull requests 123, 570, 732, 735 and 745 | The numbers identify a training artifact, test data, or literal source annotations being removed. |
| Discussion on 283, 342, 438 and 289 | Suggested claims and unrelated assignments did not link those proposed tasks to the merged work. |
| Pull request 1119 | 1052 identifies the replaced pull request. The held numbers 1069 and 1046 in issue 1096 also identify pull requests. |

A direct discussion of a local limitation or tracking decision counts as a reference even when the merge supplies no implementation.
For example, the documentation links the open K3s token issue. The installer merge explicitly excludes K3s. [Documentation](https://github.com/inferstep/ATLAS/pull/700), [installer scope](https://github.com/inferstep/ATLAS/pull/699).


### Check the branch counts

From the query output directory, set `report` to the path of this report in your checkout.
This command reads the reviewed pairs from the issue tables and joins them to the merge population.

```bash
python3 - "$report" <<'PYTHON'
import collections
import json
import pathlib
import re
import sys

report = pathlib.Path(sys.argv[1]).read_text()
pairs = set()
for row in report.splitlines():
    if row.startswith("| [#"):
        issue, merges = row.split("|")[1:3]
        number = int(re.search(r"/issues/(\d+)", issue)[1])
        pairs.update((number, int(pr)) for pr in re.findall(r"/pull/(\d+)", merges))
linked = {pr for _, pr in pairs}
totals = collections.Counter()
with_links = collections.Counter()
for line in pathlib.Path("pulls.jsonl").read_text().splitlines():
    pr = json.loads(line)
    if pr["mergedAt"] <= "2026-12-02T17:12:00Z":
        branch = pr["baseRefName"]
        totals[branch] += 1
        with_links[branch] += pr["number"] in linked
for branch in sorted(totals):
    print(branch, totals[branch], with_links[branch], totals[branch] - with_links[branch])
print("Distinct issues:", len({issue for issue, _ in pairs}), "Issue-merge pairs:", len(pairs))
PYTHON
```

## Handoff check

At 17:41:17 UTC, a fresh paged query still returned 756 merges. No merge fell at or after the cutoff.
A fresh read found the same state, milestone and last update for all 126 linked issues.
The review matched the cited issue comments and closure events to live records.
The review also checked the six reverse closing links that GitHub returned for merged pull requests.

The existing bot suite passed all 182 tests. Both documentation link tests and both canary tests for a missing or green check passed.
The audit used existing hardware, deployment and release evidence. It did not repeat those checks.
