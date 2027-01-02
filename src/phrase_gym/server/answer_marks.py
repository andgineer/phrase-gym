from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from phrase_gym.server.library_changes import changed_by, changes_since
from phrase_gym.server.storage import Database

BROWSER = "phrase-gym-browser"
LIBRARY = "phrase-gym-library"
CHANGED_ELSEWHERE = "phrase-gym-changed-elsewhere"
VERSION = "phrase-gym-version"


class AnswerMarks:
    """Tells on every API answer whether the library or the application changed."""

    def __init__(self, app: ASGIApp, database: Database, version: str) -> None:
        self.app = app
        self.database = database
        self.version = version

    def _marks(self, known: str, browser: str) -> dict[str, str]:
        with self.database.read() as connection:
            mark, elsewhere = changes_since(connection, known, browser)
        marks = {LIBRARY: mark, VERSION: self.version}
        return marks | {CHANGED_ELSEWHERE: "1"} if elsewhere else marks

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        known, browser = headers.get(LIBRARY, ""), headers.get(BROWSER, "")[:64]
        # A mark older than the data only costs a read later; a newer one would hide a change.
        reading = scope["method"] in {"GET", "HEAD"}
        before = await run_in_threadpool(self._marks, known, browser) if reading else None

        async def marked(message: Message) -> None:
            if message["type"] == "http.response.start":
                marks = before or await run_in_threadpool(self._marks, known, browser)
                MutableHeaders(scope=message).update(marks)
            await send(message)

        previous = changed_by.set(browser)
        try:
            await self.app(scope, receive, marked)
        finally:
            changed_by.reset(previous)
