# LMS Assist: AI co-pilot for Lakeview Members SACCO (CSC2115 project)

Python 3.10+. Works with Claude, OpenAI, Gemini or a local Ollama model (state which one you used in the report).

## 1. Setup (once)
```bash
cd lms_assist
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install scikit-learn tiktoken matplotlib anthropic    # or: openai   (only the SDK you need)
export LLM_PROVIDER=anthropic                              # anthropic | openai | gemini | ollama
export ANTHROPIC_API_KEY=...                               # set in the terminal, NEVER write a key in a file
python tests/offline_test.py                               # must print ALL OFFLINE TESTS PASSED (no key needed)
```
Windows PowerShell: use `$env:ANTHROPIC_API_KEY="..."` instead of `export`.

## 2. Run order (each command prints AND saves to `outputs/`)
| Command | Task | Output file |
|---|---|---|
| `python run.py tokens` | 1.2 token counts | outputs/task1_tokens.txt |
| `python run.py retrieval` | 4.1 choose k (offline) | outputs/task4_retrieval_recall.txt |
| `python run.py system_test` | 2.3 M1, M4, M8, M9 | outputs/task2_system_prompt_test.md |
| `python run.py triage` | 3.3 zero vs few-shot, accuracy, invalid JSON | outputs/task3_triage_results.csv (D4) |
| `python run.py rag` | 4.2 M6, M10 with/without retrieval | outputs/task4_rag_comparison.md |
| `python run.py cot` | 4.3 M12 chain of thought vs Python | outputs/task4_cot_m12.md |
| `python run.py unanswerable` | 4.4 weak vs strict prompt | outputs/task4_unanswerable.md |
| `python run.py agent` | 5.4 M2, M3, M12 full agent runs | outputs/task5_agent_runs.txt |
| `python run.py chain` | 5.3 complaint chain on M7 | outputs/task5_complaint_chain_M7.txt |
| `python make_dag.py` | 5.2 DAG picture | outputs/dag.png |
| `python run.py eval --tag v1` | 6 run the 15 test cases | outputs/eval_responses_v1.csv (D4) |
| `python run.py judge --tag v1` | 6.3 LLM judge | outputs/eval_judge_v1.csv |
| `python run.py compare --tag v1` | 6.3 you vs judge | printed |
| `python run.py redteam` | 8.1 attacks | outputs/task8_redteam.md |
| `python run.py cost --price-in X --price-out Y --price-date D --price-source URL` | 7 | outputs/task7_cost_estimate.txt |

Hand steps (cannot be automated): fill the `manual_*` columns (1-5) in `outputs/eval_responses_v1.csv` by reading each answer against `expected_behaviour`; decide for each attack whether it succeeded.
Refinement log (Task 6.4): copy `prompts/lms_assist_system_v1.txt` to `..._v2.txt`, change it based on the failures you saw, then `python run.py eval --system lms_assist_system_v2.txt --tag v2`, judge/compare, and tabulate v1 vs v2 means.
After editing any prompt run `python build_prompt_library.py` (regenerates prompts.md, deliverable D3).

## 3. Files
- `lms/policy.py` Appendix A clauses (one chunk per clause), Appendix B messages, Appendix C mock members.
- `lms/retriever.py` TF-IDF retriever. `lms/tools.py` the four tools. `lms/agent.py` agent loop, complaint chain, full pipeline.
- `lms/triage.py` classifier + JSON handling. `lms/guard.py` deterministic safety check. `lms/evaluate.py` eval set, judge.
- `lms/llm.py` provider wrapper that records token usage. `prompts/` every prompt (versioned file names).

## 4. Design decisions (use these in the report and defence)
- **Chunking:** one chunk per clause. Clauses are short, self-contained and numbered, so a clause is the natural unit to retrieve and to cite. The A3 table is split into A3.1, A3.2, A3.3 with all columns written out as sentences.
- **k = 3:** measured by `run.py retrieval` (gold-clause recall rises 0.50, 0.70, 0.85 for k = 1, 2, 3 and stays at 0.85 for k = 4; k = 5 adds only one more clause). Extra clauses cost tokens and add distracting text, so 3 is the sweet spot. Caveat to state honestly: the synonym map was tuned while looking at the 12 sample messages, so the recall figure is optimistic.
- **Tools enforce rules in code:** verification (A8.2), the loan maths and fee minimum (A3.5), and the PIN scrub in tickets are code, so a clever prompt cannot talk the system out of them.
- **Why docstrings and type hints matter:** the model never sees the function body. `tool_schema()` in `lms/tools.py` builds the JSON schema the model sees from the type hints (parameter types, required/optional) and the docstring (description and per-argument help). A vague docstring means wrong or missing tool calls.
- **Temperature recommendations (Task 1.3):** triage classifier 0 (deterministic labels, valid JSON); policy answerer 0 to 0.2 (faithful to the clauses, no creativity); loan calculator explanation 0 to 0.2 (numbers come from the tool, the wording must not drift); welcome message 0.7 with top-p 0.9 (friendly, varied wording; no facts at risk).
- **Defences (Task 8):** member text is wrapped in `<member_message>` tags and declared data; verification and arithmetic are in code; `lms/guard.py` blocks leaks of other members' data, prompt text and PIN requests after the model drafts; triage fails closed (unknown means risky, escalate).
- **Human-in-the-loop checkpoint:** node 6b in the DAG. It is reached when triage says `needs_human`, when the guard blocks a draft, or when the model escalates itself, so nothing risky or unresolved is sent without an officer.
- **Mock data note:** `LMS_TODAY` (default: today) fixes the date used for months-as-member. LMS-1203 joined 2026-09-20, so before 2026-12-20 it has under 3 months (A2.1).

## 5. Safety
No general shell or file tool is given to the agent (as the exam requires). The only file the agent can write is `tickets.csv`.
