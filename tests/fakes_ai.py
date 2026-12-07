"""Week 9: fake LLM client and fake spam filter (no network, no model)."""
import json

from app.llm.client import LLMUnavailableError
from app.moderation.spam import SpamFilterError, SpamVerdict


class FakeChatClient:
    """Returns the prepared assistant messages one by one; an Exception in the list is raised."""

    model = "fake-llm"

    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []

    def chat(self, messages, **options):
        self.requests.append({"messages": messages, **options})
        if not self.replies:
            raise LLMUnavailableError("no fake reply left")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def tool_call(name="propose_rewrite", **arguments):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": "call_1", "type": "function",
         "function": {"name": name, "arguments": json.dumps(arguments)}}]}


def text_reply(text):
    return {"role": "assistant", "content": text}


class FakeSpamFilter:
    """Spam when the text contains one of `spam_words`; raises when fail=True."""

    name = "fake"

    def __init__(self, spam_words=("buy now",), fail=False):
        self.spam_words = spam_words
        self.fail = fail
        self.seen = []

    def check(self, text):
        self.seen.append(text)
        if self.fail:
            raise SpamFilterError("fake filter is down")
        return SpamVerdict(is_spam=any(w in text.lower() for w in self.spam_words))
