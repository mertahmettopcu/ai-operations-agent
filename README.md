# AI Operations Agent

**[Live demo](https://mertahmettopcu.github.io/ai-operations-agent/)** · runs on saved results from the live evaluation, no API calls.

![Inbox view: the agent routes each email, shows the customer snapshot and drafts a reply](docs/inbox.png)

<details><summary>More screenshots</summary>

![Overview](docs/overview.png)

![Results](docs/results.png)

![Manager view](docs/manager.png)

</details>

## Try a shift

The demo has a five-email shift: approve a draft, reword one that promises too much, hand a misrouted email to the right team, hold a claim until the records are checked. It ends with a summary and a correction log built from your own decisions. The five emails are picked to show those situations, so the shift is a walkthrough and not a measure of accuracy.

## Why I built this

While leading a remote academic support team at Masterschool, I worked with my manager to set quality thresholds from past conversation data: a maximum first-response time and a minimum customer rating. Intercom alerted me when a conversation crossed either one, so I could review it and give the advisor targeted feedback.

The idea behind this project is the same: use simple signals to point limited human attention at the cases that need it most. Here the cases are emails in a shared B2B inbox, and the signals are the model's confidence and risky wording in its drafts.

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

### Routing

Both models were scored against the assigned intent in one live run of Claude Haiku 4.5.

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

| Queue | Precision | Recall | F1 | SVM F1 |
|---|---:|---:|---:|---:|
| Order | 100.0% | 93.3% | 96.6% | 61.5% |
| Price | 100.0% | 93.3% | 96.6% | 74.1% |
| Complaint | 93.8% | 100.0% | 96.8% | 80.0% |
| Delivery | 93.8% | 100.0% | 96.8% | 75.0% |

![Assigned intent by predicted queue for each method](reports/routing.png)

### Draft quality

I rated 10 live drafts as the only reviewer, using the [review rubric](METHODS.md#human-review).

| Criterion | Mean out of 5 |
|---|---:|
| Intent | 4.5 |
| Grounding | 4.4 |
| Clarity | 4.9 |
| Next step | 4.6 |
| **Overall** | **4.6** |

**E245** treated “that was internal only” as confirmation. **E247** described an order as being processed and **E275** promised to process a change, both before anyone had checked. Staff should verify approval and check the order record before sending a reply.

### Blind relabel by the author

I relabeled all 60 emails without seeing the assignment plan. I agreed with 59 of 60 assignments (98.3%). Cohen's kappa was 0.98. Only E257 differed: I read it as a Complaint, the plan says Delivery. Claude matched 57 of my 60 labels (95.0%).

[Agreement report](reports/label_agreement.md) · [My labels](data/my_labels.csv) · [Comparison script](compare_labels.py)

### Review signals (exploratory)

The most useful finding is that routing confidence does not vouch for the draft. E247 and E263 were routed correctly with 95% confidence, yet both drafts told the customer something had been done before anyone had checked. So the demo uses two separate signals to decide what a person looks at first.

| Signal | Result on the 60 test emails |
|---|---|
| Routing confidence below 80% | 14 emails (23%), including both routing errors |
| Draft states an action as done or promises a deadline ([rules](src/risk.py)) | 12 drafts. Of my 10 scored drafts, it flagged E247 and E275 and none of the 7 I rated 5 on grounding. It missed E252, which had a different problem. It also misses softer promises such as “We'll hold these” (E286). |

Both are exploratory. I chose the 80% cut-off and wrote the rules after seeing these results, and two routing errors is a very small sample (95% interval for the catch rate: 16–100%). Both were then frozen and run once on a second batch (see Extra checks).

[Routing errors](reports/errors.md) · [Full results](reports/results.json) · [Human review sheet](reports/human_review.csv)

The dataset has 300 synthetic emails across 24 accounts. The SVM learned from 240 template variations. Each of the 60 test emails had a target category before it was written. See the [assignment plan](data/plan.csv) and [labeling method](METHODS.md).

The human scores apply only to these drafts. A new live run writes new drafts and needs a new review.

## Business value

Start with staff review of every message. For example, a buyer who mentions a possible credit but wants missing pallets traced needs a delivery check first.

This run implies **67 seconds saved per email** under the assumptions below. This already subtracts the handoff for wrong routes and 60 extra seconds for each of the 26 of 60 emails with low confidence or a flagged draft. This is a planning scenario. Handling time was never measured.

| Step | Assumed seconds |
|---|---:|
| Manual triage, history lookup and writing | 30 + 60 + 90 |
| Check routing, verify history, edit and wait | 15 + 20 + 45 + 5 |
| Extra handoff per wrong route | 60 |
| Extra closer look per flagged or low-confidence email | 60 |

The demo's **Manager view** turns this into a calculator: enter your own volume, handling times, staff cost and the share of released time a team can actually use. It separates released hours from realizable value and subtracts model cost.

Subtract assisted time, the average handoff penalty and the average closer look from manual time. This assumes perfect manual routing. Measure actual handling time, reopens and transfers before changing staffing.

## Extra checks

The figures above do not depend on these.

- **A second synthetic batch.** [60 new emails](study/batch2/emails.csv), written by a different AI from the category definitions alone, with queues [assigned before writing](study/batch2/plan.csv). The prompt, review rules and threshold are fingerprinted in [frozen.json](frozen.json). **Run once:** the model routed 58/60 as assigned and the baseline 44/60. Claude Haiku, a small model related to the one tested, labelled them and I reviewed each label, both without seeing the assigned queues; the reviewed labels matched the assigned queues on 60/60. Of 2 misrouted emails, 1 fell below the confidence threshold and 1 reached the review queue, which held 11 emails.
- **Order lookup.** A read-only lookup over [synthetic order records](data/orders.csv) that returns one customer's record or says why it cannot. Run once on the 60 test emails: drafts were written again with that result and the demo shows both side by side. Routing fell from 58/60 to 55/60 with the changed prompt, and the drafts have not been scored.
- **Human judgement.** `python study.py rate` builds a page for judging drafts without seeing what the rules flagged, and `python study.py timer` one for timing replies by hand and with the assistant.

## Limitations and next steps

Assigned intent can be unclear to a reader. “Make that six” lacks its original thread. Confidence is uncalibrated. The review threshold and draft rules were set on the same 60 emails. Both were then frozen and run once on a second batch (see Extra checks). After that, test on independently labeled customer threads before automating any routing.

### Decisions

Keep the SVM solely for comparison. Give the LLM no baseline prediction or target. Use the same test IDs for both methods. Leave quality ratings to a human reviewer.

## How to run

Use Python 3.11 or newer (tested on 3.12.0). Offline mode loads build fixtures from `data/llm_cache/`. It writes a provisional replay to `offline/` and leaves the reviewed live report in place.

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

This sends only the 60 test emails and matching account records to the provider. It generates fresh classifications, summaries and replies. It prints estimated API cost from reported tokens and updates this README, both matrices, routing errors, time estimate and demo data. Run `python build_page.py` afterwards to refresh the static demo page. [Cost assumptions](METHODS.md#api-cost)

A changed review sheet stays in place. New drafts then go to a separate review file. A failed API call stops the run without publishing partial scores.
