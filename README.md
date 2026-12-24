# AI Operations Agent

**[Live demo](https://mertahmettopcu.github.io/ai-operations-agent/)** · runs on saved results from the live evaluation, no API calls.

**[Write your own email](https://ai-operations-agent-zj6.streamlit.app/)** in the Streamlit app: the model reads it live (5 per visit, 200 a day across all visitors). Those emails are not part of the evaluation.

[![Watch: Nina works five emails, start to finish (under 2 minutes, with sound)](docs/howto.png)](docs/howto.mp4)

The narration is a synthetic voice (Kokoro). Nina, Alex and the companies are fictional.

![Inbox view: the agent routes each email, shows the customer snapshot and drafts a reply](docs/inbox.png)

<details><summary>More screenshots</summary>

![Overview](docs/overview.png)

![Results](docs/results.png)

![Manager view](docs/manager.png)

</details>

## How it is used

In the demo you are on the order team, and customers write to orders@ about everything. For each email the agent suggests a team and drafts a reply. You answer the order emails, forward the others with the draft to the right team, or hold one to check records. The team lead sees what was forwarded or held in the Manager view. Nothing is sent.

**Unread** in the Inbox holds five emails picked to show the situations that matter: a question back to the buyer, a warning that turns out fine, a queue that could go either way, a price request and a claim to check. They are a walkthrough and not a measure of accuracy.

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

Both models were scored against the assigned intent in one live run of Claude Sonnet 5.6.

**Live API run with claude-sonnet-5-6.**

Live results cover only the synthetic test set.

| Routing measure | LLM live | SVM baseline |
|---|---:|---:|
| Accuracy | 100.0% | 73.3% |
| Correct | 60/60 | 44/60 |
| Order | 15/15 | 8/15 |
| Price | 15/15 | 10/15 |
| Complaint | 15/15 | 14/15 |
| Delivery | 15/15 | 12/15 |

Estimated API cost for this run was USD 0.214070.

![Assigned intent by predicted queue for each method](reports/routing.png)

### Model choice

The same 60 emails and instructions, three models, one run each:

| Model | Right team | API cost |
|---|---:|---:|
| Claude Sonnet 5.6 (used in the demo) | 60/60 | USD 0.21 |
| Claude Haiku 4.5 (first version) | 58/60 | USD 0.07 |
| Claude Haiku 5.5 | 57/60 | USD 0.01 |

The first version answered “Please log a formal quality incident” with “I've logged a formal quality incident”, although nothing had been logged. Sonnet's draft asks for the details instead. A two-email gap on made-up emails is small, and these 60 were also used to choose the model. The second batch below is the cleaner test.

[Raw results of the earlier models](experiments/)

### Draft quality

The current drafts have not been scored by a person yet. The [rubric](METHODS.md#human-review) and a blank [review sheet](reports/human_review.csv) are ready.

### Blind relabel by the author

I relabeled all 60 emails without seeing the assignment plan. I agreed with 59 of 60 assignments (98.3%). Cohen's kappa was 0.98. Only E257 differed: I read it as a Complaint, the plan says Delivery. Claude matched 59 of my 60 labels (98.3%).

[Agreement report](reports/label_agreement.md) · [My labels](data/my_labels.csv) · [Comparison script](compare_labels.py)

### Review signals (exploratory)

A correct queue does not make a reply safe to send, so the demo uses two separate signals to decide what a person reads first.

| Signal | Result on the 60 test emails |
|---|---|
| Routing confidence below 80% | 9 emails (15%), mostly short messages that can be read two ways |
| Draft states an action as done or promises a deadline ([rules](src/risk.py)) | 14 drafts, mostly for “we have noted your request”. The check is cautious: a flag means read it, not that it is wrong. |

Both are exploratory: I chose the 80% cut-off and wrote the rules on the first version's results. This run had no routing errors, so it cannot show how many errors the cut-off would catch.

[Routing errors](reports/errors.md) · [Full results](reports/results.json)

The dataset has 300 synthetic emails across 24 accounts. The SVM learned from 240 template variations. Each of the 60 test emails had a target category before it was written. See the [assignment plan](data/plan.csv) and [labeling method](METHODS.md).

## Business value

Start with staff review of every message. For example, a buyer who mentions a possible credit but wants missing pallets traced needs a delivery check first.

This run implies **72 seconds saved per email** under the assumptions below. This already subtracts the handoff for wrong routes and 60 extra seconds for each of the 23 of 60 emails with low confidence or a flagged draft. This is a planning scenario. Handling time was never measured.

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

- **A second synthetic batch.** [60 new emails](study/batch2/emails.csv), written by a different AI from the category definitions alone, with queues [assigned before writing](study/batch2/plan.csv). The prompt, review rules and threshold are fingerprinted in [frozen.json](frozen.json). **Run once, after the model was chosen:** the model routed 60/60 as assigned and the baseline 44/60. Claude Haiku, a smaller model from the same family, labelled them and I reviewed each label, both without seeing the assigned queues; the reviewed labels matched the assigned queues on 60/60. The review checks held 13 emails for a person.
- **Order lookup.** A read-only lookup over [synthetic order records](data/orders.csv) that returns one customer's record or says why it cannot. Run once on the 60 test emails: drafts were written again with that result and the demo shows both side by side. Routing stayed at 60/60 with the changed prompt; the drafts have not been scored.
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
