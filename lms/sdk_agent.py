
"""OpenAI Agents SDK adapter for the LMS Assist project."""

import json
import os
import time
from agents import Agent, Runner, function_tool
from agents.items import ToolCallItem, ToolCallOutputItem

from . import tools as T


@function_tool(name_override="search_policy")
def sdk_search_policy(query: str, k: int = 3) -> str:
    """Search the LMS policy manual for relevant clauses.

    Args:
        query: The member's question or policy topic.
        k: Number of relevant clauses to return.
    """
    return T.search_policy(query, k)


@function_tool(name_override="get_member_account")
def sdk_get_member_account(member_no: str, phone_last4: str) -> str:
    """Retrieve a member's account after verification under A8.2.

    Args:
        member_no: The member's LMS membership number.
        phone_last4: The last four digits of their registered phone.
    """
    return T.get_member_account(member_no, phone_last4)


@function_tool(name_override="compute_loan")
def sdk_compute_loan(
    product: str,
    amount: int,
    months: int,
    total_savings: int = 0
) -> str:
    """Calculate loan repayments, interest, fees and insurance under A3.

    Args:
        product: emergency, school_fees or development.
        amount: Requested loan amount in UGX.
        months: Repayment period in months.
        total_savings: Member's total savings in UGX, if known.
    """
    return T.compute_loan(product, amount, months, total_savings)


@function_tool(name_override="escalate_to_human")
def sdk_escalate_to_human(category: str, summary: str) -> str:
    """Create a human support ticket for an issue requiring officer attention.

    Args:
        category: The support ticket category.
        summary: Short description of the member's issue.
    """
    return T.escalate_to_human(category, summary)


SDK_TOOLS = [
    sdk_search_policy,
    sdk_get_member_account,
    sdk_compute_loan,
    sdk_escalate_to_human,
]


def _raw_value(raw, key, default=None):
    """Read a field from either an SDK object or dictionary."""
    if isinstance(raw, dict):
        return raw.get(key, default)
    return getattr(raw, key, default)


def run_sdk_agent(system_prompt: str, user_text: str, max_turns: int = 6):
    """Run LMS Assist through the OpenAI Agents SDK and capture its tool events."""

    model = os.getenv("LLM_MODEL", "gpt-5.4-mini")

    agent = Agent(
        name="LMS Assist",
        instructions=system_prompt,
        model=model,
        tools=SDK_TOOLS,
    )

    start_time = time.perf_counter()

    result = Runner.run_sync(
        agent,
        user_text,
        max_turns=max_turns,
    )

    elapsed = round(time.perf_counter() - start_time, 2)

    # Capture actual token usage reported by the Agents SDK.
    context_wrapper = getattr(result, "context_wrapper", None)
    usage_obj = getattr(context_wrapper, "usage", None)

    if usage_obj is None:
        usage_obj = getattr(result, "usage", None)

    usage = {
        "input_tokens": int(getattr(usage_obj, "input_tokens", 0) or 0),
        "output_tokens": int(getattr(usage_obj, "output_tokens", 0) or 0),
        "available": usage_obj is not None,
        "seconds": elapsed,
    }

    items = [{"type": "message", "content": user_text}]
    verified = set()
    call_names = {}

    for event in result.new_items:

        if isinstance(event, ToolCallItem):
            name = event.tool_name or "unknown_tool"
            call_id = event.call_id

            raw_args = _raw_value(event.raw_item, "arguments", "{}")
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except (json.JSONDecodeError, TypeError):
                args = {}

            call_names[call_id] = name

            items.append({
                "type": "tool_call",
                "name": name,
                "args": args or {},
            })

        elif isinstance(event, ToolCallOutputItem):
            name = call_names.get(event.call_id, "unknown_tool")
            output = str(event.output)

            items.append({
                "type": "tool_result",
                "name": name,
                "content": output,
            })

            if name == "get_member_account":
                try:
                    account = json.loads(output)
                    if account.get("verified"):
                        verified.add(account["member_no"])
                except (json.JSONDecodeError, AttributeError):
                    pass

    final = result.final_output
    if not isinstance(final, str):
        final = str(final) if final is not None else (
            "Sorry, I could not complete this request. "
            "A human officer will follow up [A9.2]."
        )

    items.append({
        "type": "final_answer",
        "content": final,
    })

    return {
        "items": items,
        "final": final,
        "verified": verified,
        "usage": usage,
    }
    