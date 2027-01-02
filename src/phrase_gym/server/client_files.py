import hashlib
import os
from pathlib import Path

from starlette.datastructures import Headers
from starlette.responses import FileResponse, Response
from starlette.staticfiles import NotModifiedResponse, StaticFiles
from starlette.types import Scope


class ClientFiles(StaticFiles):
    """The built client; only files under ``assets`` carry a content hash in their name."""

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        path = Path(full_path)
        # After a rollback the served file is older than the browser's copy, so dates prove nothing.
        tag = f'"{hashlib.sha256(path.read_bytes()).hexdigest()}"'
        response = FileResponse(
            path,
            status_code=status_code,
            stat_result=stat_result,
            headers={"etag": tag},
        )
        if path.parent.name == "assets":
            response.headers["cache-control"] = "public, max-age=31536000, immutable"
        held = Headers(scope=scope).get("if-none-match", "")
        if tag in [value.strip().removeprefix("W/") for value in held.split(",")]:
            return NotModifiedResponse(response.headers)
        return response
