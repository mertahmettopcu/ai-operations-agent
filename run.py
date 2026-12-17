import argparse
import json

from src.agent import Agent
from src.router import DATA, baseline, read
from src.evaluation import publish


def main(live=False):
    agent = Agent(live)
    messages, accounts = read("emails"), read("accounts", "account")
    plan, train = read("plan"), read("train")
    assert len(plan) == 60 and not train.keys() & plan.keys()
    assert set(plan) | set(train) == set(messages)
    assert len({x["body"] for x in messages.values()}) == len(messages)
    scores = baseline()
    rows = {}
    print(agent.source, flush=True)
    try:
        for k in (plan if live else messages):
            email = messages[k]
            account = accounts[email["account"]]
            result = agent.process(email, account)
            rows[k] = dict(**email, **result, company=account["company"])
            if live:
                print(f"{len(rows)}/{len(plan)}", flush=True)
    finally:
        if live:
            print(f"Estimated API cost for reported usage: USD {agent.cost():.6f}")
    for k, item in plan.items():
        rows[k].update(expected=item["label"], style=item["style"], baseline=scores[k])
    report = dict(source=agent.source, live=live, rows=rows,
                  training_size=len(train), accounts=len(accounts), emails=len(messages))
    if live:
        report.update(tokens=agent.tokens, estimated_usd=agent.cost(), rates=agent.rates)
    publish(report)
    print(json.dumps(report["metrics"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Billable test set run")
    main(parser.parse_args().live)
