"""Application service for posts.

Coordinates application behavior around the existing domain models
(`User`, `Post`). It knows nothing about HTTP and never talks to SQLite
directly: storage is reached only through the `PostRepository` protocol,
which a later week will implement on top of `app/db/database.py`.
"""
from typing import Protocol

from app.domain.models import Post, User
from app.moderation.spam import SpamFilter, status_of

MAX_CONTENT_LENGTH = 280


class PostServiceError(Exception):
    """Base class for errors raised by the post service."""


class InvalidPostContentError(PostServiceError):
    """The post content is empty, only whitespace, or too long."""


class UserNotFoundError(PostServiceError):
    """The author of the post does not exist."""


class PostNotFoundError(PostServiceError):
    """Week 9: PATCH of a post that does not exist."""


class PostRepository(Protocol):
    """What the service needs from storage. Implemented later (SQLite)."""

    def get_user(self, user_id: int) -> User | None: ...

    def add_post(self, post: Post) -> Post: ...

    # Week 9, only needed by update_post
    def update_post_content(self, post_id: int, content: str, spam_status: str) -> Post | None: ...


class PostService:
    """Public entry point for post-related application behavior."""

    def __init__(self, repository: PostRepository, spam_filter: SpamFilter | None = None) -> None:
        self._repository = repository
        self._spam_filter = spam_filter  # Week 9: None -> every post is 'unchecked'

    def create_post(self, user_id: int, content: str) -> Post:
        """Validate and create a new post for an existing user.

        Raises:
            InvalidPostContentError: content is blank or longer than
                MAX_CONTENT_LENGTH characters (after trimming whitespace).
            UserNotFoundError: no user with `user_id` exists.
        """
        cleaned = self._clean(content)
        if self._repository.get_user(user_id) is None:
            raise UserNotFoundError(f"User {user_id} does not exist.")

        # Week 9: flagged, never rejected. A failing filter gives 'unchecked'.
        status = status_of(self._spam_filter, cleaned)
        return self._repository.add_post(Post(user_id=user_id, content=cleaned, spam_status=status))

    def update_post(self, post_id: int, content: str) -> Post:
        """Week 9: change the content of a post; the new content is checked again."""
        cleaned = self._clean(content)
        status = status_of(self._spam_filter, cleaned)
        post = self._repository.update_post_content(post_id, cleaned, status)
        if post is None:
            raise PostNotFoundError(f"Post {post_id} does not exist.")
        return post

    @staticmethod
    def _clean(content: str) -> str:
        cleaned = content.strip()
        if not cleaned:
            raise InvalidPostContentError("Post content must not be empty.")
        if len(cleaned) > MAX_CONTENT_LENGTH:
            raise InvalidPostContentError(
                f"Post content must be at most {MAX_CONTENT_LENGTH} characters."
            )
        return cleaned
