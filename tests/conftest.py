"""
Mock Apify SDK before any imports so tests run without an Apify account.
"""
import sys
from unittest.mock import MagicMock

# ── Stub out apify + apify_client ─────────────────────────────────────────────
_mock_actor = MagicMock()
_mock_actor.log.info = lambda msg: None
_mock_actor.log.warning = lambda msg: None

_apify_module = MagicMock()
_apify_module.Actor = _mock_actor

sys.modules.setdefault("apify", _apify_module)
sys.modules.setdefault("apify_client", MagicMock())
