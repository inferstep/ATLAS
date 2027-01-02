# Sources & Research

Papers and research that inform the ATLAS architecture. Organized by **status relative to the current release** so readers can tell at a glance which papers underpin what's actually shipping and what's on the roadmap.

Two status buckets:

1. **Active** — the paper directly underpins a component that ships in the current release. If you're implementing or extending that component, read these first.
2. **Roadmap / exploratory.** The paper informs research that has no scheduled release.

Within each bucket, entries are grouped by the ATLAS subsystem they relate to.

---

## 1. Active in the current release

Research that informs components shipping in the current release.

### Test-Time Compute (foundational)

The premise behind ATLAS: scaling inference compute on a frozen model can match or exceed a bigger one.

- **Brown et al., 2024.** *Large Language Monkeys: Scaling Inference Compute with Repeated Sampling.* arXiv [2407.21787](https://arxiv.org/abs/2407.21787). Weaker models exceed stronger ones with enough samples — the core motivation for every ATLAS version.
- **Wang et al., 2023.** *Self-Consistency Improves Chain of Thought Reasoning in Language Models.* [ICLR 2023](https://openreview.net/forum?id=1PL1NIMMrw). Majority voting over sampled CoTs — conceptual predecessor to the candidate step, which release 4.0 does not have.
- **Lightman et al., 2023.** *Let's Verify Step by Step.* arXiv [2305.20050](https://arxiv.org/abs/2305.20050). Process reward models — conceptual basis for the verification and repair stages, which release 4.0 does not have.

### Candidate step (removed)

[ADR 0030](../adr/0030-the-candidate-step-leaves-release-4-0.md) removed the candidate step. Release 4.0 has no component for these papers. The tag `research/4.0/candidate-step` holds the code.

- **Wang et al., 2025.** *PlanSearch: Planning as Search over Programs.* ICLR 2025 Spotlight, arXiv [2409.03733](https://arxiv.org/abs/2409.03733). The source of PlanSearch in the candidate step.
- **Wang et al., 2025.** *Think Diverse: DivSampling through Perturbation-Based Diversity.* arXiv [2502.11027](https://arxiv.org/abs/2502.11027). The source of DivSampling in the candidate step.
- **Muennighoff et al., 2025.** *s1: Simple Test-Time Scaling (Budget Forcing).* arXiv [2501.19393](https://arxiv.org/abs/2501.19393). The source of Budget Forcing in the candidate step.
- **Aytes et al., 2025.** *Sketch-of-Thought: Efficient LLM Reasoning with Adaptive Cognitive-Inspired Sketching.* EMNLP 2025, arXiv [2503.05179](https://arxiv.org/abs/2503.05179). Informed the compressed reasoning prompts of the thinking tiers.
- **Li et al. (UC Berkeley), 2025.** *S\*: Test Time Scaling for Code Generation via Distinguishing Inputs.* arXiv [2502.14382](https://arxiv.org/abs/2502.14382). The source of the S\* selection of a candidate (it replaced the V2 Best-of-K approach).

### V3 repair stages (removed)

[ADR 0032](../adr/0032-the-repair-stages-leave-release-4-0.md) removed PR-CoT repair and the Refinement Loop. Release 4.0 has no component for these papers. The tags `research/4.0/pr-cot` and `research/4.0/refinement` hold the code.

- **Chen et al., 2022.** *CodeT: Code Generation with Generated Tests.* [ICLR 2023](https://openreview.net/forum?id=ktrw68Cmu9c). Blueprint for self-generated test harnesses in PR-CoT repair.
- **Zhang et al., 2023.** *Self-Edit: Fault-Aware Code Editor for Code Generation.* arXiv [2305.04087](https://arxiv.org/abs/2305.04087). Execution feedback loop — informs the refinement phase.
- **Shinn et al., 2023.** *Reflexion: Language Agents with Verbal Reinforcement Learning.* NeurIPS 2023. Verbal self-correction — informs the self-correcting posture of the Phase 3 repair strategies.
- **FunPRM, 2025.** *Function-Level Process Reward Models.* Meta-learning correction via function decomposition. Reference for fine-grained PRM signals in V3 repair.
- **ThinkPRM, 2025.** *Generative Verification via Reasoning.* Thinking-first verification outperforming direct generation. Basis for the thinking-first repair posture.

### Energy-based scoring (removed)

Release 3.x scored candidates with a learned energy function over the embeddings of the model. [ADR 0014](../adr/0014-the-lens-is-removed.md) removed that scoring service, so release 4.0 ships no part that these sources support. The earlier versions of this file list them.

### Structural code reasoning (shipped)

Tree-sitter-backed structural tooling of the V3 service, which the endpoint does not call: `structural_edit`, the symbol index, and the call-graph layer (always on, Python files only). Delivered under [issue #39](https://github.com/inferstep/ATLAS/issues/39).

- **Sotnikov, D., 2026.** *chiasmus: tree-sitter + solver call graph for code analysis.* GitHub [yogthos/chiasmus](https://github.com/yogthos/chiasmus). Inspiration for the structural code-reasoning layer.

### Design constraints (shipped)

Papers that informed architectural decisions by describing what *not* to do.

- **Shumailov et al., 2024.** *The Curse of Recursion: Training on Generated Data Makes Models Forget (Model Collapse).* arXiv [2305.17493](https://arxiv.org/abs/2305.17493). Model collapse from synthetic data — the risk that gated every "train on our own traces" proposal. **This is a major reason ATLAS freezes the base model.**

---

## 2. Roadmap / exploratory

This reading list gives collaborators background on the exploratory issues.

- **Karan & Chatterji, 2025.** *Reasoning with Sampling: Your Base Model is Smarter Than You Think.* arXiv [2510.14901](https://arxiv.org/abs/2510.14901). MCMC over logits during decoding — tracked as [issue #9](https://github.com/inferstep/ATLAS/issues/9).

---

## What this list intentionally excludes

- **MoE / expert quantization work** (DynaExq, MoPEQ, MxMoE) — relevant only to the V3 Phase 5/6 model-swap roadmap, which is not active development.
- **Medusa** (parallel decoding heads) — ATLAS uses no speculative decoding: the serving entrypoint passes no draft model (`services/inference/entrypoint-v3.1.sh`).
- **Forward-Forward, Direct Feedback Alignment** — speculative alternative learning rules, not in current plans.
- **Community posts without a primary source** — referenced informally in PRs/issues but not cited here.

If a paper you expected to see is missing and it's actually load-bearing for something shipping, open an issue and we'll add it.
