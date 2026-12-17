import json
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Inbox review", page_icon="📨")
root = Path(__file__).parent / "reports"
run = json.loads((root / "results.json").read_text(encoding="utf8"))
st.title("Inbox review")
st.caption("Synthetic inbox · " + run["source"])
rows = run["rows"]
scope = st.sidebar.radio("Sample", ["Test emails"] if run["live"] else
                         ["Test emails", "Training examples"])
queues = st.sidebar.selectbox("Queue", ["All"] + run["metrics"]["labels"])
ids = [k for k, v in rows.items() if queues in ("All", v["category"])
       and ("expected" in v) == (scope == "Test emails")]
if not ids:
    st.info("No messages in this queue.")
    st.stop()
key = st.selectbox("Message", ids, format_func=lambda k: k + " · " + rows[k]["company"])
msg = rows[key]
st.info(msg["body"])
st.subheader(msg["category"] + " queue")
st.caption(f"Model confidence {msg['confidence']:.0%} · Uncalibrated")
st.write(msg["reason"])
st.markdown("**Internal account history**")
st.write(msg["history"])
st.text_area("Draft for review", msg["draft"], height=145,
             key=run["source"] + key + msg["draft"])
st.caption("Edits stay in this session. No email is sent.")
if "expected" in msg:
    with st.expander("Compare routing"):
        st.write("Assigned intent", msg["expected"])
        st.write("SVM baseline", msg["baseline"])
        st.image(str(root / "routing.png"))
        st.download_button("Download review sheet", (root / "human_review.csv").read_bytes(),
                           "human_review.csv", "text/csv")
