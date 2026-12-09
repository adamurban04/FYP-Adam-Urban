import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from recon import llm
from recon.core import read_events, verify_audit
from recon.run import decide
from recon.systems import SYSTEMS
from tests.helpers import ledger, line, make_case

L = "settlement_lines:"
TARGET = "ledger:T1"


def clear_case():
    decoy = line("L2", gross=12000, ref="ch_other", merchant_ref="ORD-9")
    return make_case(ledger(), [line("L1"), decoy])


class ScriptedSession:
    """stands in for a model: plays back fixed turns and keeps what it was sent"""

    def __init__(self, turns):
        self.turns, self.received = list(turns), []

    def start(self, instructions, opening, specs):
        self.opening = opening
        return self.turns.pop(0)

    def step(self, results):
        self.received.append(results)
        return self.turns.pop(0) if self.turns else llm.Turn("", [], "end_turn")


def turn(*calls):
    return llm.Turn("", [llm.Call(str(i), name, args) for i, (name, args) in enumerate(calls)],
                    "tool_use", {"input_tokens": 100, "output_tokens": 10})


def submit(action, ids=(), reason="the reference and amount match"):
    return ("submit_decision", {"action": action, "line_ids": [L + i for i in ids], "reason": reason})


class ModelProposerTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(SYSTEMS.pop, "llm", None)

    def use(self, *turns):
        self.session = ScriptedSession(turns)
        SYSTEMS["llm"] = llm.make_proposer(lambda: self.session, "scripted")

    def decide(self, system, case):
        self.trail = Path(tempfile.mkdtemp()) / "trace.jsonl"
        return decide(system, case, self.trail)

    def test_model_match_goes_through_the_gate(self):
        self.use(turn(("find_candidates", {})),
                 turn(("compare_records", {"ledger_locator": TARGET, "line_locator": L + "L1"})),
                 turn(submit("match", ["L1"])))
        result = self.decide("llm+gate", clear_case())
        self.assertEqual((result["action"], result["line_ids"]), ("match", [L + "L1"]))
        self.assertEqual(result["model"]["usage"], {"input_tokens": 300, "output_tokens": 30})
        kinds = [e["event_type"] for e in read_events(self.trail)]
        self.assertEqual(kinds.count("model_turn"), 3)
        self.assertTrue(verify_audit(self.trail, result["audit_head"]))

    def test_rerun_tokens_are_counted(self):
        script = [turn(("find_candidates", {})), turn(submit("match", ["L1"]))]
        sessions = iter([ScriptedSession(script), ScriptedSession(list(script))])
        SYSTEMS["llm"] = llm.make_proposer(lambda: next(sessions), "scripted")
        result = self.decide("llm+repeat", clear_case())
        self.assertEqual(result["model"]["usage"]["input_tokens"], 400)

    def test_the_model_sees_only_the_target_and_the_question(self):
        self.use(turn(submit("review")))
        self.decide("llm", clear_case())
        self.assertIn(TARGET, self.session.opening)
        self.assertNotIn("L1", self.session.opening)

    def test_match_on_a_line_never_retrieved_is_refused(self):
        self.use(turn(submit("match", ["L1"])))
        result = self.decide("llm+gate", clear_case())
        self.assertEqual(result["action"], "review")
        self.assertIn("proposed_lines_retrieved", result["gate_failed"])

    def test_tool_mistakes_come_back_as_errors(self):
        self.use(turn(("get_record", {"locator": L + "L99"})), turn(submit("review")))
        self.decide("llm", clear_case())
        call, result = self.session.received[0][0]
        self.assertIn("error", result)

    def test_malformed_decision_is_sent_back(self):
        self.use(turn(("find_candidates", {})), turn(submit("match", [])), turn(submit("review")))
        result = self.decide("llm", clear_case())
        self.assertEqual(result["action"], "review")
        self.assertIn("error", self.session.received[1][0][1])

    def test_short_line_ids_are_sent_back_for_correction(self):
        short = ("submit_decision", {"action": "match", "line_ids": ["L1"], "reason": "same reference"})
        self.use(turn(("find_candidates", {})), turn(short), turn(submit("match", ["L1"])))
        result = self.decide("llm+gate", clear_case())
        self.assertIn("settlement_lines:", self.session.received[1][0][1]["error"])
        self.assertEqual((result["action"], result["line_ids"]), ("match", [L + "L1"]))

    def test_no_decision_means_review(self):
        self.use(llm.Turn("I am not sure.", [], "end_turn"))
        result = self.decide("llm", clear_case())
        self.assertEqual((result["action"], result["reason"]), ("review", "the model gave no valid decision"))


class BackendFormatTests(unittest.TestCase):
    def test_anthropic_session_sends_tool_results_with_their_ids(self):
        sent = []

        def create(**request):
            sent.append(request)
            block = SimpleNamespace(type="tool_use", id="toolu_1", name="find_candidates", input={})
            return SimpleNamespace(content=[block], stop_reason="tool_use",
                                   usage=SimpleNamespace(input_tokens=50, output_tokens=5))

        client = SimpleNamespace(messages=SimpleNamespace(create=create))
        session = llm.AnthropicSession("some-model", client=client)
        first = session.start("instructions", "opening", llm.TOOL_SPECS)
        self.assertEqual(first.calls[0].name, "find_candidates")
        session.step([(first.calls[0], [{"locator": "x"}])])
        # the last message is the reply to it, so the results are second to last
        result = sent[-1]["messages"][-2]["content"][0]
        self.assertEqual((result["type"], result["tool_use_id"]), ("tool_result", "toolu_1"))
        self.assertEqual(sent[0]["tools"][0]["input_schema"]["type"], "object")

    def test_ollama_session_reads_tool_calls(self):
        replies = [{"message": {"role": "assistant", "content": "",
                                "tool_calls": [{"function": {"name": "find_candidates", "arguments": {}}}]},
                    "done_reason": "stop", "prompt_eval_count": 40, "eval_count": 4}]
        sent = []
        session = llm.OllamaSession("some-model", post=lambda body: sent.append(body) or replies[0])
        first = session.start("instructions", "opening", llm.TOOL_SPECS)
        self.assertEqual((first.calls[0].name, first.usage["input_tokens"]), ("find_candidates", 40))
        # a context window large enough that the start of the case is not dropped
        self.assertGreaterEqual(sent[0]["options"]["num_ctx"], 16384)

    def test_unknown_backend_is_refused(self):
        with self.assertRaises(ValueError):
            llm.proposer_for("other:model")
