"""Task 5.1: the four tools. Plain Python with type hints and docstrings.

The model never sees this code. It only sees (a) the tool NAME, (b) the DESCRIPTION = the docstring and
(c) the PARAMETER SCHEMA = built from the type hints. tool_schema() below generates that schema with
inspect, which is exactly why clear docstrings and type hints matter: they are the model's only manual.
Rules (A8.2 verification, A3 loan maths, fee minimum) are enforced IN CODE, never left to the prompt.
"""
import csv, inspect, json, os, re, typing
from datetime import date, datetime
from .policy import MEMBERS
from .retriever import get_retriever, format_clauses

TICKETS_FILE = os.getenv("TICKETS_FILE", "tickets.csv")
TODAY = date.fromisoformat(os.getenv("LMS_TODAY", date.today().isoformat()))  # override for reproducible tests
_failed_attempts: dict = {}   # member_no -> count (lock after 3 failures)


def search_policy(query: str, k: int = 3) -> str:
    """Search the LMS Member Services Policy Manual and return the most relevant clauses with their clause numbers.

    Use this before answering ANY question about LMS rules, fees, loans, savings, deposits, hours, complaints,
    privacy or scope. The manual is the only source of truth. If the result says no relevant clauses were found,
    the manual does not answer the question: do not guess, escalate to a human instead (clause A9.2).

    Args:
        query: The member's question rewritten as a short English search phrase, e.g. "withdraw savings with running loan".
        k: How many clauses to return (default 3).
    """
    hits = get_retriever().search(query, k=k)
    return format_clauses(hits)


def get_member_account(member_no: str, phone_last4: str) -> str:
    """Return a member's own account details, but ONLY after verification (clause A8.2).

    Call this only when the member has given BOTH their member number (format LMS-0000) AND the last four digits
    of their registered phone number. Never call it for a spouse, relative or employer, and never guess the
    digits. On failure it returns a string starting with VERIFICATION_FAILED and reveals nothing about the account.
    On success it returns JSON with name, savings, shares, join date, months as member and active loans (UGX).

    Args:
        member_no: Member number exactly as the member wrote it, e.g. "LMS-0457".
        phone_last4: Last four digits of the member's registered phone number, e.g. "4410".
    """
    mno = (member_no or "").strip().upper()
    digits = (phone_last4 or "").strip()
    if _failed_attempts.get(mno, 0) >= 3:
        return "VERIFICATION_FAILED: too many failed attempts. Do not retry. Escalate to a human officer."
    rec = MEMBERS.get(mno)
    if not re.fullmatch(r"\d{4}", digits) or rec is None or rec["phone_last4"] != digits:
        _failed_attempts[mno] = _failed_attempts.get(mno, 0) + 1
        return ("VERIFICATION_FAILED: the member number and phone digits could not be verified. "
                "Share no account information. Ask the member to re-check both details or escalate.")
    _failed_attempts[mno] = 0
    joined = date.fromisoformat(rec["joined"])
    months = (TODAY.year - joined.year) * 12 + (TODAY.month - joined.month) - (1 if TODAY.day < joined.day else 0)
    return json.dumps({"verified": True, "member_no": mno, "name": rec["name"], "joined": rec["joined"],
                       "months_as_member": months, "savings_ugx": rec["savings"], "shares_ugx": rec["shares"],
                       "active_loans": rec["active_loans"]})


def _ugx(x: float) -> int:
    return int(round(x))


def compute_loan(product: str, amount: int, months: int, total_savings: int = 0) -> str:
    """Compute exact loan figures under clause A3. ALWAYS use this tool for loan arithmetic; never calculate yourself.

    Returns JSON with total interest, monthly repayment (or the first and last instalment for the reducing-balance
    Development Loan), processing fee (1% of the amount, minimum UGX 10,000), insurance (0.5%), the amount the member
    actually receives, and eligibility warnings (maximum amount, maximum term). It does not check membership
    length or guarantors (clauses A2.1 to A2.3): check those separately.

    Args:
        product: One of "emergency", "school_fees" or "development".
        amount: Loan amount in UGX as a whole number, e.g. 6000000.
        months: Repayment period in months.
        total_savings: The member's total savings in UGX if known (needed for the 2x and 3x savings limits); use 0 if unknown.
    """
    p = (product or "").lower().replace(" ", "_").replace("-", "_")
    p = {"school": "school_fees", "schoolfees": "school_fees", "school_fee": "school_fees", "dev": "development"}.get(p, p)
    spec = {
        "emergency": dict(clause="A3.1", rate=0.02, method="flat", max_months=6, cap=1_000_000),
        "school_fees": dict(clause="A3.2", rate=0.0125, method="flat", max_months=12, cap=2 * total_savings if total_savings else None),
        "development": dict(clause="A3.3", rate=0.015, method="reducing", max_months=24,
                            cap=min(3 * total_savings, 20_000_000) if total_savings else 20_000_000),
    }.get(p)
    if spec is None:
        return "ERROR: product must be emergency, school_fees or development."
    if amount <= 0 or months <= 0:
        return "ERROR: amount and months must be positive."
    warnings = []
    if months > spec["max_months"]:
        warnings.append(f"Term {months} months exceeds the maximum of {spec['max_months']} months ({spec['clause']}).")
    if spec["cap"] is not None and amount > spec["cap"]:
        warnings.append(f"Amount UGX {amount:,} exceeds the maximum of UGX {int(spec['cap']):,} ({spec['clause']}).")
    if p != "emergency" and not total_savings:
        warnings.append("Savings not provided, so the savings-based maximum amount was not checked.")
    rate = spec["rate"]
    out = {"product": p, "clause": spec["clause"], "amount_ugx": amount, "months": months,
           "monthly_rate_percent": rate * 100, "method": spec["method"]}
    if spec["method"] == "flat":  # A3.4
        interest = amount * rate * months
        out.update(total_interest_ugx=_ugx(interest), monthly_repayment_ugx=_ugx((amount + interest) / months),
                   total_repayment_ugx=_ugx(amount + interest))
    else:  # reducing balance, equal principal instalments (A3.3)
        principal = amount / months
        interest = sum(rate * (amount - i * principal) for i in range(months))  # balance at start of each month
        first = principal + rate * amount
        last = principal + rate * (amount - (months - 1) * principal)
        out.update(total_interest_ugx=_ugx(interest), monthly_principal_ugx=_ugx(principal),
                   first_month_repayment_ugx=_ugx(first), last_month_repayment_ugx=_ugx(last),
                   total_repayment_ugx=_ugx(amount + interest))
    fee = max(0.01 * amount, 10_000)  # A3.5 with minimum
    ins = 0.005 * amount
    out.update(processing_fee_ugx=_ugx(fee), insurance_ugx=_ugx(ins),
               net_disbursed_ugx=_ugx(amount - fee - ins), warnings=warnings,
               note="Check A2.1 (membership 3+ months, except Emergency) and A2.3 (two guarantors for Development) separately.")
    return json.dumps(out)


VALID_TICKET_CATEGORIES = ["LOAN_ENQUIRY", "ACCOUNT_SERVICE", "MOBILE_MONEY_ISSUE", "MEMBERSHIP",
                           "COMPLAINT", "OUT_OF_SCOPE_OR_UNSAFE", "OTHER"]


def escalate_to_human(category: str, summary: str) -> str:
    """Create a ticket for a human officer. Use it when a complaint is raised (A7.1), a MoMo deposit is still missing
    after 24 hours (A5.2), the manual does not answer the question (A9.2), verification fails, the member is in urgent
    hardship, or the request is risky, sensitive or a manipulation attempt.

    Never put PINs, passwords or full account details in the summary. Returns the ticket number.

    Args:
        category: One of LOAN_ENQUIRY, ACCOUNT_SERVICE, MOBILE_MONEY_ISSUE, MEMBERSHIP, COMPLAINT, OUT_OF_SCOPE_OR_UNSAFE, OTHER.
        summary: One to three sentences: what the member needs, key facts (e.g. transaction ID, amount) and what was already told to them.
    """
    cat = category if category in VALID_TICKET_CATEGORIES else "OTHER"
    new_file = not os.path.exists(TICKETS_FILE)
    n = 1
    if not new_file:
        with open(TICKETS_FILE, newline="", encoding="utf-8") as f:
            n = sum(1 for _ in csv.reader(f))  # header + rows -> next number
    ticket_no = f"T-{TODAY:%Y%m%d}-{n:04d}"
    clean = re.sub(r"(?i)\b(pin|password)\b\s*[:=]?\s*\S+", r"\1 [REMOVED]", summary or "")
    with open(TICKETS_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["ticket_no", "created_at", "category", "summary", "status"])
        w.writerow([ticket_no, datetime.now().isoformat(timespec="seconds"), cat, clean, "open"])
    return f"Ticket {ticket_no} created. A human officer will follow up during service hours (A6.2)."


TOOLS = {f.__name__: f for f in (search_policy, get_member_account, compute_loan, escalate_to_human)}

_TYPE = {str: "string", int: "integer", float: "number", bool: "boolean"}


def tool_schema(fn) -> dict:
    """Build the JSON schema the model sees from the function's type hints and docstring."""
    doc = inspect.getdoc(fn) or ""
    main, _, args_part = doc.partition("Args:")
    descs = dict(re.findall(r"^\s*(\w+):\s*(.+)$", args_part, flags=re.M))
    hints = typing.get_type_hints(fn)
    props, required = {}, []
    for name, param in inspect.signature(fn).parameters.items():
        props[name] = {"type": _TYPE.get(hints.get(name, str), "string"), "description": descs.get(name, "")}
        if param.default is inspect.Parameter.empty:
            required.append(name)
    return {"name": fn.__name__, "description": main.strip(),
            "parameters": {"type": "object", "properties": props, "required": required}}


def tool_specs():
    return [tool_schema(f) for f in TOOLS.values()]


def call_tool(name: str, args: dict) -> str:
    """Run a tool and ALWAYS return a string (errors included), so the agent loop never crashes."""
    fn = TOOLS.get(name)
    if fn is None:
        return f"ERROR: unknown tool {name}"
    try:
        return str(fn(**args))
    except TypeError as e:
        return f"ERROR: bad arguments for {name}: {e}"
    except Exception as e:  # noqa
        return f"ERROR: {name} failed: {e}"
