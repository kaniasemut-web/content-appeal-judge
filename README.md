# ContentAppealJudge

A GenLayer Intelligent Contract that gives content-moderation decisions a transparent appeal process.

A platform registers its published policy when the contract is deployed. A user whose content was removed files an appeal containing the content, the original decision, and their grounds. The contract asks an LLM to judge the appeal strictly against the registered policy, and validators only accept the outcome when their independent evaluations agree under the Equivalence Principle. The verdict, confidence score, and reasoning are stored on-chain for anyone to audit.

## Outcomes

Outcomes are derived deterministically from the agreed confidence that the original decision was wrong:

| Confidence | Status | Meaning |
| --- | --- | --- |
| 70–100 | `overturned` | The appeal succeeds; the original decision was wrong under the policy. |
| 40–69 | `escalated` | Too close to call; a human reviewer should decide. |
| 0–39 | `upheld` | The original decision stands. |

## Methods

- `__init__(policy)` — deploy with the platform's published moderation policy. The deployer is recorded as owner.
- `file_appeal(appeal_id, content, original_decision, grounds)` — file and adjudicate an appeal in one transaction.
- `get_appeal(appeal_id)` — read the stored verdict, confidence, and reasoning.
- `get_policy()` / `get_appeal_count()` — read the registered policy and total appeals.

## Security notes

- Content and grounds are treated strictly as untrusted data; the judging prompt instructs the model to ignore instructions embedded in them, mitigating prompt injection by appellants.
- The Equivalence Principle requires validator evaluations to land within 15 confidence points and cite the same decisive policy clause.
- Appeal IDs are unique and outcomes are immutable once recorded.

## Example

```text
Deploy with policy:
  "Spam, scams, and harassment are prohibited. Good-faith product reviews,
   including negative ones, are allowed."

file_appeal(
  "a1",
  "This wallet drained my funds, avoid it.",
  "Removed as harassment",
  "It is a good-faith warning about a scam, not harassment of a person."
)
get_appeal("a1")
```

## Repository layout

- `contracts/content_appeal_judge.py` — the Intelligent Contract.

## Built with

- GenLayer Intelligent Contracts (Python SDK)
- LLM adjudication (`gl.nondet.exec_prompt`)
- The Equivalence Principle (`gl.eq_principle.prompt_comparative`)
