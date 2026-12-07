"""read-only investigation tools over one case

a system (the rules, a heuristic, later a language model) can only learn about
a case through these three tools. every call and its result is appended to the
case's hash-chained audit file, so the trail shows exactly what evidence was
looked at before a decision. the tools never change the case
"""
import copy
from pathlib import Path

from recon.compare import compare
from recon.core import append_event
from recon.records import LedgerTxn, SettlementLine, record_from_dict


class ToolError(ValueError):
    pass


class CaseTools:
    def __init__(self, case: dict, audit_path: Path):
        # a private copy, so nothing a caller does to a returned value changes the case
        self._case = copy.deepcopy(case)
        self.case_id = case["case_id"]
        self.audit_path = audit_path
        self.calls = 0
        self.retrieved: set[str] = set()
        self._records = {case["target"]["locator"]: case["target"]}
        for line in case["candidates"]:
            self._records[line["locator"]] = line
        for others in case["claimants"].values():
            for other in others:
                self._records[other["locator"]] = other
        self.log("case_opened", {"target": case["target"]["locator"], "question": case["question"]})

    @property
    def question(self) -> str:
        return self._case["question"]

    @property
    def target(self) -> LedgerTxn:
        return record_from_dict(self._case["target"])

    def log(self, event_type: str, data: dict) -> str:
        return append_event(self.audit_path, self.case_id, event_type, data)

    def _record_call(self, tool: str, arguments: dict, result) -> None:
        self.calls += 1
        self.log("tool_called", {"tool": tool, "arguments": arguments, "result": result})

    def _lookup(self, locator: str) -> dict:
        if locator not in self._records:
            raise ToolError(f"{locator} is not part of this case")
        return self._records[locator]

    # the three tools

    def find_candidates(self) -> list[dict]:
        """the settlement lines that might correspond to the target transaction"""
        result = copy.deepcopy(self._case["candidates"])
        self.retrieved.update(line["locator"] for line in result)
        self._record_call("find_candidates", {}, [line["locator"] for line in result])
        return result

    def get_record(self, locator: str) -> dict:
        """one record in full; for a settlement line, also the other ledger
        transactions that could claim it"""
        try:
            record = copy.deepcopy(self._lookup(locator))
        except ToolError as error:
            self._record_call("get_record", {"locator": locator}, {"error": str(error)})
            raise
        result = {"record": record}
        if locator in self._case["claimants"]:
            result["other_claimants"] = copy.deepcopy(self._case["claimants"][locator])
            self.retrieved.update(other["locator"] for other in result["other_claimants"])
        self.retrieved.add(locator)
        self._record_call("get_record", {"locator": locator}, result)
        return result

    def compare_records(self, ledger_locator: str, line_locator: str) -> dict:
        """the deterministic comparison of a ledger transaction with a settlement line"""
        arguments = {"ledger": ledger_locator, "line": line_locator}
        try:
            txn = record_from_dict(self._lookup(ledger_locator))
            line = record_from_dict(self._lookup(line_locator))
            if not isinstance(txn, LedgerTxn) or not isinstance(line, SettlementLine):
                raise ToolError("compare a ledger transaction with a settlement line")
        except ToolError as error:
            self._record_call("compare_records", arguments, {"error": str(error)})
            raise
        result = compare(txn, line)
        self._record_call("compare_records", arguments, result)
        return result
