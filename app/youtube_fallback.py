"""When YouTube refuses the default way in, quietly try other YouTube "clients".

yt-dlp talks to YouTube the way different apps do (web page, TV app, embedded player, VR headset app).
YouTube's anti-bot checks hit these differently and change often, so one that works today can fail tomorrow.
If the first attempt fails with a sign-in / bot / format error, the next client in the list is tried
automatically. The person only sees the final result.
"""

from __future__ import annotations

import re
from typing import Any

from app.errors import AppError

# First entry = yt-dlp's own default choice. Others avoid the "proof of origin" token requirement for now.
CLIENT_ATTEMPTS: tuple[tuple[str, ...] | None, ...] = (
    None,
    ("tv",),
    ("web_embedded",),
    ("android_vr",),
)

_YOUTUBE = re.compile(r"^https?://([a-z0-9-]+\.)*(youtube\.com|youtu\.be|youtube-nocookie\.com)/", re.I)

_RETRY_HINTS = (
    "sign in to confirm", "not a bot", "requested format is not available", "no title found in player responses",
    "http error 403", "403: forbidden", "javascript runtime", "po token", "po_token",
    "this video is not available", "player response", "unable to extract", "nsig", "signature extraction",
)
# Problems another client cannot fix: don't waste time retrying.
_FINAL_HINTS = (
    "private video", "members-only", "members only", "has been removed", "terminated", "is live", "premieres in",
    "not available in your country", "blocked it in your country", "copyright", "drm", "age-restricted",
    "confirm your age", "unsupported url", "no space", "permission denied",
)


def is_youtube(url: str) -> bool:
    return bool(_YOUTUBE.match(url or ""))


def should_retry(exc: BaseException) -> bool:
    """True when a different YouTube client might succeed where this one failed."""
    if isinstance(exc, AppError):
        return False
    text = str(exc).lower()
    if any(n in text for n in _FINAL_HINTS):
        return False
    return any(n in text for n in _RETRY_HINTS)


def with_client(options: dict[str, Any], clients: tuple[str, ...] | None) -> dict[str, Any]:
    """Copy of ``options`` that makes yt-dlp use ``clients`` for YouTube (None = leave yt-dlp's default)."""
    if not clients:
        return options
    merged = dict(options)
    args = {k: dict(v) for k, v in (options.get("extractor_args") or {}).items()}
    args.setdefault("youtube", {})["player_client"] = list(clients)
    merged["extractor_args"] = args
    return merged


def label(clients: tuple[str, ...] | None) -> str:
    return "default" if not clients else "+".join(clients)
