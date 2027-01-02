import mimetypes
import os
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from phrase_gym.installation import __version__
from phrase_gym.server.answer_marks import AnswerMarks
from phrase_gym.server.api.coach import coach_claim_routes, coach_inbox_routes, coach_routes
from phrase_gym.server.api.deletion import deletion_routes
from phrase_gym.server.api.facts import practice_facts_routes
from phrase_gym.server.api.imports import import_routes
from phrase_gym.server.api.languages import language_routes
from phrase_gym.server.api.library import library_routes, move_routes
from phrase_gym.server.api.practice import practice_card_routes, practice_entry_routes
from phrase_gym.server.api.recordings import recording_routes
from phrase_gym.server.api.settings import settings_routes
from phrase_gym.server.boundary import LocalBoundary, trusted_hosts
from phrase_gym.server.client_files import ClientFiles
from phrase_gym.server.coach_inbox import CoachResults
from phrase_gym.server.coach_publication import CoachPublication
from phrase_gym.server.coach_requests import CoachRequests
from phrase_gym.server.coach_wakeup import CoachWakeup
from phrase_gym.server.completion import PracticeCompletion
from phrase_gym.server.current_practice import CurrentPractice
from phrase_gym.server.daily import DailyPractice
from phrase_gym.server.deletion import PhraseDeletion
from phrase_gym.server.extra import ExtraPractice
from phrase_gym.server.file_cleanup import FileCleanup
from phrase_gym.server.import_notices import ImportNotices
from phrase_gym.server.importer import Importer
from phrase_gym.server.language_line import LanguageLineService
from phrase_gym.server.lesson_choices import LessonChoices
from phrase_gym.server.lesson_deletion import LessonDeletion
from phrase_gym.server.library import LibraryService
from phrase_gym.server.phrase_membership import PhraseMembership
from phrase_gym.server.phrase_practice import PhrasePractice
from phrase_gym.server.practice_facts import PracticeFactsService
from phrase_gym.server.practice_today import TodayPractice
from phrase_gym.server.recording_store import RecordingStore
from phrase_gym.server.settings import SettingsService
from phrase_gym.server.storage import Database
from phrase_gym.server.view_actions import ViewActions


class Health(BaseModel):
    status: str
    version: str


def create_app() -> FastAPI:
    remote_origin = os.environ.get("PHRASE_GYM_TAILSCALE_ORIGIN", "")
    data_dir = Path(os.environ.get("PHRASE_GYM_DATA_DIR", ".data")).resolve()
    database = Database(data_dir)
    cleanup = FileCleanup(database)
    cleanup.retry()
    app = FastAPI(
        title="Phrase Gym",
        version=__version__,
        separate_input_output_schemas=False,
    )
    app.state.database = database
    importer = Importer(database)
    app.state.importer = importer
    app.include_router(import_routes(importer, ImportNotices(database)))
    wakeup = CoachWakeup()
    requests = CoachRequests(database)
    app.include_router(coach_claim_routes(requests, wakeup))
    app.include_router(coach_routes(requests, CoachPublication(database), wakeup))
    app.include_router(coach_inbox_routes(CoachResults(database), wakeup))
    app.include_router(recording_routes(RecordingStore(database)))
    app.state.current = CurrentPractice(database)
    app.state.today = TodayPractice(database)
    app.state.daily = DailyPractice(database)
    app.state.extra = ExtraPractice(database)
    app.state.phrase_practice = PhrasePractice(database)
    app.state.view_actions = ViewActions(database)
    app.state.completion = PracticeCompletion(database)
    app.include_router(
        practice_entry_routes(
            app.state.current,
            app.state.today,
            app.state.daily,
            app.state.extra,
            app.state.phrase_practice,
        ),
    )
    app.include_router(practice_card_routes(app.state.view_actions, app.state.completion))
    app.state.facts = PracticeFactsService(database)
    app.include_router(practice_facts_routes(app.state.facts))
    library = LibraryService(database)
    lessons = LessonChoices(database)
    app.state.lessons = lessons
    app.include_router(library_routes(library, lessons))
    app.include_router(move_routes(PhraseMembership(database)))
    app.state.deletion = PhraseDeletion(database, cleanup)
    app.state.lesson_deletion = LessonDeletion(database, cleanup)
    app.include_router(deletion_routes(app.state.deletion, app.state.lesson_deletion))
    app.include_router(settings_routes(SettingsService(database)))
    app.include_router(language_routes(LanguageLineService(database)))
    app.add_middleware(AnswerMarks, database=database, version=__version__)
    app.add_middleware(LocalBoundary, tailscale_origin=remote_origin)
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=trusted_hosts(remote_origin),
    )

    @app.get("/api/health", response_model=Health)
    def health() -> Health:
        return Health(status="ok", version=__version__)

    mimetypes.add_type("application/manifest+json", ".webmanifest")
    static = Path(__file__).parent / "static"
    if static.is_dir():
        app.mount("/", ClientFiles(directory=static, html=True), name="client")
    return app
