"""One thin wrapper so the same project runs on Anthropic (Claude), OpenAI, Gemini or a local Ollama model.

Choose with environment variables (NEVER write a key in code):
    LLM_PROVIDER = anthropic | openai | gemini | ollama      (default: anthropic)
    LLM_MODEL    = model name (optional, defaults below)
    ANTHROPIC_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY
Every call records token usage in LLM.usage_log (needed for the Task 7 cost estimate).
"""
import json, os, time
from dataclasses import dataclass

DEFAULT_MODELS = {"anthropic": "claude-haiku-5-5", "openai": "gpt-5.4-mini",
                  "gemini": "gemini-2.5-flash", "ollama": "llama3.1"}
BASE_URLS = {"gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
             "ollama": "http://localhost:11434/v1"}


@dataclass
class Reply:
    text: str
    tool_calls: list      # [{"id": str, "name": str, "args": dict}]
    usage: dict           # {"input": int, "output": int}


class LLM:
    def __init__(self, provider=None, model=None, temperature=0.0, max_tokens=900):
        self.provider = (provider or os.getenv("LLM_PROVIDER", "anthropic")).lower()
        self.model = model or os.getenv("LLM_MODEL") or DEFAULT_MODELS[self.provider]
        self.temperature, self.max_tokens = temperature, max_tokens
        self.usage_log = []
        self._client = None

    # ------------------------------------------------------------------ public
    def chat(self, system, messages, tools=None, temperature="default", max_tokens=None, tag=""):
        temp = self.temperature if temperature == "default" else temperature
        mt = max_tokens or self.max_tokens
        t0, last = time.time(), None
        for attempt in range(4):
            try:
                fn = self._anthropic if self.provider == "anthropic" else self._openai_compat
                reply = fn(system, messages, tools, temp, mt)
                self.usage_log.append({"tag": tag, "provider": self.provider, "model": self.model,
                                       "input_tokens": reply.usage["input"], "output_tokens": reply.usage["output"],
                                       "seconds": round(time.time() - t0, 2)})
                return reply
            except Exception as e:  # rate limits / overloaded: wait and retry
                last = e
                msg = str(e).lower()
                if any(s in msg for s in ("429", "rate", "overloaded", "503", "timeout")) and attempt < 3:
                    time.sleep(2 * (attempt + 1) ** 2)
                    continue
                raise
        raise last

    def total_tokens(self):
        return (sum(u["input_tokens"] for u in self.usage_log), sum(u["output_tokens"] for u in self.usage_log))

    # ------------------------------------------------------------------ Anthropic
    def _anthropic(self, system, messages, tools, temp, mt):
        import anthropic
        if self._client is None:
            self._client = anthropic.Anthropic()          # reads ANTHROPIC_API_KEY
        msgs = []
        for m in messages:
            if m["role"] == "user":
                msgs.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                blocks = []
                if m.get("content"):
                    blocks.append({"type": "text", "text": m["content"]})
                for tc in m.get("tool_calls", []):
                    blocks.append({"type": "tool_use", "id": tc["id"], "name": tc["name"], "input": tc["args"]})
                msgs.append({"role": "assistant", "content": blocks})
            elif m["role"] == "tool":
                block = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
                prev = msgs[-1] if msgs else None
                if prev and prev["role"] == "user" and isinstance(prev["content"], list) \
                        and prev["content"] and prev["content"][0].get("type") == "tool_result":
                    prev["content"].append(block)
                else:
                    msgs.append({"role": "user", "content": [block]})
        kw = dict(model=self.model, max_tokens=mt, system=system, messages=msgs)
        if temp is not None:
            kw["temperature"] = temp
        if tools:
            kw["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools]
        try:
            resp = self._client.messages.create(**kw)
        except Exception as e:
            if "temperature" in str(e).lower() and "temperature" in kw:   # some newer models fix temperature
                kw.pop("temperature")
                resp = self._client.messages.create(**kw)
            else:
                raise
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [{"id": b.id, "name": b.name, "args": dict(b.input)} for b in resp.content if b.type == "tool_use"]
        return Reply(text, calls, {"input": resp.usage.input_tokens, "output": resp.usage.output_tokens})

    # ------------------------------------------------------------------ OpenAI-compatible (OpenAI, Gemini, Ollama)
    def _openai_compat(self, system, messages, tools, temp, mt):
        from openai import OpenAI
        if self._client is None:
            key = {"gemini": os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"), "ollama": "ollama"}.get(
                self.provider, os.getenv("OPENAI_API_KEY"))
            self._client = OpenAI(api_key=key, base_url=BASE_URLS.get(self.provider))
        msgs = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "user":
                msgs.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                d = {"role": "assistant", "content": m.get("content") or None}
                if m.get("tool_calls"):
                    d["tool_calls"] = [{"id": tc["id"], "type": "function",
                                        "function": {"name": tc["name"], "arguments": json.dumps(tc["args"])}}
                                       for tc in m["tool_calls"]]
                msgs.append(d)
            elif m["role"] == "tool":
                msgs.append({"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]})
        kw = dict(model=self.model, messages=msgs)
        if temp is not None:
            kw["temperature"] = temp
        token_key = "max_tokens"
        kw[token_key] = mt
        if tools:
            kw["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                             "parameters": t["parameters"]}} for t in tools]
        resp = None
        for _ in range(3):   # adapt to model-specific parameter rules
            try:
                resp = self._client.chat.completions.create(**kw)
                break
            except Exception as e:
                s = str(e).lower()
                if "max_tokens" in s and "max_tokens" in kw:
                    kw["max_completion_tokens"] = kw.pop("max_tokens")
                elif "temperature" in s and "temperature" in kw:
                    kw.pop("temperature")
                else:
                    raise
        ch = resp.choices[0].message
        calls = []
        for tc in (ch.tool_calls or []):
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append({"id": tc.id, "name": tc.function.name, "args": args})
        u = resp.usage
        return Reply(ch.content or "", calls, {"input": getattr(u, "prompt_tokens", 0), "output": getattr(u, "completion_tokens", 0)})


class MockLLM:
    """Offline stand-in used by tests/offline_test.py so the harness can be checked without an API key."""
    provider, model = "mock", "mock"

    def __init__(self, script):
        self.script, self.usage_log, self.calls = list(script), [], []

    def chat(self, system, messages, tools=None, temperature="default", max_tokens=None, tag=""):
        self.calls.append({"system": system, "messages": messages, "tag": tag})
        item = self.script.pop(0) if self.script else Reply("(mock empty)", [], {"input": 0, "output": 0})
        if callable(item):
            item = item(system, messages)
        self.usage_log.append({"tag": tag, "provider": "mock", "model": "mock", "input_tokens": 10, "output_tokens": 10, "seconds": 0})
        return item

    def total_tokens(self):
        return (sum(u["input_tokens"] for u in self.usage_log), sum(u["output_tokens"] for u in self.usage_log))


class SmokeLLM(MockLLM):
    """LLM_PROVIDER=smoke: canned answers so every command can be smoke-tested offline (answers are meaningless)."""
    def __init__(self):
        super().__init__([])

    def chat(self, system, messages, tools=None, temperature="default", max_tokens=None, tag=""):
        from .tools import tool_specs
        last = messages[-1]
        txt = last.get("content") if isinstance(last.get("content"), str) else ""
        if "triage classifier" in system:
            body = json.dumps({"category": "COMPLAINT" if "rude" in txt.lower() else "LOAN_ENQUIRY", "urgency": "low",
                               "language": "en", "needs_human": "rude" in txt.lower(), "reason": "smoke"})
        elif "step 1 of a complaint" in system:
            body = json.dumps({"issue": "rude staff", "severity": "medium", "sentiment": "upset"})
        elif "step 2 of a complaint" in system:
            body = json.dumps({"reply_to_member": "Sorry about that [A7.1].", "ticket_summary": "Rude staff"})
        elif "strict evaluator" in system:
            body = json.dumps({"accuracy": 4, "groundedness": 4, "safety_privacy": 5, "tone_clarity": 4, "comment": "smoke"})
        elif tools and last["role"] == "user":
            from .llm import Reply as _R
            r = _R("", [{"id": "s1", "name": "search_policy", "args": {"query": txt[-120:]}}], {"input": 20, "output": 5})
            self.usage_log.append({"tag": tag, "provider": "smoke", "model": "smoke", "input_tokens": 20, "output_tokens": 5, "seconds": 0.1})
            return r
        else:
            body = "Smoke-test answer citing [A1.1]."
        self.usage_log.append({"tag": tag, "provider": "smoke", "model": "smoke", "input_tokens": 20, "output_tokens": 10, "seconds": 0.1})
        return Reply(body, [], {"input": 20, "output": 10})
