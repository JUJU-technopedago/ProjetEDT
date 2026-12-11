"""Application FastAPI : routeur ``/api`` protégé et format d'erreur ``{code, params, details}``."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from edt.adapters.db.backup import MigrationBackupError
from edt.adapters.db.engine import (
    DatabaseNewerThanCodeError,
    create_session_factory,
    create_sqlite_engine,
    upgrade_database,
)
from edt.adapters.db.repositories import (
    SqlAbsenceRepository,
    SqlAccountRepository,
    SqlCourseTypeRepository,
    SqlEstablishmentRepository,
    SqlHolidayRepository,
    SqlMonthRepository,
    SqlRoomRepository,
    SqlSessionRepository,
    SqlTeacherRepository,
)
from edt.adapters.holidays.registry import build_sources, regions, supported_countries
from edt.adapters.images.logo import LogoImageConverter
from edt.adapters.security.argon2 import Argon2idPasswordHasher
from edt.application.absences import AbsenceService
from edt.application.auth import AuthService, SystemClock
from edt.application.course_types import CourseTypeService
from edt.application.establishments import EstablishmentService
from edt.application.holidays import HolidayService
from edt.application.months import MonthService
from edt.application.rooms import RoomService
from edt.application.teachers import TeacherService
from edt.config import Settings, get_settings
from edt.domain.codes import Code
from edt.logging_config import configure_logging
from edt.web import (
    absences,
    auth,
    course_types,
    establishment_settings,
    establishments,
    holidays,
    months,
    rooms,
    teachers,
)
from edt.web.access_log import AccessLogMiddleware
from edt.web.errors import ApiError, ErrorResponse, error_response
from edt.web.security import SecurityMiddleware
from edt.web.spa import SpaStaticFiles

__all__ = ["ErrorResponse", "app", "create_app", "error_response", "router"]

logger = logging.getLogger("edt")


class HealthResponse(BaseModel):
    """État de santé du serveur."""

    status: Literal["ok"]


# Toutes les routes /api passent par require_session, sauf auth.PUBLIC_ROUTES.
router = APIRouter(
    prefix="/api",
    dependencies=[Depends(auth.require_session)],
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)


@router.get("/health", response_model=HealthResponse, operation_id="get_health")
def get_health() -> HealthResponse:
    return HealthResponse(status="ok")


router.include_router(auth.router)
router.include_router(establishments.router)
router.include_router(establishment_settings.router)
router.include_router(establishment_settings.countries_router)
router.include_router(rooms.router)
router.include_router(course_types.router)
router.include_router(teachers.router)
router.include_router(absences.router)
router.include_router(holidays.router)
router.include_router(months.router)


async def _api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
    response = error_response(exc.status_code, exc.code, exc.params, headers=exc.headers)
    if exc.clear_session_cookie:
        auth.clear_session_cookie(response)
    return response


async def _http_exception_handler(
    _request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    headers = getattr(exc, "headers", None)
    if exc.status_code == 404:
        return error_response(404, Code.RESSOURCE_INTROUVABLE, headers=headers)
    if exc.status_code >= 500:
        return error_response(exc.status_code, Code.ERREUR_INTERNE, headers=headers)
    return error_response(exc.status_code, Code.REQUETE_INVALIDE, headers=headers)


async def _validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = [
        {"loc": list(err.get("loc", ())), "type": err.get("type", "")}
        for err in exc.errors()
    ]
    return error_response(422, Code.REQUETE_INVALIDE, details=details)


async def _unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("erreur non gérée", exc_info=exc)
    return error_response(500, Code.ERREUR_INTERNE)


def _lifespan(settings: Settings, holiday_transport: httpx.BaseTransport | None):  # noqa: ANN202
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        configure_logging()
        logger.info("base de donnees", extra={"database_path": str(settings.database_path)})
        engine = create_sqlite_engine(settings.database_path)
        try:
            upgrade_database(engine)
        except (MigrationBackupError, DatabaseNewerThanCodeError) as exc:
            # Arrêt du serveur : on ne migre jamais une base sans copie de sécurité.
            logger.error("demarrage interrompu", extra={"reason": str(exc)})
            engine.dispose()
            raise
        session_factory = create_session_factory(engine)
        accounts = SqlAccountRepository(session_factory)
        clock = SystemClock()
        room_repository = SqlRoomRepository(session_factory)
        course_type_repository = SqlCourseTypeRepository(session_factory)
        teacher_repository = SqlTeacherRepository(session_factory)
        establishment_repository = SqlEstablishmentRepository(session_factory)
        holiday_repository = SqlHolidayRepository(session_factory)
        absence_repository = SqlAbsenceRepository(session_factory)
        holiday_sources = build_sources(holiday_transport)
        application.state.auth_service = AuthService(
            accounts=accounts,
            sessions=SqlSessionRepository(session_factory),
            hasher=Argon2idPasswordHasher(),
            clock=clock,
            session_ttl=timedelta(hours=settings.session_ttl_hours),
        )
        application.state.establishment_service = EstablishmentService(
            accounts=accounts,
            establishments=establishment_repository,
            clock=clock,
            logos=LogoImageConverter(),
            rooms=room_repository,
            course_types=course_type_repository,
            teachers=teacher_repository,
            holidays=holiday_repository,
            absences=absence_repository,
            countries=supported_countries(),
            regions=regions(),
        )
        application.state.room_service = RoomService(rooms=room_repository, clock=clock)
        application.state.course_type_service = CourseTypeService(
            course_types=course_type_repository, clock=clock
        )
        application.state.teacher_service = TeacherService(
            teachers=teacher_repository,
            clock=clock,
            establishments=establishment_repository,
            absences=absence_repository,
        )
        application.state.absence_service = AbsenceService(
            absences=absence_repository, establishments=establishment_repository
        )
        application.state.holiday_service = HolidayService(
            holidays=holiday_repository,
            official=holiday_sources.official,
            fallback=holiday_sources.fallback,
            clock=clock,
        )
        application.state.month_service = MonthService(
            months=SqlMonthRepository(session_factory),
            rooms=room_repository,
            course_types=course_type_repository,
            teachers=teacher_repository,
            holidays=holiday_repository,
            clock=clock,
        )
        try:
            yield
        finally:
            holiday_sources.close()
            engine.dispose()

    return lifespan


def create_app(
    settings: Settings | None = None, holiday_transport: httpx.BaseTransport | None = None
) -> FastAPI:
    """``holiday_transport`` remplace le réseau des sources de jours fériés (tests)."""
    settings = settings or get_settings()
    docs = settings.is_development
    application = FastAPI(
        title="Emploi du temps",
        version="0.1.0",
        docs_url="/api/docs" if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
        lifespan=_lifespan(settings, holiday_transport),
    )
    application.include_router(router)
    if settings.spa_dir is not None:
        # Après le routeur /api : ne reçoit que ce que l'API n'a pas servi.
        application.mount("/", SpaStaticFiles(settings.spa_dir), name="spa")
    application.add_middleware(SecurityMiddleware)
    # Ajouté en dernier : le plus extérieur, il voit aussi les 500 rendues plus bas.
    application.add_middleware(AccessLogMiddleware)
    application.add_exception_handler(ApiError, _api_error_handler)
    application.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    application.add_exception_handler(RequestValidationError, _validation_exception_handler)
    application.add_exception_handler(Exception, _unhandled_exception_handler)
    return application


app = create_app()
