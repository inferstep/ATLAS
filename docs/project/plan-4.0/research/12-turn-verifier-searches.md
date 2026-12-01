# The search for methods with no training (2026-11-13): the exact text of the 64 searches

`12-turn-verifier.md`, section 8 has the results.

## Agent D: signals from the main model, no training
1. token log-probability entropy during generation predicts correctness of coding agent patch SWE-bench 2026
2. checklist rubric yes/no questions logits LLM judge code verification no training arXiv 2026
3. G-Eval expected score over score tokens probability-weighted LLM judge agent trajectory 2026
4. inverse likelihood P(task | answer) round-trip verification code generation agent success unsupervised 2026
5. pointwise mutual information contrast with and without context LLM judge calibration no labels 2026
6. LLM judge yes bias logits label-free calibration batch calibration prior correction 2026 arXiv
7. Qwen3-Reranker yes token logit as verifier code patch agent trajectory 2026
8. lookback lens attention ratio hallucination detection no training probe agent tool call 2026
9. information ablation coding agent judge final patch vs full trajectory vs test output verifier SWE-bench 2026
10. uncertainty quantification code generation token probabilities training-free correctness estimation arXiv 2026
11. agent tool call confidence token probability failure prediction LLM agents training-free 2026 arXiv
12. noisy channel reranking backward likelihood issue description given patch SWE-bench patch selection
13. P(True) self-evaluation logit verifier small LLM code correctness yes no probability complementary signal 2026
14. internal signals without trained probe attention entropy hidden-state norm detect wrong LLM output training-free 2026
15. Circe training-free internal-state correctness signal attention FFN consistency Miao 2026 arXiv
16. LLM judge position or verdict bias "yes" tendency token logits correction without labels prior estimation unlabeled
17. patch reranking SWE-bench log-likelihood of patch under model unsupervised selection among candidates 2026
18. BinEval "Ask, Don't Judge" atomic yes/no decomposition LLM judge
19. what does a verifier need to see: patch only vs trajectory vs execution output LLM verifier software engineering agents ablation
20. contextual calibration content-free input judge logits yes/no verifier unsupervised agent outcome 2026 openreview

The search tool only searches the general web. I did not get direct arXiv, OpenReview, ACL Anthology or GitHub search; those sites appeared only as hits.


## Agent E: mixing weak signals, parts that ship ready
1. label-free combination of weak correctness signals LLM output Dawid-Skene unsupervised ensemble of judges 2026
2. weak supervision aggregate LLM judges without labels agent trajectory success verifier arXiv 2026
3. few-shot in-context calibration LLM judge code agent trajectories success prediction arXiv 2026
4. conformal selective prediction abstention LLM agent success failure not known threshold small calibration set 2026 arXiv
5. cross-model transfer failure detector LLM correctness probe universal no refit transfer loss 2026 arXiv
6. Hugging Face small reward model scalar head code agent trajectory verifier release 2026
7. noisy verifier test-time scaling imperfect verifier false positive rate agent end-task gain theory arXiv 2026
8. trust or escalate cascade LLM judge defer uncertain cases small calibration set guarantee 2026
9. hallucination detector small model code generation groundedness checkpoint huggingface 2026 release classifier
10. generalist reward model scalar head 2026 technical report open weights small 4B 8B RewardBench 2
11. SWE-bench patch correctness classifier without execution small model verifier 2026 arXiv
12. verifier accuracy versus end-task gain best-of-n agent SWE verifier AUROC imperfect verifier-in-the-loop 2026
13. rank aggregation unsupervised combine uncertainty signals LLM correctness spectral meta-learner no labels 2026
14. Scout 4B verifier Terminal-Bench 2.0 SWE-Bench Verified selector candidate pool
15. huggingface.co models reward model 2026 "Skywork" OR "Qwen" OR "Nemotron" OR "AllenAI" reward model agent trajectories scalar
16. LLM agent failure prediction text features transfer across models leave-one-model-out AUROC trajectory classifier 2026
17. self-consistency verbalized confidence token probability signals combination agent success calibration without labels coding agent 2026
18. process reward model code agent trajectory open checkpoint organisation 2026 SWE-PRM OR AgentPRM huggingface
19. false success verdict cost agent loop early stopping verifier precision recall retry gain study 2026
20. verify-repair stopping imperfect verifier false acceptance false rejection repair rounds true validity arXiv 2026 Wu
21. LettuceDetect v2 code coding-agent huggingface KRLabsOrg lettucedect-v2-mmbert-base model card
22. weak supervision labeling functions snorkel LLM agent trajectory success prediction programmatic labels 2026
23. prompted judge in-context examples calibrate score distribution shift few-shot exemplars reduces miscalibration LLM-as-judge code 2026 arXiv
24. Hugging Face model card 2026 "reward model" "sequence classification" small code verifier released by lab "Qwen3" 0.6B 1.7B outcome reward software engineering

Note: WebSearch is US-only and returned summaries. OpenReview, ACL Anthology and GitHub were reached only through these web searches, not directly.


## Agent F: trace evidence, fixed rules, hybrid designs
1. coding agent completion certificate evidence-carrying stop condition trajectory verification arXiv 2026
2. SWE-agent trajectory features predict success tests after last edit reproduction before fix arXiv 2026
3. failure taxonomy coding agents premature termination false success claim no verification frequency 2026
4. agent final report groundedness claim verification against tool outputs hallucinated success claims coding agent 2026
5. hybrid verifier execution evidence plus LLM score software engineering agent trajectories arXiv 2026
6. OpenHands critic model trajectory success prediction inference-time scaling 2026
7. Claude Code Stop hook verify task completion agent harness "stop hook" definition of done
8. answer-only turns coding assistant detect "described but did not do" action claims without tool call trace check
9. LLM-written reproduction test or rubric to verify coding agent patch client runs it, cost and gain, arXiv 2026
10. rubric-supervised critic sparse real-world outcomes OpenHands technical report
11. process-based features of agent trajectories predict resolved SWE-bench logistic regression within-task analysis 2026
12. Codex CLI OpenCode Goose Aider how agent decides done finish tool reviewer subagent verification 2026 harness design
13. agent claims vs trace evidence consistency check "claim" "evidence" final response verification tool-use agents NLI lightweight arXiv 2026
14. repeated action loop detection coding agent trajectories stuck loops measured success rate arXiv 2026
15. verification after final edit run tests before submit resolve rate odds ratio SWE-bench agent trajectories behavioral analysis 2026
16. agent modifies test files reward hacking detection coding agent trajectories measured frequency 2026
17. zero-shot intent classification user turn coding assistant question vs edit request embedding no training arXiv 2026
18. token probability confidence self-verification P(yes) combined with execution signals agent success prediction calibration 2026 arXiv
19. Claude Code Codex agent claims "tests pass" without running tests measured rate session logs study arXiv
20. SWE-agent mini-swe-agent submit tool completion check "verification" step benchmark ablation require tests before submit 2026

