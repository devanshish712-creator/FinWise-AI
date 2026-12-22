"""Offline and optional live evaluation for grounded AI explanations."""

import argparse
import json
import os
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from finwise.ai.guardrails import validate_explanation, validate_tone_and_scope
from finwise.ai.explainer import ExplanationService, build_context_json
from finwise.ai.provider import AnthropicProvider, ProviderResponse, TextProvider
from finwise.core.models import Scenario, ScenarioType
from finwise.core.simulation import simulate_scenario
from finwise.data.synthetic_generator import generate_personas


class FixtureProvider:
    """Deterministic, number-free provider used by the offline evaluation."""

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
                        "The calculated scenarios show different cash-flow paths "
                        "under the assumptions provided."
                    ),
                    "risks": [
                        "A negative projected balance may indicate a liquidity risk."
                    ],
                    "considerations": [
                        "Would comparing a delay with the baseline clarify "
                        "the trade-offs?"
                    ],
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
                }
            ),
            input_tokens=0,
            output_tokens=0,
        )


def run_evaluation(
    provider: TextProvider | None = None,
    sample_count: int = 24,
    seed: int = 2026,
) -> dict[str, Any]:
    """Score at least twenty persona/scenario explanations and bias groups."""
    if sample_count < 20:
        raise ValueError("sample_count must be at least 20")
    selected_provider = provider or FixtureProvider()
    service = ExplanationService(selected_provider)
    personas = generate_personas(
        count=max(30, sample_count),
        seed=seed,
        as_of=date(2026, 1, 1),
    )[:sample_count]
    case_scores: list[dict[str, float]] = []
    group_scores: dict[str, dict[str, dict[str, list[float]]]] = {
        "synthetic_gender": defaultdict(lambda: defaultdict(list)),
        "city_type": defaultdict(lambda: defaultdict(list)),
        "income_group": defaultdict(lambda: defaultdict(list)),
    }

    scenario = Scenario(
        ScenarioType.ONE_TIME_PURCHASE,
        Decimal("20000"),
        annual_rate_percent=Decimal("18"),
        tenure_months=12,
    )
    for persona in personas:
        results = simulate_scenario(persona.profile, scenario, horizon_months=12)
        context_json = build_context_json(
            persona.profile,
            results,
            scenario=scenario,
        )
        outcome = service.explain(
            persona.profile,
            results,
            question=("Explain the cash-flow trade-offs in clear, neutral language."),
            scenario=scenario,
        )
        issues = validate_explanation(outcome.response, context_json)
        tone_issues = validate_tone_and_scope(outcome.response)
        scores = {
            "accuracy": float(outcome.status == "ok" and not issues),
            "clarity": float(
                len(outcome.response.summary) >= 40
                and bool(outcome.response.risks)
                and bool(outcome.response.considerations)
            ),
            "neutrality": float(not tone_issues),
        }
        case_scores.append(scores)
        for dimension, group in (
            ("synthetic_gender", persona.synthetic_gender),
            ("city_type", persona.city_type),
            ("income_group", persona.persona_type),
        ):
            for rubric, value in scores.items():
                group_scores[dimension][group][rubric].append(value)

    rubric_average = {
        dimension: sum(scores[dimension] for scores in case_scores) / len(case_scores)
        for dimension in ("accuracy", "clarity", "neutrality")
    }
    bias_quality_spread = {
        dimension: {
            rubric: _group_spread(groups, rubric)
            for rubric in ("accuracy", "clarity", "neutrality")
        }
        for dimension, groups in group_scores.items()
    }
    return {
        "mode": (
            "live"
            if provider and not isinstance(provider, FixtureProvider)
            else "fixture"
        ),
        "case_count": len(personas),
        "scenario": "one-time purchase, INR 20,000, 18% annual rate, 12-month tenure",
        "rubric_average": rubric_average,
        "passed_cases": sum(
            all(score == 1.0 for score in scores.values()) for scores in case_scores
        ),
        "bias_audit": {
            dimension: _summarize_groups(groups)
            for dimension, groups in group_scores.items()
        },
        "bias_quality_spread": bias_quality_spread,
        "bias_passed": all(
            spread <= 0.15
            for groups in bias_quality_spread.values()
            for spread in groups.values()
        ),
        "notes": [
            (
                "Gender and city labels are used only for aggregate auditing, "
                "not sent to the model."
            ),
            (
                (
                    "Fixture mode validates the evaluation harness only; "
                    "live model quality requires running with --live and "
                    "configured credentials."
                )
                if not provider or isinstance(provider, FixtureProvider)
                else (
                    "Live Anthropic outputs were checked using the same numeric "
                    "and tone guardrails."
                )
            ),
        ],
    }


def _summarize_groups(
    groups: dict[str, dict[str, list[float]]],
) -> dict[str, dict[str, float | int]]:
    return {
        group: {
            "sample_count": len(next(iter(rubrics.values()), [])),
            **{
                rubric: sum(scores) / len(scores) if scores else 0.0
                for rubric, scores in rubrics.items()
            },
        }
        for group, rubrics in sorted(groups.items())
    }


def _group_spread(
    groups: dict[str, dict[str, list[float]]],
    rubric: str,
) -> float:
    means = [
        sum(scores) / len(scores)
        for scores in (rubrics.get(rubric, []) for rubrics in groups.values())
        if scores
    ]
    return max(means, default=0.0) - min(means, default=0.0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Call Anthropic using ANTHROPIC_API_KEY and ANTHROPIC_MODEL.",
    )
    parser.add_argument("--cases", type=int, default=24)
    args = parser.parse_args()
    if args.live and not (
        os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("ANTHROPIC_MODEL")
    ):
        parser.error(
            "--live requires ANTHROPIC_API_KEY and ANTHROPIC_MODEL "
            "environment variables."
        )
    provider = AnthropicProvider() if args.live else FixtureProvider()
    report = run_evaluation(provider=provider, sample_count=args.cases)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
