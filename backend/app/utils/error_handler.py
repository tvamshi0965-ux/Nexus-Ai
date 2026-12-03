from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    status_code = 500
    detail = "Internal server error"

    def __init__(self, detail: str | None = None, status_code: int | None = None):
        super().__init__(detail or self.detail)
        if detail:
            self.detail = detail
        if status_code:
            self.status_code = status_code


class AIServiceError(AppError):
    status_code = 502
    detail = "AI service error"


class ConversationNotFoundError(AppError):
    status_code = 404
    detail = "Conversation not found"


class UnauthorizedConversationError(AppError):
    status_code = 403
    detail = "You do not have access to this conversation"


class ValidationError(AppError):
    status_code = 400
    detail = "Invalid request"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
