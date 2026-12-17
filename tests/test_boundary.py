"""Boundary tests: status is derived from the normalized score.

Run with: python -m unittest discover -s tests -v
The genlayer module is stubbed so the pure normalization helpers can be
tested outside GenVM.
"""

import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path


def _load_contract():
    genlayer = types.ModuleType("genlayer")

    class _Public:
        def _decorator(self, fn=None, **kwargs):
            if fn is None:
                return lambda f: f
            return fn

        write = _decorator
        view = _decorator

    class _Contract:
        pass

    class _VM:
        class UserError(Exception):
            pass

    gl = types.SimpleNamespace(
        Contract=_Contract,
        public=_Public(),
        vm=_VM,
        message=types.SimpleNamespace(sender_address="0x0"),
        nondet=types.SimpleNamespace(),
        eq_principle=types.SimpleNamespace(),
    )
    genlayer.gl = gl
    genlayer.Address = str
    genlayer.TreeMap = dict
    genlayer.u256 = int
    genlayer.allow_storage = lambda cls: cls
    genlayer.__all__ = ["gl", "Address", "TreeMap", "u256", "allow_storage"]
    sys.modules["genlayer"] = genlayer

    path = Path(__file__).resolve().parents[1] / "contracts" / "content_appeal_judge.py"
    spec = importlib.util.spec_from_file_location("content_appeal_judge", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


contract = _load_contract()


class StatusBoundaryTest(unittest.TestCase):
    def test_69_escalated_70_overturned(self):
        self.assertEqual(contract._status_for_score(69), "escalated")
        self.assertEqual(contract._status_for_score(70), "overturned")
        self.assertNotEqual(
            contract._status_for_score(69), contract._status_for_score(70)
        )

    def test_39_upheld_40_escalated(self):
        self.assertEqual(contract._status_for_score(39), "upheld")
        self.assertEqual(contract._status_for_score(40), "escalated")

    def test_canonical_ignores_model_status_label(self):
        at_69 = json.loads(
            contract._canonical_judgement(
                '{"confidence": 69, "status": "overturned", "reasoning": "clause 2"}'
            )
        )
        at_70 = json.loads(
            contract._canonical_judgement(
                '{"confidence": 70, "status": "escalated", "reasoning": "clause 2"}'
            )
        )
        self.assertEqual(at_69["status"], "escalated")
        self.assertEqual(at_70["status"], "overturned")
        # Same clause and 1-point score gap must not make them equivalent:
        # the derived statuses that comparison requires to match differ.
        self.assertNotEqual(at_69["status"], at_70["status"])

    def test_score_is_normalized_before_deriving_status(self):
        self.assertEqual(contract._normalized_score(-5), 0)
        self.assertEqual(contract._normalized_score(105), 100)
        clamped = json.loads(
            contract._canonical_judgement('{"confidence": 105, "reasoning": "x"}')
        )
        self.assertEqual(clamped["confidence"], 100)
        self.assertEqual(clamped["status"], "overturned")


if __name__ == "__main__":
    unittest.main()
