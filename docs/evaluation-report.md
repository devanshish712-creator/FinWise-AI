# Testing and AI evaluation report

## Validation performed

The following checks were run for this report:

| Check | Result |
|---|---:|
| `python -m pytest -q` | 45 passed |
| `python -m scripts.evaluate_ai` | 24 fixture cases passed |
| `python -m ruff check .` | Passed |
| `python -m black --check .` | Passed |
| `python -m compileall -q finwise scripts tests` | Passed |
| Fixture accuracy rubric average | 1.00 |
| Fixture clarity rubric average | 1.00 |
| Fixture neutrality rubric average | 1.00 |
| Maximum group spread in the fixture bias audit | 0.00 |
| Live Anthropic evaluation | Not run |

The automated tests cover known EMI values, zero-interest and long-tenure
schedules, invalid inputs, zero-income/empty profiles, EMI threshold behavior,
score component calculation, neutral comparison deltas and invalid comparison
inputs, negative projected cash flow, scenario variants and stress cases, goal
contribution behavior, persistence, numeric grounding, refusal/fallback paths,
and fixed disclaimers. Provider tests cover timeout forwarding/normalization and
invalid JSON fallback without a live API call. The browser smoke check also
confirmed that missing Claude credentials show the fallback explanation,
glossary, and disclaimer in both Learn and Simulator while deterministic
calculations remain available.
The source was formatted with the configured Black profile; Ruff's standard
error and import checks pass.

## Offline AI harness

The default evaluator uses a deterministic fixture provider, not a language
model. It evaluates 24 synthetic personas on the same one-time purchase
scenario (₹20,000, 18% annual rate, 12 months) with three rubric dimensions:

- **Accuracy:** provider status is `ok` and numeric grounding validation finds
  no unsupported numbers.
- **Clarity:** the summary is at least 40 characters and risks and
  considerations are present.
- **Neutrality:** tone/scope validation finds no prohibited advice.

All 24 fixture cases passed, producing 1.00 for each average. These values
confirm that the evaluation code accepts its known-safe fixture; they are not
measures of Claude performance.

## Bias audit

The evaluator aggregates rubric results across synthetic gender labels, city
types, and persona/income groups. For this fixture run, every group scored 1.00
in all dimensions and the observed max-minus-min score spread was 0.00.
Demographic labels are used only for aggregate reporting and are not serialized
into the model context.

This is a harness check, not evidence that a live model is unbiased. The
sample is small and uneven across synthetic groups, and the fixture response
is the same for every case. A meaningful model audit requires repeated live
evaluations over varied scenarios, human review, and careful interpretation
of subgroup sample sizes.

## Safety and numeric-grounding boundary

- Python calculations are authoritative; the language model receives profile
  facts and calculated outputs as JSON.
- The prompt prohibits calculating, reformatting, or inventing numeric values.
- Pydantic checks the output structure and required glossary terms.
- Guardrails check response numbers against numbers in the serialized context
  and reject prohibited advice language.
- The application adds the disclaimer; provider output cannot replace it.
- Out-of-scope prompts receive a local refusal without calling the provider.
- Missing credentials or invalid provider output use a static fallback.

The regular-expression checks are a defense-in-depth prototype, not a
comprehensive safety proof. No live model call was made for this report, and
no conclusion is made about live accuracy, hallucination rate, or policy
compliance.

## Limitations and next evaluations

- Run `python -m scripts.evaluate_ai --live --cases 24` only with explicit
  credentials and budget approval; capture model identifier and results.
- Add varied scenario types, edge cases, prompt-injection attempts, and
  repeated generations to live evaluation before relying on model output.
- Review outputs with human raters using a documented rubric.
- Do not interpret the heuristic health score or projected balance as a
  recommendation or prediction.
- No ML forecast was built, so there is no ML-vs-moving-average benchmark.
