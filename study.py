"""Builds three small offline pages for the work only a person can do.

    python study.py label                 label the new emails without seeing the plan
    python study.py review                check another model's labels, without seeing the plan
    python study.py rate [results.json]   judge drafts without seeing what the rules flagged
    python study.py score                 score the ten sample drafts from 1 to 5
    python study.py timer                 time replies by hand and with the assistant

Pages go to study/ (not docs/, so they are never published by GitHub Pages).
Answers stay in the browser until you press "Download CSV".
"""
import argparse
import hashlib
import json
import random
from pathlib import Path

from src.evaluation import SAMPLE
from src.router import DATA, read

ROOT = DATA.parent
STUDY = ROOT / "study"
QUEUES = ["Order", "Price", "Complaint", "Delivery"]
ALREADY_SEEN = {"E241", "E242", "E243", "E244", "E245", "E247", "E250", "E252",
                "E254", "E259", "E263", "E275", "E278", "E299"}

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
body{font:15px/1.6 system-ui,"Segoe UI",sans-serif;max-width:720px;margin:0 auto;padding:24px 16px 48px;color:#121826;background:#f4f6fa}
.card{background:#fff;border:1px solid #e6e9f0;border-radius:12px;padding:16px 18px;margin:12px 0}
button{font:inherit;padding:9px 14px;margin:4px 6px 4px 0;border:1px solid #cfd5e3;border-radius:9px;background:#fff;cursor:pointer}
button.on{background:#3b5bdb;border-color:#3b5bdb;color:#fff}
button.hint{border:2px dashed #3b5bdb}
textarea{width:100%;min-height:150px;font:inherit;padding:10px;box-sizing:border-box}
.small{font-size:13px;color:#7a8397}
</style></head><body>
<h2>__TITLE__</h2><p>__HELP__</p>
<p class="small" id="count"></p><div id="item"></div>
<p><button id="prev">← Back</button><button id="next">Next →</button><button id="save">Download CSV</button></p>
<script>
const KIND = "__KIND__", ITEMS = __ITEMS__, FILE = "__FILE__";
const QUEUES = ["Order","Price","Complaint","Delivery"];
const SCORES = [["intent_1_5","İsteği anlamış mı?"],["grounding_1_5","Uydurmadan, bilinene mi dayanıyor?"],["clarity_1_5","Açık ve kibar mı?"],["next_step_1_5","Sırada ne olacağını söylüyor mu?"]];
const store = "study-" + FILE + "-__STAMP__";
const answers = JSON.parse(localStorage.getItem(store) || "{}");
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const keep = () => localStorage.setItem(store, JSON.stringify(answers));
let at = Math.max(0, ITEMS.findIndex(x => !done(x.id)));
let started = null;

function done(id){
  const a = answers[id] || {};
  if (KIND === "label") return !!a.my_label;
  if (KIND === "score") return SCORES.every(([f]) => a[f]);
  if (KIND === "rate") return !!(a.action_claimed && a.deadline_promised && a.needs_change);
  return a.seconds != null;
}
function buttons(field, values){
  const a = answers[ITEMS[at].id] || {};
  const hint = ITEMS[at].suggest;
  return values.map(v => `<button data-f="${field}" data-v="${v}" class="${a[field]===v?"on":hint===v?"hint":""}">${v}</button>`).join("");
}
function pause(){
  const r = started && answers[started];
  if (r && r.began) { r.spent = (r.spent || 0) + Date.now() - r.began; r.began = null; keep(); }
  started = null;
}
window.onpagehide = () => { pause(); };
function show(){
  const x = ITEMS[at], a = answers[x.id] || {};
  $("#count").textContent = `Item ${at+1} of ${ITEMS.length} · ${ITEMS.filter(i => done(i.id)).length} finished`;
  let html = x.mode ? `<p><b>${x.mode === "manual" ? "BY HAND: write the reply yourself" : "WITH THE ASSISTANT: check and fix its draft"}</b></p>` : "";
  if (KIND === "timer" && done(x.id)) html += `<div class="card">Done in ${a.seconds} s.</div>`;
  else if (KIND === "timer" && started !== x.id) html += `<div class="card">The clock starts when you press Start.<br><button id="start">Start</button></div>`;
  else {
    html += `<div class="card">${esc(x.body)}</div>`;
    if (x.account) html += `<div class="card small">${esc(x.account)}</div>`;
    if (x.record) html += `<div class="card small">Order system: ${esc(x.record)}</div>`;
    if (x.suggest) html += `<p class="small">Haiku'nun seçimi: <b>${x.suggest}</b>. Katılıyorsan ona, katılmıyorsan doğrusuna bas.</p>`;
    if (KIND === "label") html += buttons("my_label", QUEUES);
    if (KIND === "score") html += `<div class="card">${esc(x.draft)}</div>` + SCORES.map(([f,q]) => `<p>${q}<br>${buttons(f, ["1","2","3","4","5"])}</p>`).join("");
    if (KIND === "rate") html += `<div class="card">${esc(x.draft)}</div>
      <p>Does the reply say something was done that nobody has checked?<br>${buttons("action_claimed", ["yes","no","unsure"])}</p>
      <p>Does it promise a time or deadline?<br>${buttons("deadline_promised", ["yes","no","unsure"])}</p>
      <p>Would you change it before sending?<br>${buttons("needs_change", ["yes","no","unsure"])}</p>`;
    if (KIND === "timer") html += `${x.queue ? `<p>Suggested queue: <b>${x.queue}</b></p>` : ""}
      <p>Queue: ${buttons("queue", QUEUES)}</p>
      <textarea id="reply">${esc(a.reply ?? x.draft ?? "")}</textarea><button id="finish">Done, stop the clock</button>`;
  }
  $("#item").innerHTML = html;
  document.querySelectorAll("[data-f]").forEach(b => b.onclick = () => {
    (answers[x.id] ||= {})[b.dataset.f] = b.dataset.v; keep(); if (x.suggest && at < ITEMS.length-1) at++; show(); });
  if ($("#reply")) $("#reply").oninput = e => { (answers[x.id] ||= {}).reply = e.target.value; keep(); };
  if ($("#start")) $("#start").onclick = () => { started = x.id; (answers[x.id] ||= {}).began = Date.now(); keep(); show(); };
  if ($("#finish")) $("#finish").onclick = () => {
    const r = answers[x.id] ||= {};
    if (!r.queue || !$("#reply").value.trim()) return alert("Choose a queue and write a reply first.");
    r.reply = $("#reply").value; r.seconds = Math.round(((r.spent || 0) + Date.now() - r.began) / 1000); started = null; keep(); show(); };
}
$("#prev").onclick = () => { pause(); at = Math.max(0, at-1); show(); };
$("#next").onclick = () => { pause(); at = Math.min(ITEMS.length-1, at+1); show(); };
$("#save").onclick = () => {
  const open = ITEMS.filter(x => (x.suggest || KIND === "score") && !done(x.id)).length;
  if (open) return alert(open + " e-posta henüz bitmedi.");
  const cols = KIND === "score" ? ["source","email","history","draft",...SCORES.map(s => s[0]),"notes"] : KIND === "label" ? ["my_label"] : KIND === "rate" ? ["draft_id","action_claimed","deadline_promised","needs_change"] : ["mode","seconds","queue","reply"];
  const cell = v => `"${String(v ?? "").replace(/"/g,'""')}"`;
  const lines = [["id",...cols].join(",")].concat(ITEMS.map(x => [x.id, ...cols.map(c => cell(c === "mode" ? x.mode : c === "draft_id" ? x.draft_id : KIND === "score" && c in x ? x[c] : (answers[x.id]||{})[c]))].join(",")));
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([lines.join("\\r\\n")], {type:"text/csv"}));
  link.download = FILE; link.click(); };
show();
</script></body></html>
"""


def stamp(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def page(name, title, help_text, kind, items, filename):
    STUDY.mkdir(exist_ok=True)
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    html = (PAGE.replace("__TITLE__", title).replace("__HELP__", help_text).replace("__KIND__", kind)
            .replace("__FILE__", filename).replace("__ITEMS__", data))
    html = html.replace("__STAMP__", stamp(data))
    path = STUDY / name
    path.write_text(html, encoding="utf8")
    return path


def facts(accounts, key):
    a = accounts[key]
    return (f"{a['company']}: {a['prior_orders']} prior orders, {a['prior_claims']} prior claims, "
            f"orders {a['cadence']}.")


def shuffled(items, seed):
    random.Random(seed).shuffle(items)
    return items


def label():
    from experiment import BATCH, table
    items = [{"id": k, "body": v["body"]} for k, v in table(BATCH / "emails.csv").items()]
    return page("label.html", "Label the new emails",
                "Pick the queue each email belongs to. Do not open plan.csv. When all are done, download and "
                "save the file as study/batch2/my_labels.csv.", "label", shuffled(items, 1), "my_labels.csv")


def review():
    from experiment import BATCH, table
    suggested = table(BATCH / "haiku_labels.csv")
    items = [{"id": k, "body": v["body"], "suggest": suggested[k]["my_label"]}
             for k, v in table(BATCH / "emails.csv").items()]
    return page("review.html", "Haiku'nun etiketlerini gözden geçir",
                "Her e-postayı oku ve doğru ekibe bas. Order: sipariş verme, değiştirme, iptal. Price: fiyat sorusu. "
                "Complaint: sorun, iade, itiraz. Delivery: sevkiyat ve teslim. Bitince Download CSV.",
                "label", shuffled(items, 1), "reviewed_labels.csv")


def rate(path):
    report = json.loads(Path(path).read_text(encoding="utf8"))
    name = report.get("name", "test")
    if name != "test" and not report.get("complete"):
        raise SystemExit("That run is not finished. Complete it before rating.")
    accounts, items = read("accounts", "account"), []
    for key, row in report["rows"].items():
        if name == "test" and "expected" not in row:
            continue
        item = {"id": key, "body": row["body"], "draft": row["draft"], "account": facts(accounts, row["account"]),
                "draft_id": stamp(row["draft"])}
        if "lookup" in row:
            item["record"] = json.dumps(row["lookup"])
        items.append(item)
    return page(f"rate-{name}.html", f"Judge the drafts ({name})",
                "Judge only what the reply says. You are not shown what the automatic rules flagged. When all are "
                "done, download and put the file in study/results/.", "rate", shuffled(items, 2),
                f"ratings-{name}.csv")


def score():
    """The ten fixed drafts of the demo, scored 1 to 5. The download replaces reports/human_review.csv."""
    report = json.loads((ROOT / "reports/results.json").read_text(encoding="utf8"))
    accounts, items = read("accounts", "account"), []
    for key in SAMPLE:
        row = report["rows"][key]
        items.append({"id": key, "body": row["body"], "email": row["body"], "history": row["history"],
                      "draft": row["draft"], "account": facts(accounts, row["account"]), "source": report["source"]})
    return page("score.html", "Cevapları puanla",
                "10 cevap, her biri için 4 soru. 1 = kötü, 3 = idare eder, 5 = sorunsuz. Bitince Download CSV.",
                "score", items, "human_review.csv")


def timer():
    accounts, emails = read("accounts", "account"), read("emails")
    saved = json.loads((ROOT / "reports/results.json").read_text(encoding="utf8"))["rows"]
    pool = shuffled([k for k in read("plan") if k not in ALREADY_SEEN], 3)[:12]
    items = []
    for i, key in enumerate(pool):
        mode = "manual" if i % 2 == 0 else "assisted"
        item = {"id": key, "mode": mode, "body": emails[key]["body"],
                "account": facts(accounts, emails[key]["account"])}
        if mode == "assisted":
            item.update(draft=saved[key]["draft"], queue=saved[key]["category"])
        items.append(item)
    return page("timer.html", "Time the work",
                "Twelve emails, alternating by hand and with the assistant. Finish each one as if you would send "
                "it. Then download and put the file in study/results/.", "timer", items, "timings.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("what", choices=["label", "review", "rate", "score", "timer"])
    parser.add_argument("results", nargs="?", default=ROOT / "reports/results.json")
    args = parser.parse_args()
    print(rate(args.results) if args.what == "rate" else {"label": label, "review": review, "score": score, "timer": timer}[args.what]())
