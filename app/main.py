from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from .routers import masters, orders
from .routers.orders import ApiError

app = FastAPI(title="ENCORE API (mock)", version="1.0.0")
app.include_router(masters.router)
app.include_router(orders.router)


def failure(status: int, messages: list[str]) -> JSONResponse:
    return JSONResponse(status_code=status, content={"message": "; ".join(messages)})


@app.exception_handler(ApiError)
def api_error(request: Request, exc: ApiError):
    return failure(exc.status, exc.messages)


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, exc: RequestValidationError):
    messages = []
    for error in exc.errors():
        field = "".join(f"[{part}]" if isinstance(part, int) else f".{part}" for part in error["loc"] if part != "body").lstrip(".")
        messages.append(f"{field}: {error['msg']}")
    return failure(422, messages)


@app.exception_handler(HTTPException)
def http_error(request: Request, exc: HTTPException):
    return failure(exc.status_code, [str(exc.detail)])


@app.exception_handler(Exception)
def system_error(request: Request, exc: Exception):
    return failure(500, ["Unexpected error in ENCORE"])


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
