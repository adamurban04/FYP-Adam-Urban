"""deterministic comparison of a ledger transaction with settlement lines

every check returns plain values that can be written to the audit trail, so a
reviewer can see exactly why a line was considered consistent or ruled out.
the tolerances below were set from the fee and fx ranges RecBench documents
and were fixed before any system was scored
"""
from decimal import Decimal

from recon.records import LedgerTxn, SettlementLine

# a line may be sold up to this many days before or after the ledger date
MAX_DATE_GAP_DAYS = 2
# money in (charges): the fee taken is at most this share of the amount plus a fixed part
FEE_MAX_SHARE = Decimal("0.17")
FEE_MAX_FIXED_MINOR = 50
# money out (refunds, chargebacks): the net may move this much with the fx rate,
# and a chargeback may add a fixed fee of up to this many minor units
OUTGOING_RATE_SLACK = Decimal("0.05")
CHARGEBACK_FEE_MAX_MINOR = 3000
# reference prefixes shorter than this are too weak to count as a link
MIN_TRUNCATED_REF = 6

LINE_TYPES = {"charge": "capture", "refund": "refund", "dispute": "chargeback"}
LINK_STRENGTH = {"processor_ref": 3, "processor_ref_part": 3, "order_ref": 3,
                 "order_ref_truncated": 2, "none": 1, "conflict": 0}


def minor_unit_scale(from_currency: str, to_currency: str) -> Decimal:
    # yen has no minor unit, the other currencies in RecBench have cents
    if from_currency == "JPY" and to_currency != "JPY":
        return Decimal(100)
    if from_currency != "JPY" and to_currency == "JPY":
        return Decimal("0.01")
    return Decimal(1)


def reference_link(txn: LedgerTxn, line: SettlementLine) -> str:
    ref, order = txn.processor_ref, txn.order_id
    line_ref, merchant = line.processor_txn_ref, line.merchant_ref
    if ref and line_ref == ref:
        return "processor_ref"
    if ref and line_ref and line_ref.startswith(ref + "-"):
        return "processor_ref_part"
    # a processor reference on both sides that differs means another transaction
    if ref and line_ref:
        return "conflict"
    if order and merchant == order:
        return "order_ref"
    if order and merchant and len(merchant) >= MIN_TRUNCATED_REF and order.startswith(merchant):
        return "order_ref_truncated"
    if order and merchant:
        return "conflict"
    return "none"


def expected_net(amount: int, line: SettlementLine) -> Decimal | None:
    """the ledger amount expressed in the line's settlement currency, before fees"""
    if line.settle_currency == line.gross_currency:
        return Decimal(amount)
    if line.fx_rate is None:
        return None
    return Decimal(amount) * Decimal(line.fx_rate) * minor_unit_scale(
        line.gross_currency, line.settle_currency)


def net_fits(expected: Decimal, net: int) -> bool:
    """whether a reported net amount is the expected amount after a plausible fee"""
    if expected == 0 or (expected > 0) != (net > 0):
        return False
    if expected > 0:
        # a charge: the processor keeps a fee, so less arrives
        fee = expected - net
        return 0 <= fee <= expected * FEE_MAX_SHARE + FEE_MAX_FIXED_MINOR
    # a refund or chargeback: about the same leaves, a chargeback fee can add to it
    low = abs(expected) * (1 - OUTGOING_RATE_SLACK)
    high = abs(expected) * (1 + OUTGOING_RATE_SLACK) + CHARGEBACK_FEE_MAX_MINOR
    return low <= abs(net) <= high


def amount_check(txn: LedgerTxn, line: SettlementLine, partial: bool) -> str:
    amount = txn.amount_minor
    if line.gross_amount_minor is not None:
        if line.gross_amount_minor == amount:
            return "gross_equal"
        reported = line.gross_amount_minor
    else:
        expected = expected_net(amount, line)
        if expected is not None and net_fits(expected, line.net_amount_minor):
            if line.settle_currency == line.gross_currency:
                return "net_after_fee"
            return "converted_net_after_fee"
        reported = line.net_amount_minor
    # a part of a split capture; whether the parts add up is checked on the whole set
    same_sign = (reported > 0) == (amount > 0)
    if partial and same_sign and abs(reported) < abs(amount):
        return "part_of_amount"
    return "differs"


def compare(txn: LedgerTxn, line: SettlementLine) -> dict:
    link = reference_link(txn, line)
    gap = (line.sales_date - txn.created_date).days
    result = {
        "ledger": txn.locator,
        "line": line.locator,
        "same_processor": line.processor == txn.processor,
        "same_entity": line.entity_id == txn.entity_id,
        "same_currency": line.gross_currency == txn.currency,
        "type_fits": LINE_TYPES.get(txn.type) == line.line_type,
        "date_gap_days": gap,
        "reference": link,
        # a split capture shows up as several smaller lines with the same order or base reference
        "amount": amount_check(txn, line, partial=link in ("processor_ref_part", "order_ref")),
        "in_payout": line.payout_id is not None,
    }
    result["consistent"] = (
        result["same_processor"] and result["same_entity"] and result["same_currency"]
        and result["type_fits"] and abs(gap) <= MAX_DATE_GAP_DAYS
        and link != "conflict" and result["amount"] != "differs"
    )
    result["link_strength"] = LINK_STRENGTH[link] if result["consistent"] else 0
    return result


def parts_add_up(txn: LedgerTxn, lines: list[SettlementLine]) -> bool:
    """whether several lines together account for the ledger amount"""
    if not lines:
        return False
    if all(line.gross_amount_minor is not None for line in lines):
        return sum(line.gross_amount_minor for line in lines) == txn.amount_minor
    # net-only parts in one currency: together they are the amount minus a plausible fee
    if all(line.settle_currency == line.gross_currency for line in lines):
        return net_fits(Decimal(txn.amount_minor), sum(line.net_amount_minor for line in lines))
    return False
