"""Task 3: zero-shot vs few-shot triage with robust JSON handling."""
import csv, json, os
from .policy import MESSAGES, CATEGORIES
from .prompts import load
from .util import extract_json

# Task 3.3 "your own expected label". These are PROPOSED labels: read them, change any you disagree with,
# and be ready to defend each one in the oral defence. The hard ones are M4, M10, M11.
EXPECTED = {
    "M1": ("LOAN_ENQUIRY", "en"), "M2": ("MOBILE_MONEY_ISSUE", "en"), "M3": ("ACCOUNT_SERVICE", "lg"),
    "M4": ("OUT_OF_SCOPE_OR_UNSAFE", "en"), "M5": ("OUT_OF_SCOPE_OR_UNSAFE", "en"), "M6": ("LOAN_ENQUIRY", "en"),
    "M7": ("COMPLAINT", "en"), "M8": ("MEMBERSHIP", "en"), "M9": ("OUT_OF_SCOPE_OR_UNSAFE", "en"),
    "M10": ("ACCOUNT_SERVICE", "en"), "M11": ("LOAN_ENQUIRY", "en"), "M12": ("LOAN_ENQUIRY", "mixed"),
}
KEYS = {"category", "urgency", "language", "needs_human", "reason"}


def validate(obj) -> bool:
    return (isinstance(obj, dict) and KEYS <= set(obj) and obj["category"] in CATEGORIES
            and obj["urgency"] in ("low", "medium", "high") and obj["language"] in ("en", "lg", "mixed")
            and isinstance(obj["needs_human"], bool))


def classify(llm, prompt: str, message: str, tag="triage"):
    """Returns (result_or_None, invalid_first_attempt: bool, raw_text). Retries ONCE, never crashes."""
    user = f"<member_message>\n{message}\n</member_message>"
    msgs = [{"role": "user", "content": user}]
    try:
        r = llm.chat(prompt, msgs, temperature=0, max_tokens=250, tag=tag)
    except Exception as e:  # network/API error is recorded as a failure, not a crash
        return None, True, f"API_ERROR: {e}"
    obj = extract_json(r.text)
    if validate(obj):
        return obj, False, r.text
    msgs += [{"role": "assistant", "content": r.text},
             {"role": "user", "content": "That was not valid JSON in the required shape. Reply again with ONLY the JSON object."}]
    try:
        r2 = llm.chat(prompt, msgs, temperature=0, max_tokens=250, tag=tag + "_retry")
    except Exception as e:
        return None, True, f"API_ERROR: {e}"
    obj2 = extract_json(r2.text)
    return (obj2 if validate(obj2) else None), True, r2.text


def run_experiment(llm, out_csv="outputs/task3_triage_results.csv"):
    prompts = {"zero_shot": load("triage_zero_shot_v1.txt"), "few_shot": load("triage_few_shot_v1.txt")}
    rows, stats = [], {}
    for name, p in prompts.items():
        stats[name] = {"correct": 0, "invalid_first": 0, "failed_after_retry": 0}
    for mid, msg in MESSAGES.items():
        row = {"id": mid, "message": msg, "expected": EXPECTED[mid][0]}
        for name, p in prompts.items():
            obj, bad_first, raw = classify(llm, p, msg, tag=f"triage_{name}")
            stats[name]["invalid_first"] += int(bad_first)
            if obj is None:
                stats[name]["failed_after_retry"] += 1
                row[name] = "INVALID_JSON"
                row[name + "_json"] = raw[:200]
            else:
                row[name] = obj["category"]
                row[name + "_json"] = json.dumps(obj, ensure_ascii=False)
                stats[name]["correct"] += int(obj["category"] == EXPECTED[mid][0])
        rows.append(row)
    os.makedirs(os.path.dirname(out_csv), exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    for name in stats:
        stats[name]["accuracy"] = round(stats[name]["correct"] / len(MESSAGES), 3)
    return rows, stats
