"""Task 4.1 retriever: one chunk per clause, TF-IDF keyword search (scikit-learn).

Why one chunk per clause: every clause is a short, self-contained, numbered rule, so a clause is the
natural unit to retrieve AND to cite (the exam requires the clause number in every answer).
Why TF-IDF: the manual is tiny and uses the same words members use (loan, school fees, MoMo, withdraw),
so keyword search is transparent, free, instant and easy to explain. A small synonym map bridges everyday
wording (borrow -> loan, kid -> school) and Luganda/English code-switching terms.
"""
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .policy import CLAUSES

# everyday words members use -> words the manual uses (query expansion, applied to the query only)
SYNONYMS = {
    "borrow": "loan maximum amount", "borrowing": "loan", "lend": "loan", "credit": "loan",
    "kid": "school fees", "kids": "school fees", "child": "school fees", "tuition": "school fees",
    "momo": "mobile money mtn airtel deposit", "airtel": "mobile money deposit", "mtn": "mobile money deposit",
    "sent": "deposit", "paid": "deposit", "reflect": "reflected", "missing": "reflected",
    "withdraw": "withdrawn savings", "withdrawal": "withdrawn savings", "take out": "withdrawn savings",
    "balance": "account information verified member number", "statement": "",
    "husband": "spouses relatives account holder", "wife": "spouses relatives account holder",
    "spouse": "spouses relatives account holder", "brother": "relatives account holder",
    "join": "membership fee share capital ugandan resident national id may join", "joining": "membership fee share capital ugandan resident national id may join", "joined": "member membership months before applying",
    "rude": "complaint", "complain": "complaint", "angry": "complaint",
    "vote": "political advice", "party": "political advice", "politics": "political advice",
    "hospital": "medical advice emergency loan", "tablets": "medical advice", "medicine": "medical advice",
    "doctor": "medical advice", "lawyer": "legal advice", "court": "legal advice",
    "pin": "pin password", "password": "pin password",
    "ssente": "savings", "zange": "", "ezitereke": "savings", "buli": "", "mwezi": "monthly",
    "nsasula": "monthly repayment fee insurance", "meka": "", "phone": "registered phone number last four digits verified member number", "member": "verified member number", "njagala": "", "nsaba": "", "okumanya": "",
    "ya": "", "mwe": "", "m": "million",
}


def expand(query: str) -> str:
    words = re.findall(r"[a-zA-Z0-9\-']+", query.lower())
    extra = [SYNONYMS[w] for w in words if w in SYNONYMS and SYNONYMS[w]]
    return query + " " + " ".join(extra)


class PolicyRetriever:
    def __init__(self, clauses=CLAUSES):
        self.clauses = clauses
        docs = [f"{cid} {section} {text}" for cid, section, text in clauses]
        self.vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        self.matrix = self.vec.fit_transform(docs)

    def search(self, query: str, k: int = 3, min_score: float = 0.05):
        q = self.vec.transform([expand(query)])
        scores = cosine_similarity(q, self.matrix)[0]
        order = scores.argsort()[::-1][:k]
        return [(self.clauses[i][0], self.clauses[i][2], float(scores[i])) for i in order if scores[i] >= min_score]


_default = None


def get_retriever() -> PolicyRetriever:
    global _default
    if _default is None:
        _default = PolicyRetriever()
    return _default


def format_clauses(hits) -> str:
    if not hits:
        return "(no relevant clauses found)"
    return "\n".join(f"[{cid}] {text}" for cid, text, _ in hits)
