from fastapi import APIRouter, HTTPException

from phrase_gym.server.contracts import CleanupStatus, DeletionResult
from phrase_gym.server.deletion import PhraseDeletion
from phrase_gym.server.lesson_contracts import (
    LessonDeletion as LessonDeletionRequest,
)
from phrase_gym.server.lesson_contracts import LessonDeletionPreview, LessonDeletionResult
from phrase_gym.server.lesson_deletion import LessonDeletion


def deletion_routes(deletion: PhraseDeletion, lessons: LessonDeletion) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.delete("/phrases/{phrase_id}")
    def delete_phrase(phrase_id: str) -> DeletionResult:
        result = deletion.delete(phrase_id)
        if not result:
            raise HTTPException(404, "Phrase not found; it may already be deleted")
        return result

    @router.delete("/lessons/{lesson_id}")
    def delete_lesson(
        lesson_id: str,
        request: LessonDeletionRequest | None = None,
    ) -> LessonDeletionPreview | LessonDeletionResult:
        result = lessons.delete(lesson_id, request.confirmation if request else None)
        if result is None:
            raise HTTPException(404, "Lesson not found; it may already be deleted")
        return result

    @router.get("/cleanup")
    def cleanup_status() -> CleanupStatus:
        return deletion.cleanup.status()

    @router.post("/cleanup/retry")
    def retry_cleanup() -> CleanupStatus:
        return deletion.cleanup.retry()

    return router
