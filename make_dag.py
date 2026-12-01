"""Draws the Task 5.2 workflow DAG -> outputs/dag.png  (python make_dag.py)"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(11, 5.2)); ax.axis("off"); ax.set_xlim(0, 11); ax.set_ylim(0, 5.2)
def box(x, y, w, h, text, fc="#e8eef7", ec="#335", bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.08", fc=fc, ec=ec, lw=1.4))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=8.5, fontweight="bold" if bold else "normal")
def arrow(x1, y1, x2, y2, label=""):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", lw=1.3, color="#333"))
    if label: ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, label, fontsize=7.5, ha="center", color="#555")
box(0.1, 2.2, 1.4, 0.8, "1. Member\nmessage in")
box(1.9, 2.2, 1.5, 0.8, "2. TRIAGE\n(few-shot JSON)", fc="#fff3cd")
box(4.0, 3.7, 1.9, 0.8, "3a. Complaint chain\nstep 1 summary ->\nstep 2 reply+ticket", fc="#e2f0d9")
box(4.0, 2.2, 1.9, 0.8, "3b. Agent loop:\nretrieve / tool calls", fc="#e2f0d9")
box(4.0, 0.6, 1.9, 0.9, "tools: search_policy,\nget_member_account (A8.2),\ncompute_loan, escalate", fc="#f0f0f0")
box(6.4, 2.2, 1.5, 0.8, "4. Draft answer")
box(8.2, 2.2, 1.3, 0.8, "5. SAFETY\nCHECK (code)", fc="#fde0dd")
box(9.8, 3.4, 1.1, 0.8, "6a. Reply\nto member", fc="#d9ead3")
box(9.1, 0.6, 1.8, 1.2, "6b. HUMAN-IN-THE-LOOP\nescalate_to_human\n(ticket for an officer)", fc="#f4cccc", bold=True)
arrow(1.5, 2.6, 1.9, 2.6); arrow(3.4, 2.7, 4.0, 4.0, "COMPLAINT"); arrow(3.4, 2.6, 4.0, 2.6, "other")
arrow(4.95, 2.2, 4.95, 1.5); arrow(5.9, 2.6, 6.4, 2.6); arrow(7.9, 2.6, 8.2, 2.6)
arrow(5.9, 4.1, 9.8, 3.9, "reply + ticket")
arrow(9.5, 3.0, 10.1, 3.4, "")
ax.text(10.15, 3.1, "pass", fontsize=7.5, color="#555"); arrow(8.85, 2.2, 9.6, 1.8, "")
ax.text(8.4, 1.75, "fail or\nneeds_human", fontsize=7.5, color="#555")
ax.text(5.5, 5.0, "LMS Assist workflow (directed acyclic graph): HITL checkpoint = node 6b, reached after the safety check or when triage says needs_human",
        ha="center", fontsize=9, fontweight="bold")
plt.tight_layout(); plt.savefig("outputs/dag.png", dpi=200)
print("saved outputs/dag.png")
