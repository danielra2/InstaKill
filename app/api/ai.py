"""Week 9: HTTP edge for POST /funnyfy and POST /moderation/check. No stack traces leave here."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.dependencies import get_llm_client, get_moderation_filters
from app.llm.client import ChatClient, LLMUnavailableError
from app.moderation.spam import Category, SpamFilter, timed_check
from app.services.funnyfy_service import (
    MAX_TEXT_LENGTH,
    FunnyfyResult,
    FunnyfyService,
    InvalidTextError,
    NoValidToolCallError,
)

router = APIRouter()


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_LENGTH)


def get_funnyfy_service(client: ChatClient = Depends(get_llm_client)) -> FunnyfyService:
    return FunnyfyService(client)


@router.post("/funnyfy", response_model=FunnyfyResult)
def funnyfy(body: TextIn, service: FunnyfyService = Depends(get_funnyfy_service)) -> FunnyfyResult:
    """A funnier version of `text`. A suggestion only: nothing is saved."""
    try:
        return service.funnyfy(body.text)
    except InvalidTextError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=503, detail="The language model is unavailable or too slow.") from exc
    except NoValidToolCallError as exc:
        raise HTTPException(status_code=502, detail="The language model did not return a valid rewrite.") from exc


class FilterResult(BaseModel):
    verdict: str | None  # "spam", "ok", or null when the filter failed
    latency_ms: float
    error: str | None = None


class LLMFilterResult(FilterResult):
    category: Category | None = None
    reason: str | None = None


class ModerationResult(BaseModel):
    text: str
    classifier: FilterResult
    llm: LLMFilterResult


class ModerationIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/moderation/check", response_model=ModerationResult)
def moderation_check(
    body: ModerationIn, filters: dict[str, SpamFilter] = Depends(get_moderation_filters)
) -> ModerationResult:
    """Runs BOTH filters on `text`, saves nothing. A failing filter gives verdict null."""
    verdict, ms, error = timed_check(filters["classifier"], body.text)
    classifier = FilterResult(verdict=verdict.status if verdict else None, latency_ms=ms, error=error)
    verdict, ms, error = timed_check(filters["llm"], body.text)
    llm = LLMFilterResult(verdict=verdict.status if verdict else None, latency_ms=ms, error=error,
                          category=verdict.category if verdict else None,
                          reason=verdict.reason if verdict else None)
    return ModerationResult(text=body.text, classifier=classifier, llm=llm)
