# Activation steering prompt scripts

These scripts are parked until experiment S1. They generate contrast pairs and
format prompt files for activation steering vectors.

Activation steering is off unless `ATLAS_CONTROL_VECTOR` names an existing
vector file. No vector is built, downloaded or loaded by default.

## Files

- `generate_pairs.py`: writes contrast pairs in JSONL format (two lines per
  pair).
- `build_cvector_prompts.py`: renders pairs through a running `llama-server`
  `/apply-template` endpoint and writes positive and negative prompt files.

## Pipeline

```text
generate_pairs.py -> contrast_pairs.jsonl -> build_cvector_prompts.py -> positive.txt + negative.txt
                                                                               |
                                                                               v
                                                                   llama-cvector-generator
                                                                               |
                                                                               v
                                                                        <vector>.gguf
                                                                               |
                                                                               v
                                                  llama-server --control-vector-scaled FILE:SCALE
```

## Steps

1. Generate contrast pairs:

   ```bash
   python scripts/research/steering/generate_pairs.py \
     --out contrast_pairs.jsonl \
     --n 1000 \
     --seed 42
   ```

   Each pair has one `structural_edit` line and one `edit_file` line for the
   same user request. Positional order matters because the generator contrasts
   line N of the positive file against line N of the negative file.

2. Render positive and negative prompt files against a running `llama-server`:

   ```bash
   python scripts/research/steering/build_cvector_prompts.py \
     --pairs contrast_pairs.jsonl \
     --positive positive.txt \
     --negative negative.txt \
     --llama-url http://localhost:8080
   ```

   The script calls `/apply-template` on the running server, so the output uses
   the loaded model's own chat template. It reads the service token from
   `ATLAS_SERVICE_TOKEN_FILE`, or from `secrets/service-token` at the
   repository root when that variable is not set.

3. Build the control vector with the stock `llama-cvector-generator` binary
   from `llama.cpp`:

   ```bash
   llama-cvector-generator \
     -m /models/model.gguf \
     --positive-file positive.txt \
     --negative-file negative.txt \
     --method mean \
     -o <vector>.gguf \
     -ngl 99
   ```

   Use `--method mean` for mean difference or `--method pca` for the principal
   component variant.

4. Write a sidecar marker file `<vector>.model` next to the vector file. The
   marker holds the model name (matching `ATLAS_MODEL_NAME`, the GGUF file
   name, or its stem).

## Runtime settings

`services/inference/entrypoint-v3.1.sh` keeps steering off unless
`ATLAS_CONTROL_VECTOR` names an existing file. When that file exists, the
entrypoint checks `<vector>.model` against the selected model before it passes
`--control-vector-scaled` to `llama-server`:

- `ATLAS_CONTROL_VECTOR`: path to the GGUF control vector file (default: unset,
  steering off).
- `ATLAS_CONTROL_VECTOR_SCALE`: scaling factor (default: `0.5`).
- `ATLAS_CONTROL_VECTOR_LAYER_RANGE`: optional space-separated layer range, for
  example `"24 30"` (default: unset, all layers).
- `ATLAS_CONTROL_VECTOR_ALLOW_UNVERIFIED`: set to `1` to accept a missing or
  mismatched `.model` marker (default: `0`).
