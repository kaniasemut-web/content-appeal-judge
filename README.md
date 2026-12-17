# ContentAppealJudge

A GenLayer Intelligent Contract that gives content-moderation decisions a transparent appeal process.

A platform registers its published policy when the contract is deployed. A user whose content was removed files an appeal containing the content, the original decision, and their grounds. The contract asks an LLM to judge the appeal strictly against the registered policy, and validators only accept the outcome when their independent evaluations agree under the Equivalence Principle. The status, confidence score, and reasoning are stored on-chain for anyone to audit.

- Demo: https://kaniasemut-web.github.io/content-appeal-judge/
- Contract (Studio): `0x0669dE09a0Fd4322838783eFf69E894A1Fda1D64`
- Explorer: https://explorer-studio.genlayer.com/address/0x0669dE09a0Fd4322838783eFf69E894A1Fda1D64
- Verified live appeal #1: `overturned`, confidence 99/100.

## Outcomes

The model returns only a confidence score and reasoning — never a status label. Every evaluation (leader and each validator) is normalized (clamped to 0–100) and canonicalized deterministically **before** comparison, and the status is derived from that normalized score:

| Confidence | Status | Meaning |
| --- | --- | --- |
| 70–100 | `overturned` | The appeal succeeds; the original decision was wrong under the policy. |
| 40–69 | `escalated` | Too close to call; a human reviewer should decide. |
| 0–39 | `upheld` | The original decision stands. |

Comparison requires the **same derived status**: 69 (`escalated`) vs 70 (`overturned`) is not equivalent, even with a 1-point score gap and the same decisive clause. Any status label a model emits is ignored, and the compared, derived status is what is persisted on-chain.

Boundary tests (69/70 and 39/40, including contradictory model labels):

```bash
python -m unittest discover -s tests -v
```

## Methods

- `__init__(policy)` — deploy with the platform's published moderation policy. The deployer is recorded as owner.
- `file_appeal(content, original_decision, grounds)` — file and adjudicate an appeal in one transaction; returns the new appeal ID.
- `get_appeal(appeal_id)` — read the stored status, confidence, and reasoning.
- `get_policy()` / `get_appeal_count()` — read the registered policy and total appeals.
- `update_policy(new_policy)` — owner-only policy update.

## Security notes

- Content and grounds are treated strictly as untrusted data; the judging prompt instructs the model to decide only against the registered policy text.
- The Equivalence Principle requires identical derived status, confidence within 15 points, and the same decisive policy clause.
- Appeal IDs are assigned by the contract and outcomes are immutable once recorded.
