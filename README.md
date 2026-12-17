# AI Operations Agent

**[Live demo](https://ai-operations-agent-zj6.streamlit.app/)** · runs on saved results from the live evaluation, no API calls.

![Inbox view: the agent routes each email, shows the customer snapshot and drafts a reply](docs/inbox.png)

<details><summary>More screenshots</summary>

![Overview](docs/overview.png)

![Results](docs/results.png)

</details>

## The business problem

A supplier receives order changes, price questions, complaints and delivery requests in one inbox.
A buyer can ask for a price and a refund in the same message.
Can an assistant identify what needs attention first and shorten the time to a useful reply?

## What the AI does

The LLM reads the email and a customer record. It returns the category, confidence and a short reason as JSON alongside an internal summary and a draft. A staff member checks the queue and edits the reply. The app cannot send email.

```mermaid
flowchart TD
    A[Email] --> B[Look up account]
    B --> C[LLM]
    C --> D[Check JSON fields]
    D --> E[Staff review]
    D --> F[Routing evaluation]
    G[SVM baseline] --> F
    H[Assigned intent] --> F
```

## Results and eval

### Reviewed live run

Claude Haiku 4.5 cost about **$0.07** for 60 test emails. Both models were scored against the assigned intent.

| Routing | Correct | Accuracy |
|---|---:|---:|
| Claude Haiku 4.5 | 58/60 | 96.7% |
| Linear SVM | 44/60 | 73.3% |

These figures come from one live run on the 60 test emails. The human scores below rate the drafts from that run.

### Draft quality

I rated 10 live drafts as the only reviewer, using the [review rubric](METHODS.md#human-review).

| Criterion | Mean out of 5 |
|---|---:|
| Intent | 4.5 |
| Grounding | 4.4 |
| Clarity | 4.9 |
| Next step | 4.6 |
| **Overall** | **4.6** |

**E245** treated “that was internal only” as confirmation. **E247** and **E275** described actions as complete before they had happened. Staff should verify approval and check the order record before sending a reply.

### Independent labels

I relabeled all 60 emails without seeing the assignment plan. I agreed with 59 of 60 assignments (98.3%). Cohen's kappa was 0.98. Only E257 differed: I read it as a Complaint, the plan says Delivery. Claude matched 57 of my 60 labels (95.0%).

[Agreement report](reports/label_agreement.md) · [My labels](data/my_labels.csv) · [Comparison script](compare_labels.py)

### Routing details

**Live API run with claude-haiku-4-5-20251001.**

Live results cover only the synthetic test set.

| Routing measure | LLM live | SVM baseline |
|---|---:|---:|
| Accuracy | 96.7% | 73.3% |
| Correct | 58/60 | 44/60 |
| Order | 14/15 | 8/15 |
| Price | 14/15 | 10/15 |
| Complaint | 15/15 | 14/15 |
| Delivery | 15/15 | 12/15 |

Estimated API cost for this run was USD 0.068664.

![Assigned intent by predicted queue for each method](reports/routing.png)

[Routing errors](reports/errors.md) · [Full results](reports/results.json) · [Human review sheet](reports/human_review.csv)

The dataset has 300 synthetic emails across 24 accounts. The SVM learned from 240 template variations. Each of the 60 test emails had a target category before it was written. See the [assignment plan](data/plan.csv) and [labeling method](METHODS.md).

The human scores apply only to these drafts. A new live run writes new drafts and needs a new review.

## Business value

Start with staff review of every message. For example, a buyer who mentions a possible credit but wants missing pallets traced needs a delivery check first.

The reviewed live run implies **93 seconds saved per email** under the assumptions below. The two routing errors add an average of two seconds per email. This is a planning scenario. Handling time was never measured.

| Step | Assumed seconds |
|---|---:|
| Manual triage, history lookup and writing | 30 + 60 + 90 |
| Check routing, verify history, edit and wait | 15 + 20 + 45 + 5 |
| Extra handoff per wrong route | 60 |

Subtract assisted time and the average handoff penalty from manual time. This assumes perfect manual routing. Measure actual handling time, reopens and transfers before changing staffing.

## Limitations and next steps

Assigned intent can be unclear to a reader. “Make that six” lacks its original thread. Confidence is uncalibrated. Test on independently labeled customer threads before automating any routing.

### Decisions

Keep the SVM solely for comparison. Give the LLM no baseline prediction or target. Use the same test IDs for both methods. Leave quality ratings to a human reviewer.

## How to run

Use Python 3.11 or newer (tested on 3.12.0). Offline mode loads build fixtures from `data/llm_cache/`. It replaces the current report with a provisional replay.

```bash
python -m pip install -r requirements.txt
python run.py
python -m streamlit run app.py
```

### Run it live

Set either `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` in your environment or local `.env`. Use `LLM_PROVIDER` to choose if both are set. OpenAI takes precedence by default.

```bash
python run.py --live
```

This sends only the 60 test emails and matching account records to the provider. It generates fresh classifications, summaries and replies. It prints estimated API cost from reported tokens and updates this README, both matrices, routing errors, time estimate and demo data. [Cost assumptions](METHODS.md#api-cost)

A changed review sheet stays in place. New drafts then go to a separate review file. A failed API call stops the run without publishing partial scores.
