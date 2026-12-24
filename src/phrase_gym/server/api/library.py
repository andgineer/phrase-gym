from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.api.paging import Limit, Offset
from phrase_gym.server.contracts import (
    LessonPage,
    PhraseDetails,
    PhrasePage,
    RecordingPage,
)
from phrase_gym.server.lesson_choices import LessonChoices
from phrase_gym.server.lesson_contracts import LessonOption, PhraseMove
from phrase_gym.server.lesson_membership import UnknownLessonError
from phrase_gym.server.library import LibraryService
from phrase_gym.server.phrase_membership import PhraseMembership

SearchText = Annotated[str, Query(max_length=200)]


def library_routes(
    library: LibraryService,
    lessons: LessonChoices,
) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/lessons")
    def lesson_choices(
        language: LearningLanguage,
        query: SearchText = "",
        lesson_id: str | None = None,
        offset: Offset = 0,
        limit: Limit = 20,
    ) -> LessonPage:
        return lessons.page(language, query, lesson_id, offset, limit)

    @router.get("/lessons/destinations")
    def lesson_destinations(language: LearningLanguage) -> list[LessonOption]:
        return lessons.destinations(language)

    @router.get("/phrases")
    def find_phrases(
        language: LearningLanguage,
        query: SearchText = "",
        lesson_id: str | None = None,
        offset: Offset = 0,
        limit: Limit = 20,
    ) -> PhrasePage:
        return library.phrases(language, query, lesson_id, offset, limit)

    @router.get("/phrases/{phrase_id}")
    def phrase_details(phrase_id: str) -> PhraseDetails:
        found = library.phrase(phrase_id)
        if not found:
            raise HTTPException(404, "Phrase not found")
        return found

    @router.get("/sentences/{sentence_id}/recordings")
    def sentence_recordings(
        sentence_id: str,
        offset: Offset = 0,
        limit: Limit = 10,
    ) -> RecordingPage:
        found = library.recordings(sentence_id, offset, limit)
        if found is None:
            raise HTTPException(404, "Sentence not found")
        return found

    @router.get("/sentences/{sentence_id}/reference")
    def reference_audio(sentence_id: str) -> FileResponse:
        path = library.reference(sentence_id)
        if not path:
            raise HTTPException(404, "Sentence not found")
        return FileResponse(path, media_type="audio/wav")

    return router


def move_routes(membership: PhraseMembership) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.patch("/phrases/{phrase_id}/lesson")
    def move_phrase(phrase_id: str, request: PhraseMove) -> None:
        try:
            if not membership.move(phrase_id, request.lesson_id):
                raise HTTPException(404, "Phrase not found")
        except UnknownLessonError as error:
            raise HTTPException(404, "This lesson is no longer available.") from error

    return router
