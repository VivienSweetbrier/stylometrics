# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fail-closed environment-backed admin authentication for ThreatVector UI."""

from __future__ import annotations

import hmac
import os
from typing import Mapping, Optional


def verify_admin_password(
    password: str,
    env: Optional[Mapping[str, str]] = None,
) -> bool:
    """
    Validate an admin password against `SYNOPTICS_ADMIN_PASSWORD` using constant-time
    comparison. Fails closed (returns False) if the env var is unset or empty.
    """
    source_env = os.environ if env is None else env
    expected = source_env.get("SYNOPTICS_ADMIN_PASSWORD", "")
    if not expected or not isinstance(password, str) or not password:
        return False
    return hmac.compare_digest(password.encode("utf-8"), expected.encode("utf-8"))
