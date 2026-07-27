"""Settings used by the automated test suite (pytest.ini points here).

Two production-safety features are counterproductive in a test run and are
disabled here: the login rate limiter (every test authenticates at least
once, so the 10/min production limit is exhausted almost immediately) and
strong password hashing (slows down the hundreds of user fixtures created
across the suite for no security benefit in tests).
"""

from .development import *  # noqa: F401,F403
from .development import REST_FRAMEWORK as _BASE_REST_FRAMEWORK

REST_FRAMEWORK = {
    **_BASE_REST_FRAMEWORK,
    "DEFAULT_THROTTLE_CLASSES": [],
    "DEFAULT_THROTTLE_RATES": {},
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Force off regardless of what's in the real .env — tests must stay
# deterministic and offline, same reason AirControl/SNMP/SSH calls are
# always mocked rather than hitting anything real.
GEMINI_API_KEY = ""
