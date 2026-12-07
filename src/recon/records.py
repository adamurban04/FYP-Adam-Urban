"""the two record types of the ledger-to-settlement pairing

amounts stay as whole minor units (cents, or yen for JPY). the processor's fx
rate is kept as the decimal text it was published with, so no amount check
ever depends on binary floating point
"""
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal


def _whole(value, name: str, optional: bool = False):
    # bool is a subclass of int, so it has to be excluded explicitly
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be a whole number of minor units")
    return value


def _text(value) -> str | None:
    # a missing reference stays None so it is never confused with an empty one
    if value is None:
        return None
    return str(value)


@dataclass(frozen=True)
class LedgerTxn:
    # the company's own record of a charge, refund or dispute
    txn_id: str
    order_id: str | None
    type: str
    entity_id: str
    currency: str
    amount_minor: int
    created_date: date
    processor: str
    processor_ref: str | None

    def __post_init__(self):
        _whole(self.amount_minor, "amount_minor")

    @property
    def locator(self) -> str:
        return f"ledger:{self.txn_id}"

    @classmethod
    def from_row(cls, row: dict) -> "LedgerTxn":
        return cls(
            txn_id=row["txn_id"],
            order_id=_text(row["order_id"]),
            type=row["type"],
            entity_id=row["entity_id"],
            currency=row["currency"],
            amount_minor=row["amount_minor"],
            created_date=row["created_date"],
            processor=row["processor"],
            processor_ref=_text(row["processor_ref"]),
        )

    def to_dict(self) -> dict:
        data = asdict(self)
        data["created_date"] = self.created_date.isoformat()
        return {"locator": self.locator, **data}

    @classmethod
    def from_dict(cls, data: dict) -> "LedgerTxn":
        fields = {key: value for key, value in data.items() if key != "locator"}
        fields["created_date"] = date.fromisoformat(fields["created_date"])
        return cls(**fields)


@dataclass(frozen=True)
class SettlementLine:
    # one line of a processor's settlement report
    line_id: str
    processor: str
    line_type: str
    processor_txn_ref: str | None
    merchant_ref: str | None
    entity_id: str
    gross_currency: str
    gross_amount_minor: int | None
    fee_amount_minor: int | None
    net_amount_minor: int
    settle_currency: str
    fx_rate: str | None
    sales_date: date
    payout_id: str | None

    def __post_init__(self):
        _whole(self.gross_amount_minor, "gross_amount_minor", optional=True)
        _whole(self.fee_amount_minor, "fee_amount_minor", optional=True)
        _whole(self.net_amount_minor, "net_amount_minor")
        if self.fx_rate is not None and not Decimal(self.fx_rate).is_finite():
            raise ValueError("fx rate must be finite")

    @property
    def locator(self) -> str:
        return f"settlement_lines:{self.line_id}"

    @classmethod
    def from_row(cls, row: dict) -> "SettlementLine":
        rate = row["fx_rate"]
        return cls(
            line_id=row["line_id"],
            processor=row["processor"],
            line_type=row["line_type"],
            processor_txn_ref=_text(row["processor_txn_ref"]),
            merchant_ref=_text(row["merchant_ref"]),
            entity_id=row["entity_id"],
            gross_currency=row["gross_currency"],
            gross_amount_minor=row["gross_amount_minor"],
            fee_amount_minor=row["fee_amount_minor"],
            net_amount_minor=row["net_amount_minor"],
            settle_currency=row["settle_currency"],
            # repr gives the shortest text that reads back as the same number
            fx_rate=None if rate is None else repr(rate),
            sales_date=row["sales_date"],
            payout_id=_text(row["payout_id"]),
        )

    def to_dict(self) -> dict:
        data = asdict(self)
        data["sales_date"] = self.sales_date.isoformat()
        return {"locator": self.locator, **data}

    @classmethod
    def from_dict(cls, data: dict) -> "SettlementLine":
        fields = {key: value for key, value in data.items() if key != "locator"}
        fields["sales_date"] = date.fromisoformat(fields["sales_date"])
        return cls(**fields)


def record_from_dict(data: dict):
    # the locator says which table a stored record came from
    table = data["locator"].split(":", 1)[0]
    if table == "ledger":
        return LedgerTxn.from_dict(data)
    if table == "settlement_lines":
        return SettlementLine.from_dict(data)
    raise ValueError(f"unknown table in locator {data['locator']}")
