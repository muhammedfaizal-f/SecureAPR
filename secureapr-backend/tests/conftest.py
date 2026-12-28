import os
import tempfile

# Tests ALWAYS use a throw-away SQLite database and a temp upload folder,
# so they can never touch your real PostgreSQL data or storage/ folder.
# (Environment variables take priority over .env in pydantic-settings.)
_tmp = tempfile.mkdtemp(prefix="secureapr_test_")
# Optional: set TEST_DATABASE_URL to a SEPARATE, empty PostgreSQL database (e.g. secureapr_test)
# to run the tests against real PostgreSQL. Never point it at your real secureapr database.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_tmp}/test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/storage"
os.environ["SECRET_KEY"] = "test-secret-key-for-unit-tests-only-0123456789"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["RATE_LIMITS_ENABLED"] = "true"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["RATE_LIMITS_ENABLED"] = "true"
os.environ["LLM_PROVIDER"] = "anthropic"
os.environ["LLM_BASE_URL"] = ""
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_REASONING_EFFORT"] = ""