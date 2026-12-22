"""Provider interface and Anthropic Claude API adapter."""

from collections import deque
from dataclasses import dataclass
from datetime import date, datetime, timezone
import json
import os
from threading import Lock
from time import monotonic
from math import isfinite
from typing import Callable, Protocol

from anthropic import APIError, Anthropic
from anthropic.types import TextBlock

MAX_OUTPUT_TOKENS = 1200
INPUT_TOKEN_OVERHEAD = 128
TOKENS_PER_MILLION = 1_000_000


class ProviderError(RuntimeError):
    """Raised when an external model cannot return a response."""


class ProviderConfigurationError(ProviderError):
    """Raised when provider environment configuration is incomplete."""


class ProviderLimitError(ProviderError):
    """Raised when a configured request or spending limit has been reached."""


@dataclass(frozen=True)
class ProviderResponse:
    """Provider text and usage reported for one request."""

    text: str
    input_tokens: int
    output_tokens: int


class TextProvider(Protocol):
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        timeout_seconds: float,
    ) -> ProviderResponse:
        """Return model-generated text and provider-reported token usage."""


class FakeProvider:
    """Return a no-cost, number-free explanation for offline demonstrations."""

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        timeout_seconds: float,
    ) -> ProviderResponse:
        del system_prompt, user_prompt, timeout_seconds
        return ProviderResponse(
            text=json.dumps(
                {
                    "summary": (
                        "The displayed figures come from the deterministic "
                        "calculation. This offline demo can describe concepts "
                        "but does not make or rank financial decisions."
                    ),
                    "risks": [
                        "A projection may differ from actual future cash flow "
                        "if the assumptions change."
                    ],
                    "considerations": ["Which assumptions would you like to review?"],
                    "glossary": [
                        {
                            "term": "EMI",
                            "explanation": (
                                "A fixed periodic loan payment that includes "
                                "principal and interest."
                            ),
                        },
                        {
                            "term": "Emergency fund",
                            "explanation": (
                                "Accessible savings set aside for unexpected "
                                "expenses."
                            ),
                        },
                        {
                            "term": "Opportunity cost",
                            "explanation": (
                                "The value of the next-best use of money or time."
                            ),
                        },
                    ],
                },
                ensure_ascii=False,
            ),
            input_tokens=0,
            output_tokens=0,
        )


class BudgetedProvider:
    """Apply process-local request and conservative USD spend limits."""

    def __init__(
        self,
        provider: TextProvider,
        *,
        input_usd_per_million_tokens: float,
        output_usd_per_million_tokens: float,
        daily_spend_cap_usd: float = 0.25,
        requests_per_minute: int = 5,
        daily_request_limit: int = 25,
        max_output_tokens: int = MAX_OUTPUT_TOKENS,
        clock: Callable[[], float] = monotonic,
        utc_today: Callable[[], date] = lambda: datetime.now(timezone.utc).date(),
    ) -> None:
        prices = (input_usd_per_million_tokens, output_usd_per_million_tokens)
        if any(not isfinite(price) or price <= 0 for price in prices):
            raise ValueError("Token prices must be finite and greater than zero.")
        if not isfinite(daily_spend_cap_usd) or daily_spend_cap_usd <= 0:
            raise ValueError("Daily spending cap must be finite and greater than zero.")
        if requests_per_minute < 1 or daily_request_limit < 1:
            raise ValueError("Request limits must be positive integers.")
        if max_output_tokens < 1:
            raise ValueError("max_output_tokens must be a positive integer.")

        self._provider = provider
        self._input_price = input_usd_per_million_tokens
        self._output_price = output_usd_per_million_tokens
        self._daily_spend_cap = daily_spend_cap_usd
        self._requests_per_minute = requests_per_minute
        self._daily_request_limit = daily_request_limit
        self._max_output_tokens = max_output_tokens
        self._clock = clock
        self._utc_today = utc_today
        self._lock = Lock()
        self._request_times: deque[float] = deque()
        self._current_day = utc_today()
        self._daily_requests = 0
        self._daily_spend = 0.0
        self._reserved_spend = 0.0

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        timeout_seconds: float,
    ) -> ProviderResponse:
        input_token_limit = (
            len(system_prompt.encode("utf-8") + user_prompt.encode("utf-8"))
            + INPUT_TOKEN_OVERHEAD
        )
        reserved_spend = (
            input_token_limit * self._input_price
            + self._max_output_tokens * self._output_price
        ) / TOKENS_PER_MILLION
        self._reserve_request(reserved_spend)

        try:
            response = self._provider.generate(
                system_prompt,
                user_prompt,
                timeout_seconds=timeout_seconds,
            )
        except ProviderError:
            self._record_failed_request(reserved_spend)
            raise

        valid_usage_types = (
            type(response.input_tokens) is int and type(response.output_tokens) is int
        )
        actual_spend = (
            (
                response.input_tokens * self._input_price
                + response.output_tokens * self._output_price
            )
            / TOKENS_PER_MILLION
            if valid_usage_types
            else reserved_spend
        )
        usage_within_bound = (
            valid_usage_types
            and 0 <= response.input_tokens <= input_token_limit
            and 0 <= response.output_tokens <= self._max_output_tokens
            and isfinite(actual_spend)
        )
        self._record_successful_request(reserved_spend, actual_spend)
        if not usage_within_bound:
            raise ProviderError(
                "Provider token usage exceeded the configured safety bound."
            )
        return response

    def _reserve_request(self, reserved_spend: float) -> None:
        now = self._clock()
        today = self._utc_today()
        with self._lock:
            self._reset_day_if_needed(today)
            while self._request_times and self._request_times[0] <= now - 60:
                self._request_times.popleft()
            if len(self._request_times) >= self._requests_per_minute:
                raise ProviderLimitError(
                    "The AI request limit is reached for this minute. "
                    "Deterministic results are unchanged."
                )
            if self._daily_requests >= self._daily_request_limit:
                raise ProviderLimitError(
                    "The AI daily request limit is reached. "
                    "Deterministic results are unchanged."
                )
            if self._daily_spend + self._reserved_spend + reserved_spend > (
                self._daily_spend_cap
            ):
                raise ProviderLimitError(
                    "The AI daily spending cap is reached. "
                    "Deterministic results are unchanged."
                )
            self._request_times.append(now)
            self._daily_requests += 1
            self._reserved_spend += reserved_spend

    def _record_failed_request(self, reserved_spend: float) -> None:
        with self._lock:
            self._reserved_spend -= reserved_spend
            self._daily_spend += reserved_spend

    def _record_successful_request(
        self,
        reserved_spend: float,
        actual_spend: float,
    ) -> None:
        with self._lock:
            self._reserved_spend -= reserved_spend
            self._daily_spend += (
                actual_spend
                if isfinite(actual_spend) and actual_spend >= 0
                else reserved_spend
            )

    def _reset_day_if_needed(self, today: date) -> None:
        if today != self._current_day:
            self._current_day = today
            self._daily_requests = 0
            self._daily_spend = 0.0
            self._reserved_spend = 0.0
            self._request_times.clear()


class AnthropicProvider:
    """Claude Messages API adapter; credentials are read from the environment."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        max_tokens: int = MAX_OUTPUT_TOKENS,
    ) -> None:
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self._model = model or os.environ.get("ANTHROPIC_MODEL")
        self._max_tokens = max_tokens

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        timeout_seconds: float,
    ) -> ProviderResponse:
        if not self._api_key:
            raise ProviderConfigurationError(
                "Set ANTHROPIC_API_KEY to enable Claude explanations."
            )
        if not self._model:
            raise ProviderConfigurationError(
                "Set ANTHROPIC_MODEL to a supported Claude model identifier."
            )
        if not isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be finite and greater than zero")

        try:
            client = Anthropic(api_key=self._api_key, timeout=timeout_seconds)
            response = client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
        except APIError as error:
            raise ProviderError(
                f"Anthropic request failed ({type(error).__name__})."
            ) from error

        text_blocks = [
            block.text for block in response.content if isinstance(block, TextBlock)
        ]
        if not text_blocks:
            raise ProviderError("Anthropic returned no text content.")
        return ProviderResponse(
            text="\n".join(text_blocks),
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )
