"""a proposer driven by a language model

the model gets the same three read-only tools as the other proposers, plus one
tool to submit its decision. every tool call it makes goes through CaseTools, so
it is written to the case's audit trail like any other call, and each model turn
(its text, the calls it asked for, the tokens used) is logged as well. the model
only proposes: the runner's controls (evidence gate, stability reruns) decide.

backends:
  anthropic:<model>   the Anthropic API (needs the anthropic package and a key)
  ollama:<model>      a local model served by ollama on this machine
"""
import json
import urllib.request
from dataclasses import dataclass, field

from recon.systems import proposal
from recon.tools import CaseTools, ToolError

MAX_TURNS = 16
LINE_PREFIX = "settlement_lines:"
ACTIONS = ("match", "no_match", "review")

INSTRUCTIONS = """You reconcile one ledger transaction from a company's books against the \
settlement lines its payment processor reported. Decide which settlement line or lines \
record the same payment.

Use the tools to look at the candidate lines and compare them with the transaction. Things \
that are normal and still a match: the line reports the amount after a processing fee; the \
line is in another currency at the stated rate; the dates differ by a day or two; a payment \
captured in several parts whose lines add up to the amount; a reference missing on one side.

Things that need care: two lines that look the same, where one is an unpaid copy (no payout); \
a line that another ledger transaction could claim just as well; lines that fit equally well \
with nothing to tell them apart.

Submit exactly one decision with submit_decision:
- match: the line or lines that record this transaction, cited by their locators
- no_match: no candidate line records this transaction
- review: the evidence does not settle it; say what is missing
Only cite lines a tool returned, by their full locator (for example settlement_lines:L123-0000456). Say in the reason which evidence decided it and why each \
other fitting line was ruled out."""

TOOL_SPECS = [
    {"name": "find_candidates",
     "description": "List the candidate settlement lines for this case, with all their fields.",
     "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False}},
    {"name": "get_record",
     "description": "Fetch one record by locator (ledger:ID or settlement_lines:ID). For a settlement "
                    "line, also lists other ledger transactions that could claim it.",
     "parameters": {"type": "object", "properties": {"locator": {"type": "string"}},
                    "required": ["locator"], "additionalProperties": False}},
    {"name": "compare_records",
     "description": "Deterministic comparison of a ledger transaction with a settlement line: "
                    "reference link, amount check, date gap, and whether the line could fit at all.",
     "parameters": {"type": "object",
                    "properties": {"ledger_locator": {"type": "string"}, "line_locator": {"type": "string"}},
                    "required": ["ledger_locator", "line_locator"], "additionalProperties": False}},
    {"name": "submit_decision",
     "description": "Submit the final decision for this case. Call it once, at the end.",
     "parameters": {"type": "object",
                    "properties": {"action": {"type": "string", "enum": list(ACTIONS)},
                                   "line_ids": {"type": "array", "items": {"type": "string"},
                                                "description": "full locators exactly as the tools return them, "
                                                               "e.g. settlement_lines:L123-0000456"},
                                   "reason": {"type": "string"}},
                    "required": ["action", "line_ids", "reason"], "additionalProperties": False}},
]


@dataclass
class Call:
    id: str
    name: str
    arguments: dict


@dataclass
class Turn:
    text: str
    calls: list[Call]
    stop: str
    usage: dict = field(default_factory=dict)


def run_tool(tools: CaseTools, call: Call):
    """run one read-only tool for the model; mistakes come back as an error message"""
    try:
        if call.name == "find_candidates":
            return tools.find_candidates()
        if call.name == "get_record":
            return tools.get_record(call.arguments["locator"])
        if call.name == "compare_records":
            return tools.compare_records(call.arguments["ledger_locator"], call.arguments["line_locator"])
        return {"error": f"unknown tool {call.name}"}
    except (ToolError, KeyError, TypeError) as error:
        return {"error": str(error)}


def read_decision(arguments: dict) -> dict | None:
    action, line_ids, reason = arguments.get("action"), arguments.get("line_ids"), arguments.get("reason")
    if action not in ACTIONS or not isinstance(line_ids, list) or not isinstance(reason, str):
        return None
    if not all(isinstance(x, str) and x.startswith(LINE_PREFIX) for x in line_ids):
        return None
    if (action == "match") != bool(line_ids):
        return None
    return proposal(action, line_ids, reason)


def add_usage(total: dict, usage: dict) -> None:
    for key, value in usage.items():
        total[key] = total.get(key, 0) + value


def make_proposer(new_session, model_name: str):
    """a proposer that runs one model conversation per case; new_session() gives a fresh backend"""
    def propose(tools: CaseTools) -> dict:
        session, usage = new_session(), {}
        opening = (f"Ledger transaction to reconcile: {tools.target.locator}\n"
                   f"Question: {tools.question}")
        turn = session.start(INSTRUCTIONS, opening, TOOL_SPECS)
        for number in range(1, MAX_TURNS + 1):
            add_usage(usage, turn.usage)
            tools.log("model_turn", {"model": model_name, "turn": number, "stop": turn.stop, "text": turn.text,
                                     "calls": [{"name": c.name, "arguments": c.arguments} for c in turn.calls],
                                     "usage": turn.usage})
            if not turn.calls:
                break
            results = []
            for call in turn.calls:
                if call.name == "submit_decision":
                    decided = read_decision(call.arguments)
                    if decided is None:
                        results.append((call, {"error": "not accepted: a match needs line_ids, no_match and review "
                                                        "need none, and every line is cited by its full locator "
                                                        "exactly as the tools return it (settlement_lines:...)"}))
                        continue
                    return {**decided, "model": model_name, "turns": number, "usage": usage}
                results.append((call, run_tool(tools, call)))
            turn = session.step(results)
        return {**proposal("review", [], "the model gave no valid decision"),
                "model": model_name, "turns": number, "usage": usage}
    return propose


class AnthropicSession:
    """one conversation with a model through the Anthropic API"""

    def __init__(self, model: str, client=None):
        if client is None:
            import anthropic  # only needed for this backend
            client = anthropic.Anthropic()
        self.client, self.model, self.messages = client, model, []

    def start(self, instructions: str, opening: str, specs: list[dict]) -> Turn:
        self.system = instructions
        self.tools = [{"name": s["name"], "description": s["description"], "input_schema": s["parameters"],
                       "strict": True} for s in specs]
        self.messages = [{"role": "user", "content": opening}]
        return self._ask()

    def step(self, results: list[tuple[Call, object]]) -> Turn:
        self.messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": call.id, "content": json.dumps(result),
             **({"is_error": True} if isinstance(result, dict) and "error" in result else {})}
            for call, result in results]})
        return self._ask()

    def _ask(self) -> Turn:
        response = self.client.messages.create(model=self.model, max_tokens=8000, system=self.system,
                                               tools=self.tools, messages=self.messages)
        # the reply goes back unchanged, as the API expects
        self.messages.append({"role": "assistant", "content": response.content})
        text = " ".join(block.text for block in response.content if block.type == "text")
        calls = [Call(block.id, block.name, dict(block.input))
                 for block in response.content if block.type == "tool_use"]
        usage = {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens}
        return Turn(text, calls, response.stop_reason, usage)


class OllamaSession:
    """one conversation with a local model served by ollama"""

    # ollama's default context is a few thousand tokens and it drops the start of a longer
    # conversation without saying so; a case with eight candidate lines needs more than that
    CONTEXT_TOKENS = 16384

    def __init__(self, model: str, url: str = "http://localhost:11434/api/chat", post=None):
        self.model, self.url, self.post = model, url, post or self._post

    def start(self, instructions: str, opening: str, specs: list[dict]) -> Turn:
        self.tools = [{"type": "function", "function": spec} for spec in specs]
        self.messages = [{"role": "system", "content": instructions}, {"role": "user", "content": opening}]
        return self._ask()

    def step(self, results: list[tuple[Call, object]]) -> Turn:
        for call, result in results:
            self.messages.append({"role": "tool", "tool_name": call.name, "content": json.dumps(result)})
        return self._ask()

    def _post(self, body: dict) -> dict:
        request = urllib.request.Request(self.url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.loads(response.read())

    def _ask(self) -> Turn:
        reply = self.post({"model": self.model, "messages": self.messages, "tools": self.tools,
                           "stream": False, "think": False, "options": {"temperature": 0, "num_ctx": self.CONTEXT_TOKENS}})
        message = reply["message"]
        self.messages.append(message)
        calls = [Call(str(index), c["function"]["name"], c["function"].get("arguments") or {})
                 for index, c in enumerate(message.get("tool_calls") or [])]
        usage = {"input_tokens": reply.get("prompt_eval_count", 0), "output_tokens": reply.get("eval_count", 0)}
        return Turn(message.get("content", ""), calls, reply.get("done_reason", ""), usage)


def proposer_for(name: str):
    """'anthropic:claude-haiku-5-5' or 'ollama:qwen3:4b'"""
    backend, _, model = name.partition(":")
    if backend == "anthropic":
        return make_proposer(lambda: AnthropicSession(model), name)
    if backend == "ollama":
        return make_proposer(lambda: OllamaSession(model), name)
    raise ValueError(f"unknown model backend in {name}; use anthropic:<model> or ollama:<model>")
