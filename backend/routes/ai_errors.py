from fastapi import HTTPException

from backend.services.groq_service import AIUnavailableError

_STATUS_AND_DETAIL = {
    "rate_limited": (429, "The AI service is busy right now. Please wait a minute and try again."),
    "timeout": (504, "The AI service took too long to respond. Please try again."),
    "missing_api_key": (503, "The AI service is not configured on the server."),
}
_DEFAULT = (502, "The AI service could not complete the request. Please try again.")


def ai_unavailable_to_http(exc: AIUnavailableError) -> HTTPException:
    status_code, detail = _STATUS_AND_DETAIL.get(exc.reason, _DEFAULT)
    return HTTPException(status_code=status_code, detail=detail)
