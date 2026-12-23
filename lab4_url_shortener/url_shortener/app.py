import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl

from .redis_client import RedisClient
from .repository import CodeAttemptsExhausted, LinkRepository


class LinkCreate(BaseModel):
    url: HttpUrl


class LinkCreated(BaseModel):
    code: str
    short_url: str


class LinkDetails(BaseModel):
    code: str
    url: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    redis = RedisClient(os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
    try:
        app.state.links = LinkRepository(redis)
        app.state.base_url = os.environ.get("BASE_URL", "http://localhost:8080").rstrip("/")
        yield
    finally:
        await redis.aclose()


app = FastAPI(title="Сервис сокращения ссылок", lifespan=lifespan)


@app.post("/links", status_code=201, responses={503: {"description": "Коды исчерпаны"}})
async def create_link(link: LinkCreate, request: Request) -> LinkCreated:
    try:
        code = await request.app.state.links.create(str(link.url))
    except CodeAttemptsExhausted as exc:
        raise HTTPException(status_code=503, detail="No short code available") from exc

    return LinkCreated(code=code, short_url=f"{request.app.state.base_url}/{code}")


@app.get("/links/{code}", responses={404: {"description": "Ссылка не найдена"}})
async def get_link(code: str, request: Request) -> LinkDetails:
    url = await find_url(code, request)
    return LinkDetails(code=code, url=url)


async def find_url(code: str, request: Request) -> str:
    url = await request.app.state.links.get(code)
    if url is None:
        raise HTTPException(status_code=404, detail="Link not found")
    return url


@app.get(
    "/{code}",
    response_class=RedirectResponse,
    status_code=307,
    responses={404: {"description": "Ссылка не найдена"}},
)
async def redirect(code: str, request: Request) -> RedirectResponse:
    return RedirectResponse(await find_url(code, request), status_code=307)
