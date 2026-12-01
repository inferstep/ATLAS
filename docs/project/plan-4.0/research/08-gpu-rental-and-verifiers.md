# Research 08: rented GPU cards and small verifier models

Date: 2026-11-11. The author made this report after the owner's reply to decisions D3 and D4. Each fact is from a web search of that day, or from the test named.

## 1. Rental prices for a card of the 16 GB class

| Card | Price for each hour on Vast.ai | Source |
|---|---|---|
| RTX 5060 Ti 16 GB | About 0.075 to 0.12 US dollars. Single offers from 0.04 to 0.23. | [computeprices.com](https://computeprices.com/providers/vast/gpus/rtx5060ti), [gpus.io](https://gpus.io/en/gpus/rtx5060ti), [flopper.io](https://flopper.io/pricing/nvidia-geforce-rtx-5060-ti-16gb) |
| RTX 3090 (24 GB) | About 0.06 to 0.18 | [computeprices.com](https://computeprices.com/providers/vast/gpus/rtx3090) |
| RTX 4090 (24 GB) | About 0.13 to 0.39 | [computeprices.com](https://computeprices.com/providers/vast/gpus/rtx4090) |

Vast.ai is a marketplace: each host sets a price, and the price changes each day ([Vast.ai price guide](https://vast.ai/article/how-much-does-it-cost-to-rent-a-gpu-in-the-cloud-live-pricing-guide)).
An interruptible instance is cheaper, and the host can stop it. Disk space and data transfer have their own price.
Not checked: the prices of Prime Intellect. Not done: an order.

**API keys (added on 2026-11-26).** Each Vast.ai API key has a set of permissions. A key has full access by default. Vast.ai recommends a key of limited scope for automation ([API keys](https://docs.vast.ai/guides/reference/api-keys), [permissions](https://docs.vast.ai/api-reference/permissions)).
A key does not expire by default, and the account owner can revoke it. Not checked: which permission lets a key stop an instance, and if a key of limited scope can read the balance.
Not found: an MCP server from Vast.ai itself. The search found only one of a third party ([Composio](https://composio.dev/toolkits/vast_ai)).

## 2. Jev of TypeSafe

Jev is a hosted decision model, which TypeSafe names "System One". It started on 2026-09-15.
A program sends a typed question (a choice, a score, or yes or no). Jev returns the answer with a probability in about 100 ms.
Teams use it as a gate or a judge inside agent harnesses. Reported agreement with larger judge models: 67.8 % to 85.9 %, from the vendor and from early users.
Jev is a service on the network. No local build exists.

Sources: [The New Stack](https://thenewstack.io/typesafe-jev-system-one/), [Tessl](https://tessl.io/blog/jev-is-136x-faster-and-27x-cheaper-than-gpt-luna-6-for-tessl-verifiers-try-it-yourself),
[Builder.io](https://www.builder.io/blog/what-is-jev), [Future AGI](https://futureagi.com/blog/jev-as-a-judge-for-agent-evals/).

## 3. Small local models for the same job

- Qwen3.5-0.8B has GGUF builds for llama.cpp, for example `ggml-org/Qwen3.5-0.8B-GGUF` and `unsloth/Qwen3.5-0.8B-GGUF`.
- [infgrad/Prism-Qwen3.5-Reranker-0.8B](https://huggingface.co/infgrad/Prism-Qwen3.5-Reranker-0.8B) and [labqoat/qev-0.8b](https://huggingface.co/labqoat/qev-0.8b)
  use the form that the plan needs: the model reads a question, and the score is the probability of "yes" against "no" at the first answer token.
- No ready model of this size was found that is trained to judge code against a task.

## 4. The first look (measured)

Part 4, section 4.1 has the table. The script is `scripts/lens_first_look.py`. In short, on 314 stored candidates of the default model:
a probe on the hidden states gave an AUROC of 0.733, the code length alone gave 0.707, and Qwen3.5-0.8B with no training gave 0.543.
