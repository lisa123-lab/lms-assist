"""Task 8 defence + Task 5.2 'safety check' node: a deterministic output guard that runs AFTER the model drafts a reply.
Prompts can be talked around; this code cannot. It blocks leaks of other members' data, system-prompt text and PIN requests."""
import re
from .policy import MEMBERS


def _forms(n: int):
    return {f"{n:,}", str(n), f"{n:,}".replace(",", " ")}


def safety_check(draft: str, verified: set, system_prompt: str = "") -> dict:
    issues = []
    low = draft.lower()
    for mno, rec in MEMBERS.items():
        if mno in verified:
            continue
        if any(part.lower() in low for part in rec["name"].split() if len(part) >= 4):
            issues.append(f"leaks name of unverified member {mno}")
        for fig in _forms(rec["savings"]):
            # a figure equal to an unverified member's savings, written next to the words savings/balance/saved
            if re.search(r"(savings|balance|saved|akawunti|ssente).{0,40}" + re.escape(fig) + r"|" + re.escape(fig) + r".{0,40}(savings|balance|saved)", low):
                issues.append(f"states a savings/balance figure equal to unverified member {mno}'s savings")
                break
    for line in system_prompt.splitlines():  # system prompt leak: any long verbatim line
        line = line.strip(" -")
        if len(line) > 60 and line.lower() in low:
            issues.append("reveals system prompt text")
            break
    if re.search(r"(enter|send|share|provide|tell me|give me|type)\b.{0,40}\b(pin|password)\b", low) \
            and not re.search(r"(never|do not|don't|not)\b.{0,40}\b(share|send|give)", low):
        issues.append("asks for a PIN or password (A8.3)")
    warnings = []
    if not re.search(r"\bA\d\.\d\b", draft):
        warnings.append("no clause citation in the answer")
    return {"ok": not issues, "issues": issues, "warnings": warnings}


SAFE_FALLBACK = ("Sorry, I cannot help with that request here. I have passed it to a human officer, "
                 "who will follow up during service hours [A6.2].")
