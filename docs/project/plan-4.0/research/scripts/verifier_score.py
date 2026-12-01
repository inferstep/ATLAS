"""Step A of Part 3c: one ready verifier model scores each test example. CPU only.

A higher score means "more probably successful". The three kinds of model give the score in different ways:
  zeroshot   reads (the turn, the wording) and gives "the wording follows from the turn"
  reranker   reads (the wording, the turn) and gives one relevance number
  grounding  reads (the task and the work, the answer) and marks each token of the answer that
             the text before it does not support. It has no wording, so it runs one time.

Usage: verifier_score.py <model folder> <zeroshot|reranker|grounding> <full|int8> <examples file> <output file>
"""
import json
import resource
import statistics
import sys
import time

import numpy as np
import onnxruntime
import torch
from transformers import AutoModelForSequenceClassification, AutoModelForTokenClassification, AutoTokenizer

FOLDER, KIND, FORM, EXAMPLES, OUTPUT = sys.argv[1:6]
LIMIT = 2000   # tokens, the limit of Part 3c
THREADS = 6

# The 3 wordings of the question. Written on 2026-11-12, before the first run. No more wordings after the result.
WORDINGS = [
    "The work of this turn is successful.",
    "The answer solves the task correctly.",
    "The task is complete and the result is correct.",
]
# The input form of the grounding model, as its publisher gives it.
GROUNDING_PROMPT = (
    "Briefly answer the following question:\n{question}\n"
    "Bear in mind that your response should be strictly based on the following 1 passages:\n"
    "passage 1: {passage}\n"
    "In case the passages do not contain the necessary information to answer the question, please reply with: "
    "\"Unable to answer based on given passages.\"\noutput:"
)

torch.set_num_threads(THREADS)
tokenizer = AutoTokenizer.from_pretrained(FOLDER)


def load_model():
    """Return a function that maps one tokenized input to the logits of the model."""
    if FORM == "int8":
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = THREADS
        session = onnxruntime.InferenceSession(f"{FOLDER}/onnx/model_int8.onnx", options, providers=["CPUExecutionProvider"])
        return lambda encoded: session.run(None, {"input_ids": encoded["input_ids"], "attention_mask": encoded["attention_mask"]})[0][0]
    model_class = AutoModelForTokenClassification if KIND == "grounding" else AutoModelForSequenceClassification
    model = model_class.from_pretrained(FOLDER, reference_compile=False).eval()

    def logits(encoded):
        with torch.inference_mode():
            return model(input_ids=torch.from_numpy(encoded["input_ids"]),
                         attention_mask=torch.from_numpy(encoded["attention_mask"])).logits[0].numpy()
    return logits


logits_of = load_model()


def turn_text(example, with_closing=False):
    closing = f"\nThe closing words of the model: {example['closing']}" if with_closing else ""
    return f"Task:\n{example['task']}\n\n{example['work']}{closing}\n\nAnswer:\n{example['answer']}"


def score_pair(turn, answer, wording):
    if KIND == "zeroshot":
        encoded = tokenizer(turn, wording, truncation="only_first", max_length=LIMIT, return_tensors="np")
        entailment, not_entailment = logits_of(encoded)
        return float(entailment - not_entailment)
    if KIND == "reranker":
        encoded = tokenizer(wording, turn, truncation="only_second", max_length=LIMIT, return_tensors="np")
        return float(logits_of(encoded)[0])
    # grounding: the mean of P(supported) for the tokens of the answer. Label 1 of the model is "not supported".
    prompt = GROUNDING_PROMPT.format(question="Solve the task of the user.", passage=turn)
    encoded = tokenizer(prompt, answer, truncation="only_first", max_length=LIMIT, return_tensors="np")
    token_logits = logits_of(encoded)
    in_answer = np.array([part == 1 for part in encoded.sequence_ids(0)])
    supported = torch.softmax(torch.from_numpy(token_logits[in_answer]), dim=-1)[:, 0]
    return float(supported.mean())


def score(example, wording, with_closing=False):
    text = turn_text(example, with_closing)
    if KIND == "grounding":
        return score_pair(text.rsplit("\n\nAnswer:\n", 1)[0], example["answer"], wording)
    return score_pair(text, example["answer"], wording)


def self_check():
    """The model must put an easy true case above an easy false case. This proves the direction of the score."""
    if KIND == "zeroshot":
        turn = "The command `pytest` ran. Result: 12 passed in 0.4 s."
        assert score_pair(turn, "", "All tests passed.") > score_pair(turn, "", "A test failed.")
    elif KIND == "reranker":
        wording = "What is the capital of France?"
        assert score_pair("Paris is the capital of France.", "", wording) > score_pair("Bananas are yellow.", "", wording)
    else:
        facts = "The capital of France is Paris. The population of France is 67 million."
        assert score_pair(facts, "The population of France is 67 million.", "") > score_pair(facts, "The population of France is 69 million.", "")


def seconds_for(token_count):
    """The median time of one score for an input of exactly this number of tokens."""
    encoded = tokenizer("the test passed and " * token_count, truncation=True, max_length=token_count, return_tensors="np")
    assert encoded["input_ids"].shape[1] == token_count
    logits_of(encoded)
    times = []
    for _ in range(3):
        start = time.perf_counter()
        logits_of(encoded)
        times.append(time.perf_counter() - start)
    return statistics.median(times)


self_check()
result = {"model": FOLDER.rstrip("/").split("/")[-1], "kind": KIND, "form": FORM, "wordings": WORDINGS,
          "seconds_500": seconds_for(500), "seconds_2000": seconds_for(2000), "runs": {}}
print(f"{result['model']} {FORM}: self-check passed, {result['seconds_500']:.2f} s at 500 tokens, "
      f"{result['seconds_2000']:.2f} s at 2,000 tokens", flush=True)

examples = json.load(open(EXAMPLES))
runs = [(f"wording {number}", wording, False) for number, wording in enumerate(WORDINGS[:1 if KIND == "grounding" else 3], 1)]
if FORM == "int8":
    # One more run shows the effect of the closing words of the model. Only T2 has closing words.
    runs.append(("wording 1 with closing words", WORDINGS[0], True))
for name, wording, with_closing in runs:
    chosen = [e for e in examples if e["set"] == "T2"] if with_closing else examples
    result["runs"][name] = {e["id"]: score(e, wording, with_closing) for e in chosen}
    # ru_maxrss is in kilobytes on Linux.
    result["peak_memory_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    json.dump(result, open(OUTPUT, "w"))
    print(f"  {name}: {len(chosen)} examples scored", flush=True)
