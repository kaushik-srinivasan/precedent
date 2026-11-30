"""Money as integer minor units."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    """An amount in minor units (paise, cents) of one currency."""

    minor: int
    currency: str = "INR"

    def __post_init__(self) -> None:
        if not isinstance(self.minor, int) or isinstance(self.minor, bool):
            raise TypeError("Money.minor must be an int number of minor units")

    def __add__(self, other: "Money") -> "Money":
        self._same(other)
        return Money(self.minor + other.minor, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._same(other)
        return Money(self.minor - other.minor, self.currency)

    def _same(self, other: "Money") -> None:
        if self.currency != other.currency:
            raise ValueError("currency mismatch")

    def times_bps(self, bps: int) -> "Money":
        """Multiply by a rate in basis points, rounding half to even."""
        num = self.minor * bps
        q, r = divmod(num, 10_000)
        if r * 2 > 10_000 or (r * 2 == 10_000 and q % 2 == 1):
            q += 1
        return Money(q, self.currency)

    def allocate(self, parts: int) -> list["Money"]:
        """Split into ``parts`` shares that sum exactly to the original."""
        if parts <= 0:
            raise ValueError("parts must be positive")
        base, extra = divmod(self.minor, parts)
        return [Money(base + (1 if i < extra else 0), self.currency) for i in range(parts)]

    def format(self) -> str:
        return f"{self.currency} {self.minor // 100}.{self.minor % 100:02d}"
