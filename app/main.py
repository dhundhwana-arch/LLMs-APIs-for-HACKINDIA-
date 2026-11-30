"""FastAPI application entry point for LLM API LAB."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import get_settings
from app.schemas import ErrorResponse
from app.services.error_handler import LLMAppError, generate_request_id, sanitize_message
from app.services.usage_tracker import usage_tracker

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app() -> FastAPI:
    settings = get_settings()
    usage_tracker.set_pricing_table(settings.model_pricing)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Practical LLM API demonstration platform by Divyesh Bambhaniya "
            "for HackIndia — covering safe API calls, message engineering, SSE streaming, "
            "structured JSON validation, error handling, and token/cost tracking."
        ),
    )

    @application.exception_handler(LLMAppError)
    async def handle_llm_app_error(request: Request, exc: LLMAppError) -> JSONResponse:
        request_id = generate_request_id()
        body = ErrorResponse(
            error_code=exc.error_code,
            message=exc.message,
            status_code=exc.status_code,
            retryable=exc.retryable,
            request_id=request_id,
            retry_after_seconds=exc.retry_after_seconds,
        ).dict()
        headers = {"X-Request-ID": request_id}
        if exc.retry_after_seconds is not None:
            headers["Retry-After"] = str(exc.retry_after_seconds)
        return JSONResponse(status_code=exc.status_code, content=body, headers=headers)

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = generate_request_id()
        first_err = exc.errors()[0] if exc.errors() else {"msg": "Invalid request payload."}
        field_loc = ".".join(str(part) for part in first_err.get("loc", []))
        msg = sanitize_message(f"Validation error at '{field_loc}': {first_err.get('msg')}")
        body = ErrorResponse(
            error_code="invalid_request",
            message=msg,
            status_code=422,
            retryable=False,
            request_id=request_id,
        ).dict()
        return JSONResponse(status_code=422, content=body, headers={"X-Request-ID": request_id})

    application.include_router(router)
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @application.get("/", include_in_schema=False)
    async def serve_dashboard() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "index.html"))

    return application


app = create_app()
