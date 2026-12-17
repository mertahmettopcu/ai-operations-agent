"""Rule-based check that flags drafts a person must verify before sending.

The rules look for wording that states an action as already done or promises a
deadline. A flag does not mean the draft is wrong. It means a staff member should
check the order system before the reply goes out.
"""
import re

RULES = {
    "States an action as done": [
        r"^\s*confirmed\b",
        r"\bprocessing (your |the )?order\b",
        r"\b(i've|we've|i have|we have) (noted|logged|escalated|processed|cancell?ed|"
        r"updated|arranged|booked|disregarded|scheduled|approved)\b",
        r"\bi'm escalating\b",
        r"\bwe'll arrange for\b",
    ],
    "Promises a deadline": [
        r"\bwithin \d+ (business )?(hours|days)\b",
    ],
}


def flags(draft):
    text = (draft or "").lower()
    return [name for name, patterns in RULES.items()
            if any(re.search(p, text) for p in patterns)]
