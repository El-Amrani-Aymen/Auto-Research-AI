"""Per-run LLM token budget enforcement."""

from __future__ import annotations

from threading import Lock


class BudgetExceeded(RuntimeError):
    """Raised when a requested call would exceed the configured token budget."""


class TokenBudget:
    def __init__(self, max_tokens: int) -> None:
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")
        self.max_tokens = max_tokens
        self.reserved_tokens = 0
        self.reported_tokens = 0
        self._lock = Lock()

    @property
    def remaining_tokens(self) -> int:
        with self._lock:
            return self.max_tokens - self.reserved_tokens

    def reserve(self, amount: int) -> None:
        if amount <= 0:
            raise ValueError("reservation must be positive")
        with self._lock:
            remaining = self.max_tokens - self.reserved_tokens
            if amount > remaining:
                raise BudgetExceeded(
                    f"LLM token budget exceeded: requested {amount}, remaining {remaining}"
                )
            self.reserved_tokens += amount

    def release(self, amount: int) -> None:
        """Return an in-flight reservation when the provider call fails."""
        if amount <= 0:
            raise ValueError("reservation release must be positive")
        with self._lock:
            if amount > self.reserved_tokens:
                raise ValueError("cannot release more tokens than are reserved")
            self.reserved_tokens -= amount

    def record_usage(
        self,
        input_tokens: int,
        output_tokens: int,
        *,
        reservation: int,
    ) -> None:
        """Replace a call's estimate with provider usage, or keep it if unreported."""
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token usage cannot be negative")
        if reservation <= 0:
            raise ValueError("reservation must be positive")
        total = input_tokens + output_tokens
        with self._lock:
            if reservation > self.reserved_tokens:
                raise ValueError("usage reservation is not present in the token budget")
            already_committed = self.reserved_tokens - reservation
            consumed = total if total else reservation
            if consumed > self.max_tokens - already_committed:
                self.reserved_tokens = self.max_tokens
                self.reported_tokens += total
                raise BudgetExceeded("reported LLM usage exceeded the configured token budget")
            self.reserved_tokens = already_committed + consumed
            self.reported_tokens += total
