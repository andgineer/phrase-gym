from fastapi import APIRouter, HTTPException, Query
from starlette.concurrency import run_in_threadpool

from phrase_gym.contracts.coach_contracts import CoachClaim, CoachFailure, CoachResult
from phrase_gym.contracts.import_contracts import ImportStatus
from phrase_gym.server.coach_api_contracts import CoachInbox, CoachRequest, CoachSubmission
from phrase_gym.server.coach_inbox import CoachResults
from phrase_gym.server.coach_publication import CoachPublication
from phrase_gym.server.coach_requests import CoachRequests, ForgottenSendError
from phrase_gym.server.coach_wakeup import CoachWakeup
from phrase_gym.server.lesson_membership import UnknownLessonError
from phrase_gym.server.reference_audio import ImportConflictError

NOT_FOUND = "Coach request not found"
# Coach holds one open claim; a daily answer re-checks a connection that broke unnoticed.
MAX_WAIT_SECONDS = 24 * 60 * 60


def coach_inbox_routes(results: CoachResults, wakeup: CoachWakeup) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/coach/inbox")
    def inbox() -> CoachInbox:
        return results.inbox()

    @router.post("/coach/requests/{request_id}/dismiss")
    def dismiss(request_id: str) -> None:
        try:
            results.dismiss(request_id)
        except KeyError as error:
            raise HTTPException(404, NOT_FOUND) from error
        except ValueError as error:
            raise HTTPException(409, str(error)) from error

    @router.post("/coach/requests/{request_id}/retry")
    def retry(request_id: str) -> CoachSubmission:
        try:
            submission = results.retry(request_id)
        except KeyError as error:
            raise HTTPException(404, NOT_FOUND) from error
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        wakeup.notify()
        return submission

    return router


def _submitted(requests: CoachRequests, request: CoachRequest) -> CoachSubmission:
    try:
        return requests.submit(request)
    except ForgottenSendError as error:
        raise HTTPException(
            410,
            "Phrase Gym has no record of this send. Press Send to send it again.",
        ) from error
    except UnknownLessonError as error:
        raise HTTPException(
            404,
            "This lesson is no longer available. Choose another lesson.",
        ) from error
    except ValueError as error:
        status = 409 if isinstance(error, ImportConflictError) else 422
        raise HTTPException(status, str(error)) from error


def coach_routes(
    requests: CoachRequests,
    publication: CoachPublication,
    wakeup: CoachWakeup,
) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.post("/coach/requests")
    def submit_text(request: CoachRequest) -> CoachSubmission:
        submission = _submitted(requests, request)
        wakeup.notify()
        return submission

    @router.post("/imports/{package_id}/result")
    def publish_result(package_id: str, result: CoachResult) -> ImportStatus:
        try:
            return ImportStatus.model_validate(publication.publish(package_id, result))
        except KeyError as error:
            raise HTTPException(404, NOT_FOUND) from error
        except ImportConflictError as error:
            raise HTTPException(409, str(error)) from error

    @router.post("/imports/{package_id}/failure")
    def publish_failure(package_id: str, failure: CoachFailure) -> ImportStatus:
        try:
            return ImportStatus.model_validate(
                requests.fail(package_id, failure.error, failure.retry_helps),
            )
        except KeyError as error:
            raise HTTPException(404, NOT_FOUND) from error
        except ImportConflictError as error:
            raise HTTPException(409, str(error)) from error

    return router


def coach_claim_routes(requests: CoachRequests, wakeup: CoachWakeup) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.post("/imports/coach/next")
    async def next_work(
        wait: float = Query(0, ge=0, le=MAX_WAIT_SECONDS),
    ) -> CoachClaim | None:
        async def check() -> CoachClaim | None:
            return await run_in_threadpool(requests.next_work)

        return await wakeup.claim(check, wait)

    return router
