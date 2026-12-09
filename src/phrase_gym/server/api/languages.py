from fastapi import APIRouter, HTTPException

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.server.contracts import LanguageLine
from phrase_gym.server.language_line import LanguageLineError, LanguageLineService


def language_routes(service: LanguageLineService) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/languages")
    def language_line() -> LanguageLine:
        return service.line()

    @router.post("/languages/{language}/show")
    def show_language(language: LearningLanguage) -> LanguageLine:
        return service.show(language)

    @router.post("/languages/{language}/hide")
    def hide_language(language: LearningLanguage) -> LanguageLine:
        try:
            return service.hide(language)
        except LanguageLineError as error:
            raise HTTPException(409, str(error)) from error

    @router.delete("/languages/{language}")
    def delete_language(language: LearningLanguage) -> LanguageLine:
        try:
            return service.delete(language)
        except LanguageLineError as error:
            raise HTTPException(409, str(error)) from error

    return router
