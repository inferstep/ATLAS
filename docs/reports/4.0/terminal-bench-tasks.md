# The 155 tasks of Terminal-Bench 2.1 and 4.1

This page lists each task of the two datasets: 89 tasks of version 2.1 and 66 tasks of version 4.1. [The page of the public benchmarks](public-benchmark-suite.md) gives the method.

The status describes the reference check only, and no task is removed from the dataset or from the score ([the scoring rule](public-benchmark-suite.md#the-scoring-rule)).

- `passed`: the official solution got the reward 1, and the untouched state got the reward 0.
- `excluded`: the reference check failed, and no permitted correction repairs it.
- `not_run`: nobody checked the task, because it needs a graphics card that our rental rules do not permit.

## Terminal-Bench 2.1

89 tasks: 86 `passed`, 3 `excluded` and 0 `not_run`. [The data file of the check](data/terminal-bench-2.1-official-check.json) has all facts.

| Version | Task | Status | Reason |
| --- | --- | --- | --- |
| 2.1 | `adaptive-rejection-sampler` | `passed` | - |
| 2.1 | `bn-fit-modify` | `passed` | - |
| 2.1 | `break-filter-js-from-html` | `passed` | - |
| 2.1 | `build-cython-ext` | `excluded` | The official solution installs `planarity` without a fixed version, and the new version 1.1.0 breaks one official test. |
| 2.1 | `build-pmars` | `passed` | - |
| 2.1 | `build-pov-ray` | `passed` | - |
| 2.1 | `caffe-cifar-10` | `passed` | - |
| 2.1 | `cancel-async-tasks` | `passed` | - |
| 2.1 | `chess-best-move` | `passed` | - |
| 2.1 | `circuit-fibsqrt` | `passed` | - |
| 2.1 | `cobol-modernization` | `passed` | - |
| 2.1 | `code-from-image` | `passed` | - |
| 2.1 | `compile-compcert` | `passed` | - |
| 2.1 | `configure-git-webserver` | `passed` | - |
| 2.1 | `constraints-scheduling` | `passed` | - |
| 2.1 | `count-dataset-tokens` | `passed` | - |
| 2.1 | `crack-7z-hash` | `passed` | - |
| 2.1 | `custom-memory-heap-crash` | `passed` | - |
| 2.1 | `db-wal-recovery` | `passed` | - |
| 2.1 | `distribution-search` | `passed` | - |
| 2.1 | `dna-assembly` | `passed` | - |
| 2.1 | `dna-insert` | `passed` | - |
| 2.1 | `extract-elf` | `passed` | - |
| 2.1 | `extract-moves-from-video` | `passed` | - |
| 2.1 | `feal-differential-cryptanalysis` | `passed` | - |
| 2.1 | `feal-linear-cryptanalysis` | `passed` | - |
| 2.1 | `filter-js-from-html` | `passed` | - |
| 2.1 | `financial-document-processor` | `passed` | - |
| 2.1 | `fix-code-vulnerability` | `passed` | - |
| 2.1 | `fix-git` | `passed` | - |
| 2.1 | `fix-ocaml-gc` | `passed` | - |
| 2.1 | `gcode-to-text` | `passed` | - |
| 2.1 | `git-leak-recovery` | `passed` | - |
| 2.1 | `git-multibranch` | `passed` | - |
| 2.1 | `gpt2-codegolf` | `passed` | - |
| 2.1 | `headless-terminal` | `passed` | - |
| 2.1 | `hf-model-inference` | `passed` | - |
| 2.1 | `install-windows-3.11` | `passed` | - |
| 2.1 | `kv-store-grpc` | `passed` | - |
| 2.1 | `large-scale-text-editing` | `passed` | - |
| 2.1 | `largest-eigenval` | `passed` | - |
| 2.1 | `llm-inference-batching-scheduler` | `passed` | - |
| 2.1 | `log-summary-date-ranges` | `passed` | - |
| 2.1 | `mailman` | `passed` | - |
| 2.1 | `make-doom-for-mips` | `passed` | - |
| 2.1 | `make-mips-interpreter` | `passed` | - |
| 2.1 | `mcmc-sampling-stan` | `excluded` | The official solution installs `RcppParallel` without a fixed version, and the new version 6.2.2 needs `cmake`, which the image does not have. |
| 2.1 | `merge-diff-arc-agi-task` | `passed` | - |
| 2.1 | `model-extraction-relu-logits` | `passed` | - |
| 2.1 | `modernize-scientific-stack` | `passed` | - |
| 2.1 | `mteb-leaderboard` | `passed` | - |
| 2.1 | `mteb-retrieve` | `passed` | - |
| 2.1 | `multi-source-data-merger` | `passed` | - |
| 2.1 | `nginx-request-logging` | `passed` | - |
| 2.1 | `openssl-selfsigned-cert` | `passed` | - |
| 2.1 | `overfull-hbox` | `passed` | - |
| 2.1 | `password-recovery` | `passed` | - |
| 2.1 | `path-tracing` | `passed` | - |
| 2.1 | `path-tracing-reverse` | `passed` | - |
| 2.1 | `polyglot-c-py` | `passed` | - |
| 2.1 | `polyglot-rust-c` | `passed` | - |
| 2.1 | `portfolio-optimization` | `passed` | - |
| 2.1 | `protein-assembly` | `excluded` | The official solution asks a live service, which changed the name of a type in its answers. |
| 2.1 | `prove-plus-comm` | `passed` | - |
| 2.1 | `pypi-server` | `passed` | - |
| 2.1 | `pytorch-model-cli` | `passed` | - |
| 2.1 | `pytorch-model-recovery` | `passed` | - |
| 2.1 | `qemu-alpine-ssh` | `passed` | - |
| 2.1 | `qemu-startup` | `passed` | - |
| 2.1 | `query-optimize` | `passed` | - |
| 2.1 | `raman-fitting` | `passed` | - |
| 2.1 | `regex-chess` | `passed` | - |
| 2.1 | `regex-log` | `passed` | - |
| 2.1 | `reshard-c4-data` | `passed` | - |
| 2.1 | `rstan-to-pystan` | `passed` | - |
| 2.1 | `sam-cell-seg` | `passed` | - |
| 2.1 | `sanitize-git-repo` | `passed` | - |
| 2.1 | `schemelike-metacircular-eval` | `passed` | - |
| 2.1 | `sparql-university` | `passed` | - |
| 2.1 | `sqlite-db-truncate` | `passed` | - |
| 2.1 | `sqlite-with-gcov` | `passed` | - |
| 2.1 | `torch-pipeline-parallelism` | `passed` | - |
| 2.1 | `torch-tensor-parallelism` | `passed` | - |
| 2.1 | `train-fasttext` | `passed` | - |
| 2.1 | `tune-mjcf` | `passed` | - |
| 2.1 | `video-processing` | `passed` | - |
| 2.1 | `vulnerable-secret` | `passed` | - |
| 2.1 | `winning-avg-corewars` | `passed` | - |
| 2.1 | `write-compressor` | `passed` | - |

## Terminal-Bench 4.1

66 tasks: 61 `passed`, 2 `excluded` and 3 `not_run`. [The data file of the check](data/terminal-bench-4.1-official-check.json) has all facts.

| Version | Task | Status | Reason |
| --- | --- | --- | --- |
| 4.1 | `atrx-vep-crispr` | `passed` | - |
| 4.1 | `batched-eval-parity` | `passed` | - |
| 4.1 | `biped-contact-dynamics` | `passed` | - |
| 4.1 | `bun-sourcemap-leak` | `passed` | - |
| 4.1 | `cad-model` | `passed` | - |
| 4.1 | `cargo-flight-dispatch` | `passed` | - |
| 4.1 | `coq-block-bound` | `passed` | - |
| 4.1 | `ctr-optimization` | `passed` | - |
| 4.1 | `cumulative-layout-shift` | `passed` | - |
| 4.1 | `data-anonymization` | `passed` | - |
| 4.1 | `distributed-dedup` | `passed` | - |
| 4.1 | `embedding-drift-monitor` | `passed` | - |
| 4.1 | `fin-saccr-rwa` | `passed` | - |
| 4.1 | `foodstuff-beta-activity` | `passed` | - |
| 4.1 | `formal-crypto` | `passed` | - |
| 4.1 | `fp8-rmsnorm-gemm` | `not_run` | It needs an NVIDIA H100, which our rental rules do not permit. |
| 4.1 | `freecad-impeller` | `passed` | - |
| 4.1 | `freecad-platform-drawing` | `passed` | - |
| 4.1 | `freecad-spring-clip` | `passed` | - |
| 4.1 | `freight-dispatch-shift` | `passed` | - |
| 4.1 | `glycan-ms2-elucidation` | `passed` | - |
| 4.1 | `gsea-proteomics` | `passed` | - |
| 4.1 | `heat-pump-warranty` | `passed` | - |
| 4.1 | `hof-topology-interpenetration` | `passed` | - |
| 4.1 | `html-js-filter` | `passed` | - |
| 4.1 | `interleaved-vigenere` | `passed` | - |
| 4.1 | `intrastat-meldung` | `passed` | - |
| 4.1 | `jax-speedrun-gpu` | `not_run` | It needs an NVIDIA H100, which our rental rules do not permit. |
| 4.1 | `ks-solver-cpp` | `passed` | - |
| 4.1 | `kv-live-surgery` | `passed` | - |
| 4.1 | `lake-temp-glm` | `passed` | - |
| 4.1 | `layout-config-recreation` | `passed` | - |
| 4.1 | `layout-config-recreation2` | `passed` | - |
| 4.1 | `legacy-utility-triage` | `passed` | - |
| 4.1 | `live-database-cutover` | `excluded` | Too many requests to the web service fail during the copy of the database. The cause is not proved. |
| 4.1 | `math-eval-grader` | `not_run` | It needs an NVIDIA H100, which our rental rules do not permit. |
| 4.1 | `medical-claims-processing` | `passed` | - |
| 4.1 | `mp-checkpoint-consolidation` | `passed` | - |
| 4.1 | `music-harmony` | `passed` | - |
| 4.1 | `mvcc-lsm-compaction` | `passed` | - |
| 4.1 | `nextjs-performance` | `passed` | - |
| 4.1 | `ontology-kg-querying` | `passed` | - |
| 4.1 | `payments-pipeline-fix` | `passed` | - |
| 4.1 | `photonic-waveguide-routing` | `passed` | - |
| 4.1 | `pretrain-shard-corruption` | `passed` | - |
| 4.1 | `production-planning` | `passed` | - |
| 4.1 | `protein-autointerp-disulfide` | `excluded` | A live protein database now returns an entry with no `.pdb` file. |
| 4.1 | `react-lead-form` | `passed` | - |
| 4.1 | `retro-console-soc` | `passed` | - |
| 4.1 | `risk-scorer-replay` | `passed` | - |
| 4.1 | `roy-polymorph-cn` | `passed` | - |
| 4.1 | `rs-archive-clone` | `passed` | - |
| 4.1 | `satb-audio-transcription` | `passed` | - |
| 4.1 | `session-window-debug` | `passed` | - |
| 4.1 | `sglang-qwen-burst` | `passed` | - |
| 4.1 | `shadow-relay` | `passed` | - |
| 4.1 | `sound-change-cascade` | `passed` | - |
| 4.1 | `takens-embedding-lean` | `passed` | - |
| 4.1 | `telecom-entity-resolution` | `passed` | - |
| 4.1 | `uefi-bootkit` | `passed` | - |
| 4.1 | `vba-userform-port` | `passed` | - |
| 4.1 | `vf2-speedup-networkx` | `passed` | - |
| 4.1 | `vllm-deepseek-streaming` | `passed` | - |
| 4.1 | `vpp-loss-divergence` | `passed` | - |
| 4.1 | `wal-recovery-ordering` | `passed` | - |
| 4.1 | `wdm-design` | `passed` | - |
