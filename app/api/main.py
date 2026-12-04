"""Smartchain API uygulaması.

Çalıştırma (geliştirme):  uvicorn app.api.main:app --reload --port 8000
"""
import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone

from fastapi import FastAPI

from app import __version__
from .errors import install_error_handlers
from .logging_setup import setup_logging
from .middleware import TraceMiddleware
from .notify import ConnectionManager, JobWatcher
from .routers import audit_log, auth, calculated_fields, capacity, dashboards, screen_tabs, model_constraints, supplier_limits, material_holds, priorities, production_flow, plan_flow, plan_runs, cleanup, data_quality, data_rules, data_versions, exports, flows, health, imports, integration, jobs, lists, manual_values, master_data, parameters, raw_compare, records, scenarios, system_health, system_owner, templates, transfers, users, validation, ws
from .services import field_definitions
from .settings import get_settings

log = logging.getLogger("smartchain")


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = None
        if settings.job_watch_seconds > 0:
            task = asyncio.create_task(JobWatcher(app.state.notifier, settings.job_watch_seconds).run())
        # Veri sözlüğü: listelerin hesapladığı kolonlar ve alan türü (K-221); arka planda, açılışı bekletmez
        dictionary_task = asyncio.create_task(asyncio.to_thread(field_definitions.sync_on_startup))
        yield
        with suppress(asyncio.CancelledError):
            await dictionary_task
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title="Smartchain API", version=__version__, redoc_url=None,
                  docs_url="/api/docs" if settings.enable_docs else None,
                  openapi_url="/api/openapi.json" if settings.enable_docs else None, lifespan=lifespan)
    app.state.notifier = ConnectionManager()
    app.state.started_at = datetime.now(timezone.utc)
    app.add_middleware(TraceMiddleware)
    install_error_handlers(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(jobs.router, prefix="/api")
    app.include_router(data_versions.router, prefix="/api")
    app.include_router(exports.router, prefix="/api")
    app.include_router(users.router, prefix="/api")
    app.include_router(system_owner.router, prefix="/api")
    app.include_router(calculated_fields.router, prefix="/api")
    app.include_router(screen_tabs.router, prefix="/api")
    app.include_router(dashboards.router, prefix="/api")
    app.include_router(system_health.router, prefix="/api")
    app.include_router(audit_log.router, prefix="/api")
    app.include_router(capacity.router, prefix="/api")
    app.include_router(model_constraints.router, prefix="/api")
    app.include_router(supplier_limits.router, prefix="/api")
    app.include_router(material_holds.router, prefix="/api")
    app.include_router(priorities.router, prefix="/api")
    app.include_router(templates.router, prefix="/api")
    app.include_router(imports.router, prefix="/api")
    app.include_router(integration.router, prefix="/api")
    app.include_router(validation.router, prefix="/api")
    app.include_router(data_rules.router, prefix="/api")
    app.include_router(transfers.router, prefix="/api")
    app.include_router(cleanup.router, prefix="/api")
    app.include_router(raw_compare.router, prefix="/api")
    app.include_router(flows.router, prefix="/api")
    app.include_router(master_data.router, prefix="/api")
    app.include_router(manual_values.router, prefix="/api")
    app.include_router(records.router, prefix="/api")
    app.include_router(production_flow.router, prefix="/api")
    app.include_router(plan_flow.router, prefix="/api")
    app.include_router(plan_runs.router, prefix="/api")
    app.include_router(data_quality.router, prefix="/api")
    app.include_router(parameters.router, prefix="/api")
    app.include_router(scenarios.router, prefix="/api")
    for r in lists.routers:
        app.include_router(r, prefix="/api")
    app.include_router(ws.router, prefix="/api")
    log.info("Smartchain API %s başladı", __version__)
    return app


app = create_app()
