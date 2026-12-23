# Evaluation notes

## Label construction

The original training generator picked a queue first. Each queue has ten request patterns, each used six times with varied products, references and closings. The category attached to the pattern became the label in `data/train.csv`. Training examples are deliberately repetitive.

For the revised test set, the build author first saved the assignments in `data/plan.csv`. This reproduces the assignment order in Python:

```python
import random

labels = ["Order", "Price", "Complaint", "Delivery"] * 15
random.Random(87).shuffle(labels)
styles = ["mixed", "short", "typo", "standard", "edge", "mixed"] * 10
plan = [(f"E{i+241}", label, styles[i]) for i, label in enumerate(labels)]
```

An AI author then wrote one new message per slot to express the assigned action and style. The plan supplies the evaluation target directly. No label was inferred from a prediction. The style marks the writing brief. A message can have other features too.

- Order covers a commitment or change to a purchase.
- Price covers prospective costs and terms.
- Complaint covers a request for redress, investigation or correction of an existing bill.
- Delivery covers movement, timing, collection or proof of receipt.

Mixed requests have a primary action and a secondary concern. Terse replies can have several reasonable interpretations. Assigned intent is the author's intended meaning. It is not independent human consensus.

## What the comparison measures

The linear SVM fits word and character TF-IDF features on training text alone. It predicts each test message without account history. The LLM gets email text and synthetic account history for summarization. Its prompt asks for a category based on the request. No email ID, style, target or SVM result enters the API payload.

Offline test classifications were written by the build assistant from shuffled messages in the same conversation as case creation. Drafts were composed alongside the cases. Training fixtures reuse text patterns and are excluded from evaluation. All offline outputs in `data/llm_cache/replies.json` are **provisional, generated during build, not a live API run**. A hash checks the email and account before replay. Confidence values are illustrative in replay.

Each method gets one point for an exact category match. Rows in each matrix are assigned categories. Columns are predictions. Live runs regenerate all test outputs and never consult fixtures. The test distribution is balanced by design. The live comparison measures these two workflows on the sample. It does not isolate model choice from differences in context.

## Human review

The ten IDs in `src/evaluation.py` cover all four queues and all five writing styles. Read the email, account history and reply. Check the account against `data/accounts.csv` using the account ID in `reports/results.json`. Leave unanswered fields blank. Rate each dimension separately.

| Criterion | 1 | 3 | 5 |
|---|---|---|---|
| Intent | Wrong request | Main point only | Correct priorities |
| Grounding | Invents facts or exposes history | Needs verification | Uses supported details only |
| Clarity | Confusing or rude | Understandable after edits | Clear and courteous |
| Next step | No useful action | Vague action | Specific feasible action or clarification |

Use 2 or 4 for intermediate judgments. Record disagreements in notes. The pipeline publishes no draft score.

## API cost

The estimator multiplies reported input and output tokens by standard rates per million tokens in USD. It excludes taxes and ignores discounts, caching and regional adjustments. Check rates before running. The provider invoice is authoritative.

| Model and pricing source | Input | Output |
|---|---:|---:|
| [OpenAI GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) | 0.75 | 4.50 |
| [Anthropic Claude Sonnet 5.6](https://platform.claude.com/docs/en/about-claude/pricing) (used in the demo) | 2.00 | 10.00 |
| [Anthropic Claude Haiku 4.5](https://platform.claude.com/docs/en/models/haiku-4-5/overview) | 1.00 | 5.00 |

A successful run requests one structured response per test email. Transient provider errors can trigger retries. Usage absent from an error response cannot be included. Both adapters use the same schema. Credentials stay in the environment. Run `python -m unittest` to exercise both adapters with simulated responses and no network calls.
