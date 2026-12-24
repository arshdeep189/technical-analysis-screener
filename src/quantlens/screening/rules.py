"""Explicit daily screening rules. No formula parser or market-data calls."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import isfinite
from numbers import Real
from operator import ge, gt, le, lt

import pandas as pd

from quantlens.analytics.analyzer import price_history
from quantlens.indicators.engine import IndicatorSettings
from quantlens.indicators.trend import sma
from quantlens.screening.comparison import change_pct, compare

# Each group contains comparable fields for the two sides of a rule.
GROUPS = (
    (
        "close",
        "ema",
        "sma50",
        "sma",
        "sma200",
        "bb_upper",
        "bb_middle",
        "bb_lower",
        "high252",
        "low252",
    ),
    ("macd", "signal", "histogram"),
    ("rsi", "slow_k", "slow_d"),
    ("adx", "plus_di", "minus_di"),
    ("volume", "avg_volume"),
    ("rvol",),
    ("obv",),
    ("atr",),
    ("change_pct",),
    ("bandwidth_pct",),
    ("percent_b",),
)
LABELS = {
    "close": "Close",
    "ema": "EMA 20",
    "sma50": "SMA 50",
    "sma": "SMA 20",
    "sma200": "SMA 200",
    "bb_upper": "Upper band",
    "bb_middle": "Middle band",
    "bb_lower": "Lower band",
    "high252": "Prior 252 high",
    "low252": "Prior 252 low",
    "macd": "MACD",
    "signal": "Signal",
    "histogram": "Histogram",
    "rsi": "RSI 14",
    "slow_k": "Slow %K",
    "slow_d": "Slow %D",
    "adx": "ADX 14",
    "plus_di": "+DI",
    "minus_di": "−DI",
    "volume": "Volume",
    "avg_volume": "Prior 20 avg volume",
    "rvol": "RVOL 20",
    "obv": "OBV",
    "atr": "ATR 14",
    "change_pct": "Change %",
    "bandwidth_pct": "BandWidth %",
    "percent_b": "%B",
}
COMPARISONS = {">": gt, "<": lt, ">=": ge, "<=": le}
ABOVE, BELOW = "crosses above", "crosses below"
OPERATORS = (*COMPARISONS, ABOVE, BELOW)
MATCH, MISS, UNKNOWN = "Match", "No match", "Incomplete"


def alternatives(left: str) -> tuple[str, ...]:
    for group in GROUPS:
        if left in group:
            return tuple(key for key in group if key != left)
    raise ValueError(f"Unknown indicator: {left}")


@dataclass(frozen=True)
class Rule:
    left: str
    op: str
    right: str | float

    def __post_init__(self):
        allowed = alternatives(self.left)
        if self.op not in OPERATORS:
            raise ValueError("Unknown comparison.")
        if isinstance(self.right, str):
            if self.right not in allowed:
                raise ValueError("Compare different indicators from the same group.")
        elif (
            isinstance(self.right, bool)
            or not isinstance(self.right, Real)
            or not isfinite(self.right)
        ):
            raise ValueError("Enter a finite number or choose a comparable indicator.")

    @property
    def label(self):
        rhs = LABELS[self.right] if isinstance(self.right, str) else f"{self.right:.15g}"
        return f"{LABELS[self.left]} {self.op} {rhs}"


PRESETS = {
    "Trend and momentum": (Rule("ema", ">", "sma50"), Rule("macd", ">", 0)),
    "Fresh EMA crossover": (Rule("ema", ABOVE, "sma50"),),
    "MACD crossover": (Rule("macd", ABOVE, "signal"),),
    "High relative volume": (Rule("rvol", ">=", 2),),
    "RSI below 30": (Rule("rsi", "<", 30),),
    "252-session breakout": (Rule("close", ">", "high252"), Rule("rvol", ">=", 2)),
    "SMA 50 crosses SMA 200": (Rule("sma50", ABOVE, "sma200"),),
}


def snapshot(prices: pd.DataFrame) -> pd.DataFrame:
    """Compute on all available sessions, then retain two rows for comparisons."""
    table = price_history(prices, IndicatorSettings())
    table["sma50"] = sma(table["close"], 50)
    table["sma200"] = sma(table["close"], 200)
    # Only the last two changes are retained. Keep all bars for the prior 252 range.
    recent = table["close"].tail(3)
    changes = [change_pct(now, prev) for prev, now in pairwise(recent)]
    table["change_pct"] = pd.Series(changes, index=recent.index[1:], dtype=float)
    # A close can exceed an earlier high, but cannot exceed its own candle's high.
    table["high252"] = table["high"].shift(1).rolling(252).max()
    table["low252"] = table["low"].shift(1).rolling(252).min()
    return table.loc[:, list(LABELS)].tail(2).copy()


def _pair(frame, rule, position):
    if len(frame) < abs(position):
        return None
    lhs = frame[rule.left].iat[position]
    rhs = frame[rule.right].iat[position] if isinstance(rule.right, str) else rule.right
    if pd.isna(lhs) or pd.isna(rhs) or not isfinite(lhs) or not isfinite(rhs):
        return None
    return float(lhs), float(rhs)


def _order(rule: Rule, pair: tuple[float, float]) -> int:
    return compare(*pair, exact=rule.left in ("volume", "obv"))


def evaluate(frame: pd.DataFrame, rule: Rule) -> bool | None:
    """A level needs one valid pair. A crossover needs two consecutive valid pairs."""
    now = _pair(frame, rule, -1)
    if now is None:
        return None
    current = _order(rule, now)
    if rule.op in COMPARISONS:
        return COMPARISONS[rule.op](current, 0)
    previous = _pair(frame, rule, -2)
    if previous is None:
        return None
    prior = _order(rule, previous)
    return prior <= 0 < current if rule.op == ABOVE else prior >= 0 > current


def combine(values: Sequence[bool | None], mode: str) -> str:
    """Preserve unknown readings unless another rule already decides the outcome."""
    if not values or mode not in ("AND", "OR"):
        raise ValueError("Choose AND or OR and at least one rule.")
    if mode == "AND" and False in values:
        return MISS
    if mode == "OR" and True in values:
        return MATCH
    if None in values:
        return UNKNOWN
    return MATCH if mode == "AND" else MISS


def breakdown(frame: pd.DataFrame, rules: Sequence[Rule]) -> pd.DataFrame:
    """Report the actual two pairs that entered each test."""

    def describe(rule, pair):
        if pair is None:
            return "—"
        left, right = pair
        sign = {-1: "<", 0: "=", 1: ">"}[_order(rule, pair)]
        if sign != "=" and round(left, 4) == round(right, 4):
            return f"{left} {sign} {right}"
        return f"{left:,.4f} {sign} {right:,.4f}"

    labels = {True: "Pass", False: "Fail", None: UNKNOWN}
    return pd.DataFrame(
        [
            {
                "Condition": rule.label,
                "Previous": describe(rule, _pair(frame, rule, -2)),
                "Current": describe(rule, _pair(frame, rule, -1)),
                "Result": labels[evaluate(frame, rule)],
            }
            for rule in rules
        ]
    )


def session_pair(snapshots: Mapping[str, pd.DataFrame]) -> tuple[pd.Timestamp, pd.Timestamp | None]:
    """Use the same two observed dates for both the market and the rule builder."""
    dates = sorted({day for frame in snapshots.values() for day in frame.index[-2:]})
    return dates[-1], dates[-2] if len(dates) > 1 else None


def large_moves(snapshots: Mapping[str, pd.DataFrame]) -> list[str]:
    """Flag absolute moves of at least 25% for review without guessing their cause."""
    if not snapshots:
        return []
    latest, previous = session_pair(snapshots)
    return sorted(
        symbol
        for symbol, frame in snapshots.items()
        if len(frame) >= 2
        and frame.index[-1] == latest
        and frame.index[-2] == previous
        and isfinite(frame["change_pct"].iat[-1])
        and compare(abs(frame["change_pct"].iat[-1]), 25) >= 0
    )


def comparable_rows(frame: pd.DataFrame, previous: pd.Timestamp | None) -> pd.DataFrame:
    """Keep current levels but withhold a move or crossover across a missing session."""
    if len(frame) >= 2 and frame.index[-2] == previous:
        return frame
    return frame.tail(1).assign(change_pct=float("nan"))


def screen(
    snapshots: Mapping[str, pd.DataFrame], rules: Sequence[Rule], mode: str = "AND"
) -> pd.DataFrame:
    """Evaluate the latest date in the batch, excluding symbols with older last bars."""
    if not snapshots or any(table.empty for table in snapshots.values()):
        raise ValueError("Provide at least one session for each loaded stock.")
    if not rules or mode not in ("AND", "OR"):
        raise ValueError("Choose AND or OR and at least one rule.")
    latest, previous = session_pair(snapshots)
    keys = ["close", "change_pct"]
    for rule in rules:
        keys.append(rule.left)
        if isinstance(rule.right, str):
            keys.append(rule.right)
    keys.extend(["rsi", "rvol"])
    records = []
    for symbol, table in snapshots.items():
        last = table.index[-1]
        status = "Stale"
        if last == latest:
            table = comparable_rows(table, previous)
            status = combine([evaluate(table, rule) for rule in rules], mode)
        records.append(
            {
                "Symbol": symbol,
                "Result": status,
                **{LABELS[key]: table[key].iat[-1] for key in dict.fromkeys(keys)},
                "Session": last.date().isoformat(),
            }
        )
    return pd.DataFrame(records).sort_values("Symbol", ignore_index=True)


def matches_csv(results: pd.DataFrame, rules: Sequence[Rule], mode: str) -> bytes:
    """Include exact inputs and the rule text so the exported scan remains interpretable."""
    matched = results.loc[results["Result"] == MATCH].copy()
    # A directory symbol is external text. Keep spreadsheet formulas inert.
    matched["Symbol"] = matched["Symbol"].map(
        lambda name: "'" + name if name.lstrip().startswith(("=", "+", "-", "@")) else name
    )
    expression = f" {mode} ".join(rule.label for rule in rules)
    matched["Conditions"] = "'" + expression if expression.startswith("+") else expression
    return matched.to_csv(index=False).encode("utf-8-sig")
