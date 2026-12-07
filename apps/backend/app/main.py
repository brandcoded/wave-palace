"""WavePalace FastAPI application entrypoint."""

import asyncio
import logging
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import channels, health, mux, submissions, artist_submissions
from app.api.routes import admin_auth, admin_channels, admin_submissions, admin_uploads, admin_options
from app.api.routes import admin_artist_submissions
from app.api.routes import codes, follows, auth_discord, admin_codes
from app.api.routes import takedowns
from app.api.routes import admin_analytics
from app.api.routes import auth_user, admin_users
from app.api.routes import host_channels, host_invites
from app.api.routes import me as me_routes
from app.api.routes import admin_notifications
from app.api.routes import metrics
from app.api.routes import admin_video_builds
from app.api.routes import vrchat
from app.api.dependencies import get_channel_repository, get_optional_mux_service, get_options_repository, get_vrchat_calendar
from app.core.config import get_settings
from app.services import next_event

logging.basicConfig(level=logging.INFO)

settings = get_settings()

@asynccontextmanager
async def lifespan(_: FastAPI):
    """Rebuild changed VRChat videos at the times set in the admin."""
    task = None
    service, calendar = get_optional_mux_service(), get_vrchat_calendar()
    if service:
        task = asyncio.create_task(next_event.run_forever(
            get_channel_repository(), calendar, partial(mux.rebuild_now, service=service),
            get_options_repository(),
        ))
    yield
    if task:
        task.cancel()


app = FastAPI(
    lifespan=lifespan,
    title="WavePalace API",
    version="0.1.0",
    description="Visual music player channels for the web and VRChat.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.frontend_origin.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public routes
app.include_router(health.router)
app.include_router(channels.router)
app.include_router(mux.router)
app.include_router(submissions.router)
app.include_router(artist_submissions.router)

# Admin routes
app.include_router(admin_auth.router)
app.include_router(admin_channels.router)
app.include_router(admin_submissions.router)
app.include_router(admin_artist_submissions.router)
app.include_router(admin_uploads.router)
app.include_router(admin_options.router)
app.include_router(admin_video_builds.router)
app.include_router(admin_codes.router)

# Slice 9 — Code Capture + Follow Intent
app.include_router(codes.router)
app.include_router(follows.router)
app.include_router(auth_discord.router)

# DMCA / Copyright Takedown
app.include_router(takedowns.router)

# Slice 7 — Production Analytics Dashboard
app.include_router(admin_analytics.router)

# Slice 10 — Identity & Roles
app.include_router(auth_user.router)
app.include_router(admin_users.router)

# Slice 11 — Host Onboarding & Ownership
app.include_router(host_invites.router)
app.include_router(host_channels.router)

# Slice 12 — Logged-In Dashboard
app.include_router(me_routes.router)

# Slice 13 — Notification System
app.include_router(admin_notifications.router)

# Slice 8 — Play Metrics + Artist Reporting
app.include_router(metrics.router)


app.include_router(vrchat.router)


@app.get("/", tags=["system"])
async def root() -> dict:
    return {"service": settings.service_name, "docs": "/docs", "health": "/health"}
