from fastapi import APIRouter, HTTPException

from phrase_gym.server.contracts import ReturnPaceChoice, Settings, SettingsChange
from phrase_gym.server.settings import SettingsService


def settings_routes(service: SettingsService) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/settings")
    def settings() -> Settings:
        return service.settings()

    @router.get("/settings/return-paces")
    def return_paces() -> list[ReturnPaceChoice]:
        return service.return_paces()

    @router.patch("/settings")
    def change_settings(changes: SettingsChange) -> Settings:
        try:
            return service.change(changes)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    return router
