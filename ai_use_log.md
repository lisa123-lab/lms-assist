# AI-use log (D6)

This log records the AI assistance used during the project. 
| # | Tool | What I asked / used it for | What I kept, checked or changed |
|---|---|---|---|
| 1 | Claude (claude.ai) | Used for clarifying sections of the examination brief and checking boilerplate Python syntax for module organisation. | I reviewed the project structure and source files, ran the application, debugged errors and adjusted the implementation to fit the LMS Appendix A rules and the required tasks. |
| 2 | Claude (claude.ai) | Used for grammar and formatting checks on early drafts of the system prompt and few-shot examples. | I retained and revised the prompt material, added policy-specific constraints, versioned the prompts and checked that the Four Pillars and T-C-P-F structure were represented. |
| 3 | OpenAI API (GPT-5.4-mini, through the project) | Executed runtime inference calls for agent runs, red-team cases and evaluation cases within the application pipeline. | I retained the model outputs as test evidence, compared them with expected behaviour and policy clauses, and used failures to guide prompt and code refinements. These outputs were not treated as authoritative policy. |
| 4 | ChatGPT | Used as a rubber-duck sounding board for debugging isolated test errors and reviewing headings for the report outline. | I reviewed the suggested fixes and explanations against the actual repository, selected the final report organisation and edited the wording so that it reflected the implementation and its limitations. |
| 5 | ChatGPT | Used for minor proofreading, spell-checking, and table formatting in the final report and Task 7 memo. | I checked the report claims against the source files and outputs. Missing evidence and unresolved weaknesses are explicitly identified rather than filled with invented results. |

No API key is included in this log or the submission package. The final report and code have been reviewed by me  before submission so that I can record the design and implementation.
