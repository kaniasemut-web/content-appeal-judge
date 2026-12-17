# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

"""
ContentAppealJudge
==================
An Intelligent Contract that gives content-moderation decisions a transparent
appeal process. A platform registers its published policy once; a user whose
content was removed can then file an appeal containing the content, the
original decision, and their grounds for appeal. The contract asks an LLM to
judge the appeal strictly against the registered policy, and validators only
accept the outcome when their independent evaluations agree under the
Equivalence Principle.

The model returns only a confidence score and reasoning -- never a status
label. Every evaluation (leader and each validator) is normalized and
canonicalized deterministically BEFORE comparison: the score is clamped to
0-100 and the status is derived from that normalized score:

* 70-100 -> overturned (the appeal succeeds)
* 40-69  -> escalated  (a human reviewer should decide)
* 0-39   -> upheld     (the original decision stands)

Comparison therefore requires the SAME derived status. In particular a
leader score of 69 (escalated) and a validator score of 70 (overturned) are
NOT equivalent, even though the scores differ by only 1 point. The status
persisted on-chain is the compared, derived status -- never a model label.
"""

from dataclasses import dataclass
from genlayer import *
import json


def _normalized_score(value) -> int:
    """Clamp a model score to an integer in [0, 100]."""
    if isinstance(value, bool):
        raise ValueError("confidence must be a number, not a boolean")
    score = int(round(float(value)))
    if score < 0:
        return 0
    if score > 100:
        return 100
    return score


def _status_for_score(score: int) -> str:
    """Derive the appeal status from a normalized score. Single source of truth."""
    normalized = _normalized_score(score)
    if normalized >= 70:
        return "overturned"
    if normalized >= 40:
        return "escalated"
    return "upheld"


def _canonical_judgement(raw) -> str:
    """
    Parse one model evaluation and return canonical JSON.

    Any status/verdict label the model may emit is ignored. The returned
    status is always derived from the normalized confidence, so the leader
    and validators are compared on the derived status, not on a model label.
    Boundary: 69 -> escalated, 70 -> overturned.
    """
    text = str(raw).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("model did not return a JSON object")
    data = json.loads(text[start:end + 1])
    confidence = _normalized_score(data.get("confidence"))
    return json.dumps(
        {
            "status": _status_for_score(confidence),
            "confidence": confidence,
            "reasoning": str(data.get("reasoning", "")).strip(),
        },
        sort_keys=True,
    )


@allow_storage
@dataclass
class Appeal:
    appellant: str
    content: str
    original_decision: str
    grounds: str
    status: str
    confidence: u256
    reasoning: str


class ContentAppealJudge(gl.Contract):
    owner: Address
    policy: str
    appeals: TreeMap[str, Appeal]
    next_id: u256

    def __init__(self, policy: str):
        self.owner = gl.message.sender_address
        self.policy = policy
        self.next_id = u256(1)

    @gl.public.view
    def get_policy(self) -> str:
        return self.policy

    @gl.public.view
    def get_appeal_count(self) -> int:
        return int(self.next_id) - 1

    @gl.public.view
    def get_appeal(self, appeal_id: str) -> dict:
        appeal = self.appeals.get(appeal_id)
        if appeal is None:
            raise gl.vm.UserError(f"Appeal {appeal_id} not found")
        return {
            "appellant": appeal.appellant,
            "content": appeal.content,
            "original_decision": appeal.original_decision,
            "grounds": appeal.grounds,
            "status": appeal.status,
            "confidence": int(appeal.confidence),
            "reasoning": appeal.reasoning,
        }

    @gl.public.write
    def update_policy(self, new_policy: str) -> None:
        if gl.message.sender_address != self.owner:
            raise gl.vm.UserError("Only the owner can update the policy")
        if not new_policy.strip():
            raise gl.vm.UserError("Policy must not be empty")
        self.policy = new_policy

    @gl.public.write
    def file_appeal(self, content: str, original_decision: str, grounds: str) -> str:
        if not content.strip():
            raise gl.vm.UserError("Content must not be empty")
        if not original_decision.strip():
            raise gl.vm.UserError("Original decision must not be empty")
        if not grounds.strip():
            raise gl.vm.UserError("Grounds must not be empty")

        policy = self.policy

        def judge() -> str:
            prompt = f"""You are an impartial appeals judge for a content platform.
Decide whether the original moderation decision was WRONG under the
platform's published policy. Judge strictly against the policy text.
Do not invent rules that are not in the policy. If the policy is silent
or ambiguous on this content, that counts in favour of the appellant.

PUBLISHED POLICY:
{policy}

CONTENT THAT WAS MODERATED:
{content}

ORIGINAL DECISION:
{original_decision}

APPELLANT'S GROUNDS:
{grounds}

Respond with ONLY a JSON object, no markdown fences, exactly:
{{"confidence": <integer 0-100, how confident you are that the original decision was wrong>, "reasoning": "<2-4 sentences citing the decisive policy clause>"}}
Do NOT include a status or verdict label; the contract derives the status
deterministically from your confidence score."""
            raw = gl.nondet.exec_prompt(prompt)
            return _canonical_judgement(raw)

        principle = (
            "Both evaluations are canonical JSON objects with keys "
            "'status', 'confidence' and 'reasoning'. The status in each "
            "object was already derived deterministically from its "
            "normalized confidence (70-100 = overturned, 40-69 = "
            "escalated, 0-39 = upheld); it is not a free-form model label. "
            "The two evaluations are equivalent ONLY if ALL of these hold: "
            "(1) their derived 'status' values are IDENTICAL -- for "
            "example confidence 69 (escalated) versus 70 (overturned) is "
            "NOT equivalent, and neither is 39 (upheld) versus 40 "
            "(escalated), even if the scores are within tolerance and the "
            "reasoning cites the same clause; "
            "(2) their confidences differ by at most 15 points; and "
            "(3) their reasoning cites the same decisive policy clause "
            "and reaches the same conclusion about that clause. "
            "If the derived statuses differ, the evaluations are NOT "
            "equivalent regardless of score closeness or reasoning."
        )

        result = gl.eq_principle.prompt_comparative(judge, principle)

        data = json.loads(_canonical_judgement(result))
        confidence = _normalized_score(data["confidence"])
        compared_status = _status_for_score(confidence)
        if data["status"] != compared_status:
            raise gl.vm.UserError("Compared status does not match derived status")

        appeal_id = str(int(self.next_id))
        self.next_id = u256(int(self.next_id) + 1)
        self.appeals[appeal_id] = Appeal(
            appellant=str(gl.message.sender_address),
            content=content,
            original_decision=original_decision,
            grounds=grounds,
            status=compared_status,
            confidence=u256(confidence),
            reasoning=str(data.get("reasoning", "")),
        )
        return appeal_id
