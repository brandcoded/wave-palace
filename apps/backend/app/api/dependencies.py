"""Dependency wiring for the API layer."""

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.repositories.channel_repository import ChannelRepository, build_channel_repository
from app.repositories.submission_options_repository import build_submission_options_repository
from app.repositories.submission_repository import build_submission_repository
from app.services.channel_service import ChannelService
from app.services.mux_service import MuxService
from app.services.submission_service import SubmissionService


@lru_cache
def _settings() -> Settings:
    return get_settings()


@lru_cache
def get_channel_repository() -> ChannelRepository:
    """Single shared channel repository.

    Must be a singleton: in seed mode the repository holds the only copy of the
    channel data in memory, so every service (channel + mux) has to read and
    write the SAME instance. Building a fresh repository per service would make
    writes from one service (e.g. the mux clearing muxOutdated) invisible to the
    others, leaving stale state.
    """
    return build_channel_repository(_settings())


@lru_cache
def get_options_repository():
    """Shared so a default cover set in admin is seen everywhere (seed mode too)."""
    return build_submission_options_repository(_settings())


@lru_cache
def get_channel_service() -> ChannelService:
    return ChannelService(get_channel_repository(), get_options_repository())


@lru_cache
def get_mux_service() -> MuxService:
    from app.repositories.r2_repository import R2Repository

    return MuxService(get_channel_repository(), R2Repository(_settings()), get_code_service(), get_vrchat_calendar(), get_options_repository())


def get_optional_mux_service() -> MuxService | None:
    """For automatic rebuilds: None when media storage is not configured."""
    try:
        return get_mux_service()
    except RuntimeError:
        return None


@lru_cache
def get_stream_stats_service():
    from app.services.stream_stats import StreamStatsService, build_stream_stats_repository
    return StreamStatsService(build_stream_stats_repository(_settings()))


@lru_cache
def get_vrchat_play_service():
    from app.services.vrchat_plays import VRChatPlayService, build_vrchat_play_repository
    settings = _settings()
    return VRChatPlayService(
        build_vrchat_play_repository(settings), get_channel_service(), settings.jwt_secret
    )


@lru_cache
def get_vrchat_calendar():
    from app.services.vrchat_calendar import VRChatCalendar
    return VRChatCalendar.from_env()


@lru_cache
def get_submission_service() -> SubmissionService:
    settings = _settings()
    submission_repository = build_submission_repository(settings)
    options_repository = get_options_repository()
    return SubmissionService(submission_repository, options_repository)


@lru_cache
def get_artist_submission_service():
    from app.repositories.artist_submission_repository import build_artist_submission_repository
    from app.services.artist_submission_service import ArtistSubmissionService

    settings = _settings()
    return ArtistSubmissionService(
        build_artist_submission_repository(settings),
        get_options_repository(),
        get_channel_service(),
        settings.r2_public_base_url,
    )


def get_r2_repository():
    from app.repositories.r2_repository import R2Repository

    return R2Repository(_settings())


@lru_cache
def get_code_repository():
    from app.repositories.code_repository import build_code_repository
    return build_code_repository(_settings())


@lru_cache
def get_follow_repository():
    from app.repositories.follow_repository import build_follow_repository
    return build_follow_repository(_settings())


@lru_cache
def get_code_service():
    from app.services.code_service import CodeService
    return CodeService(get_code_repository(), get_channel_repository())


@lru_cache
def get_follow_service():
    from app.services.follow_service import FollowService
    return FollowService(get_follow_repository(), get_code_repository(), get_channel_repository())


@lru_cache
def get_takedown_repository():
    from app.repositories.takedown_repository import build_takedown_repository
    return build_takedown_repository(_settings())


@lru_cache
def get_takedown_service():
    from app.services.takedown_service import TakedownService
    return TakedownService(get_takedown_repository(), _settings())


@lru_cache
def get_analytics_service():
    from app.services.analytics_service import AnalyticsService
    return AnalyticsService(get_channel_repository(), get_follow_repository(), get_code_repository())


@lru_cache
def get_user_repository():
    from app.repositories.user_repository import build_user_repository
    return build_user_repository(_settings())


@lru_cache
def get_session_repository():
    from app.repositories.session_repository import build_session_repository
    return build_session_repository(_settings())


@lru_cache
def get_auth_service():
    from app.services.auth_service import AuthService
    return AuthService(get_user_repository(), get_session_repository(), _settings())


@lru_cache
def get_invite_repository():
    from app.repositories.invite_repository import build_invite_repository
    return build_invite_repository(_settings())


@lru_cache
def get_invite_service():
    from app.services.invite_service import InviteService
    return InviteService(get_invite_repository(), get_channel_repository())


@lru_cache
def get_listen_event_repository():
    from app.repositories.listen_event_repository import build_listen_event_repository
    return build_listen_event_repository(_settings())


@lru_cache
def get_channel_save_repository():
    from app.repositories.channel_save_repository import build_channel_save_repository
    return build_channel_save_repository(_settings())


@lru_cache
def get_notification_repository():
    from app.repositories.notification_repository import build_notification_repository
    return build_notification_repository(_settings())


@lru_cache
def get_listen_history_service():
    from app.services.listen_history_service import ListenHistoryService
    return ListenHistoryService(get_listen_event_repository())


@lru_cache
def get_recommendation_service():
    from app.services.recommendation_service import RecommendationService
    return RecommendationService(get_channel_repository(), get_follow_repository())


@lru_cache
def get_metrics_service():
    from app.repositories.play_event_repository import build_play_event_repository
    from app.services.metrics_service import MetricsService
    return MetricsService(build_play_event_repository(_settings()), get_channel_service())


@lru_cache
def get_throttle_repository():
    from app.repositories.throttle_repository import SeedThrottleRepository, MongoThrottleRepository
    s = _settings()
    if not s.mongodb_uri:
        return SeedThrottleRepository()
    try:
        return MongoThrottleRepository(s.mongodb_uri, s.mongodb_database)
    except Exception:
        return SeedThrottleRepository()


@lru_cache
def get_notification_delivery_service():
    from app.services.notification_delivery_service import NotificationDeliveryService
    return NotificationDeliveryService(
        follow_repo=get_follow_repository(),
        notif_repo=get_notification_repository(),
        throttle_repo=get_throttle_repository(),
        user_repo=get_user_repository(),
        listen_history_svc=get_listen_history_service(),
        settings=_settings(),
    )
