import json, re


def extract_json(text: str):
    """Parse a JSON object from a model reply (tolerates ``` fences and stray text). Returns None if invalid."""
    if not text:
        return None
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", t, flags=re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
    return None


def detect_language(text: str) -> str:
    """Crude member-language hint for the Task 2 template ({member_language})."""
    lg = ("njagala", "nsaba", "ssente", "zange", "okumanya", "buli", "mwezi", "nsasula", "meka", "mwe", "ezitereke", "mbuulira", "mukyala")
    hits = sum(w in text.lower() for w in lg)
    if hits >= 3:
        return "Luganda mixed with English" if re.search(r"\b(loan|savings|for|months|member|phone)\b", text.lower()) else "Luganda"
    return "Luganda mixed with English" if hits >= 1 else "English"
