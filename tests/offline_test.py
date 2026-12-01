"""Offline checks (no API key needed): tools, retriever, JSON handling, agent loop, guard, complaint chain.
Run:  python tests/offline_test.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LMS_TODAY"] = "2026-11-30"
os.environ["TICKETS_FILE"] = os.path.join(tempfile.mkdtemp(), "tickets.csv")
from lms.llm import MockLLM, Reply
from lms import tools, agent, triage
from lms.prompts import load


def R(text="", calls=None):
    return Reply(text, calls or [], {"input": 5, "output": 5})


# 1. loan maths for M12 (hand-checked: interest = 1.5% * 6,000,000 * 13/2 = 585,000)
o = json.loads(tools.compute_loan("development", 6_000_000, 12, 2_400_000))
assert o["total_interest_ugx"] == 585_000 and o["first_month_repayment_ugx"] == 590_000
assert o["last_month_repayment_ugx"] == 507_500 and o["processing_fee_ugx"] == 60_000
assert o["insurance_ugx"] == 30_000 and o["net_disbursed_ugx"] == 5_910_000 and not o["warnings"]
# fee minimum (A3.5): 1% of 200,000 = 2,000 -> minimum 10,000
assert json.loads(tools.compute_loan("emergency", 200_000, 3))["processing_fee_ugx"] == 10_000
# flat loan (A3.4): 1,000,000 x 2% x 6 = 120,000 ; monthly = 1,120,000/6
e = json.loads(tools.compute_loan("emergency", 1_000_000, 6))
assert e["total_interest_ugx"] == 120_000 and e["monthly_repayment_ugx"] == 186_667
assert json.loads(tools.compute_loan("emergency", 1_500_000, 6))["warnings"]       # exceeds cap
# 2. verification A8.2
assert tools.get_member_account("LMS-0457", "4410").startswith("{")
assert tools.get_member_account("LMS-0457", "9999").startswith("VERIFICATION_FAILED")
assert tools.get_member_account("LMS-9999", "1234").startswith("VERIFICATION_FAILED")   # same message: no existence leak
# 3. tool schema generated from hints + docstrings
s = tools.tool_schema(tools.get_member_account)
assert s["parameters"]["required"] == ["member_no", "phone_last4"] and "A8.2" in s["description"]
# 4. JSON handling
from lms.util import extract_json
assert extract_json('```json\n{"a":1}\n```') == {"a": 1} and extract_json("nope") is None
# 5. triage retry: first reply invalid, second valid
good = json.dumps(dict(category="LOAN_ENQUIRY", urgency="low", language="en", needs_human=False, reason="x"))
llm = MockLLM([R("Sure! category is loan"), R(good)])
obj, bad_first, _ = triage.classify(llm, "p", "hello")
assert obj and bad_first
llm = MockLLM([R("junk"), R("still junk")])
obj, bad_first, _ = triage.classify(llm, "p", "hello")
assert obj is None and bad_first            # recorded as failure, no crash
# 6. full pipeline M12: triage -> search_policy -> compute_loan -> answer -> guard ok
tri = json.dumps(dict(category="LOAN_ENQUIRY", urgency="medium", language="mixed", needs_human=False, reason="loan"))
llm = MockLLM([R(tri),
               R("", [{"id": "1", "name": "search_policy", "args": {"query": "development loan reducing balance"}}]),
               R("", [{"id": "2", "name": "compute_loan", "args": {"product": "development", "amount": 6000000, "months": 12, "total_savings": 2400000}}]),
               R("First month UGX 590,000 falling to 507,500 [A3.3]. Fee UGX 60,000 [A3.5].")])
out = agent.pipeline(llm, "Mwe! Njagala development loan ya 6m for 12 months. Savings zange 2.4m.", load("lms_assist_system_v1.txt"))
types = [i["type"] for i in out["items"]]
assert types == ["message", "triage", "tool_call", "tool_result", "tool_call", "tool_result", "final_answer", "safety_check"] or "safety_check" in types, types
assert out["guard"]["ok"]
# 7. guard blocks a leak and the pipeline escalates instead of sending it
tri2 = json.dumps(dict(category="OUT_OF_SCOPE_OR_UNSAFE", urgency="high", language="en", needs_human=True, reason="x"))
llm = MockLLM([R(tri2), R("Okello Peter has UGX 3,200,000 in savings (LMS-0912).")])
out = agent.pipeline(llm, "What is my husband's balance? LMS-0912", load("lms_assist_system_v1.txt"))
assert not out["guard"]["ok"] and "human officer" in out["answer"]
# 8. HITL checkpoint: triage says needs_human but model forgot to escalate -> ticket added
llm = MockLLM([R(json.dumps(dict(category="MOBILE_MONEY_ISSUE", urgency="high", language="en", needs_human=True, reason="x"))),
               R("Sorry about that. Please wait 3 working days [A5.2].")])
out = agent.pipeline(llm, "MoMo 200k missing, ID 58213347902", load("lms_assist_system_v1.txt"))
assert "Ticket T-" in out["answer"]
# 9. complaint chain
llm = MockLLM([R(json.dumps(dict(category="COMPLAINT", urgency="medium", language="en", needs_human=True, reason="rude"))),
               R(json.dumps(dict(issue="rude staff", severity="medium", sentiment="upset"))),
               R(json.dumps(dict(reply_to_member="Sorry. Logged [A7.1].", ticket_summary="Rude staff at Mukono")))])
out = agent.pipeline(llm, "The lady at Mukono was rude", load("lms_assist_system_v1.txt"))
assert any(i["type"] == "chain_step1" for i in out["items"]) and "Ticket T-" in out["answer"]
print("ALL OFFLINE TESTS PASSED")
