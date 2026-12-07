"""Week 9: no test may reach a network or load a model.

By default every test gets fakes for the LLM client and the spam filters; a test that needs a
specific behaviour sets its own app.dependency_overrides (they are cleared after each test).
"""
import pytest

from app.api.dependencies import get_llm_client, get_moderation_filters, get_spam_filter
from app.main import app
from tests.fakes_ai import FakeChatClient, FakeSpamFilter


@pytest.fixture(autouse=True)
def no_real_models():
    app.dependency_overrides[get_llm_client] = lambda: FakeChatClient([])
    app.dependency_overrides[get_spam_filter] = lambda: FakeSpamFilter(fail=True)
    app.dependency_overrides[get_moderation_filters] = lambda: {
        "classifier": FakeSpamFilter(fail=True), "llm": FakeSpamFilter(fail=True)}
    yield
    app.dependency_overrides.clear()
