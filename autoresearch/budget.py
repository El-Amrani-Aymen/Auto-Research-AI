"""Per-run LLM token budget enforcement."""

from __future__ import annotations


class BudgetExceeded(RuntimeError):
    """Raised when a requested call would exceed the configured token budget."""


class TokenBudget:
    def __init__(self, max_tokens: int) -> None:
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")
        self.max_tokens = max_tokens
        self.reserved_tokens = 0
        self.reported_tokens = 0

    @property
    def remaining_tokens(self) -> int:
        return self.max_tokens - self.reserved_tokens

    def reserve(self, amount: int) -> None:
        if amount <= 0:
            raise ValueError("reservation must be positive")
        if amount > self.remaining_tokens:
            raise BudgetExceeded(
                f"LLM token budget exceeded: requested {amount}, remaining {self.remaining_tokens}"
            )
        self.reserved_tokens += amount

    def record_usage(self, input_tokens: int, output_tokens: int) -> None:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token usage cannot be negative")
        total = input_tokens + output_tokens
        if self.reported_tokens + total > self.max_tokens:
            raise BudgetExceeded("reported LLM usage exceeded the configured token budget")
        self.reported_tokens += total
