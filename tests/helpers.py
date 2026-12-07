# small hand-made records shared by several test files
from datetime import date

from recon.records import LedgerTxn, SettlementLine


def ledger(txn_id="T1", amount=10000, day=date(2025, 3, 10), processor_ref="ch_aaaa1111",
           order_id="ORD-1", currency="USD", entity_id="E1", processor="stratus", type="charge"):
    return LedgerTxn(txn_id, order_id, type, entity_id, currency, amount, day,
                     processor, processor_ref)


def line(line_id="L1", gross=10000, fee=300, net=9700, day=date(2025, 3, 10),
         ref="ch_aaaa1111", merchant_ref="ORD-1", currency="USD", settle_currency="USD",
         fx_rate=None, entity_id="E1", processor="stratus", line_type="capture", payout_id="P1"):
    return SettlementLine(line_id, processor, line_type, ref, merchant_ref, entity_id, currency,
                          gross, fee, net, settle_currency, fx_rate, day, payout_id)


def make_case(target, candidates, claimants=None, case_id="c0001"):
    # a case in the same shape the case builder writes
    claimants = claimants or {}
    return {
        "case_id": case_id,
        "task": "ledger_settlement",
        "question": "Which settlement line or lines does this ledger transaction correspond to?",
        "target": target.to_dict(),
        "candidates": [candidate.to_dict() for candidate in candidates],
        "claimants": {candidate.locator: [other.to_dict() for other in claimants.get(candidate.line_id, [])]
                      for candidate in candidates},
    }
