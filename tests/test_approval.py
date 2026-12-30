"""One-shot operator approval route (no Docker, no server lifespan)."""
import threading

import pytest
from fastapi import HTTPException

from firebreak import server


def test_approval_cannot_be_changed_after_first_decision():
    old = server.C.pending
    ev = threading.Event()
    server.C.pending = dict(incident="INC-1", action={}, action_hash="a" * 16, specs_hash="b" * 16,
                            shadow_passed=True, event=ev, decision=None)
    try:
        assert server.decide("INC-1", "approve") == {"ok": True, "decision": "approve"}
        assert ev.is_set()
        with pytest.raises(HTTPException) as exc:
            server.decide("INC-1", "reject")
        assert exc.value.status_code == 409
        assert server.C.pending["decision"] == "approve"

        with pytest.raises(HTTPException) as exc:
            server.decide("INC-other", "approve")
        assert exc.value.status_code == 404
        assert server.C.pending["decision"] == "approve"
    finally:
        server.C.pending = old
