"""Week 9: the LLM client and the spam filters, built from environment variables.

Each is created once (lru_cache) and injected with FastAPI's Depends, so tests replace them
with fakes through app.dependency_overrides and never touch a network or a model.
"""
import logging
from functools import lru_cache

from app.llm.client import ChatClient, HttpChatClient, LLMConfig
from app.moderation.spam import (
    ClassifierSpamFilter,
    LLMSpamFilter,
    OffSpamFilter,
    SpamFilter,
    make_spam_filter,
    spam_filter_kind,
)

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_llm_client() -> ChatClient:
    return HttpChatClient(LLMConfig.from_env())


@lru_cache(maxsize=1)
def get_spam_filter() -> SpamFilter:
    """The ACTIVE filter (SPAM_FILTER=classifier|llm|off, default classifier)."""
    try:
        return make_spam_filter(spam_filter_kind(), get_llm_client())
    except ValueError as exc:
        log.warning("%s: spam filtering is off", exc)
        return OffSpamFilter()


@lru_cache(maxsize=1)
def get_moderation_filters() -> dict[str, SpamFilter]:
    """BOTH filters, whatever SPAM_FILTER says (POST /moderation/check compares them)."""
    return {"classifier": ClassifierSpamFilter(), "llm": LLMSpamFilter(get_llm_client())}
