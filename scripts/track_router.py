"""Route a user request to one of the three content tracks.

Triggers live in config/tracks/*.yaml and stay consistent with
references/three-lines.md. Routing is substring-based over the trigger
list; a request that matches several tracks is reported as ambiguous
instead of being silently resolved.
"""
from __future__ import annotations

from config_manager import ConfigError, load_tracks


class AmbiguousTrackError(ValueError):
    def __init__(self, track_ids: list[str]) -> None:
        self.track_ids = track_ids
        super().__init__(f"Ambiguous track: {', '.join(track_ids)}")


def identify_track(text: str, tracks: dict | None = None) -> list[tuple[str, str]]:
    """Return (track_id, matched_trigger) pairs in config order."""
    if tracks is None:
        tracks = load_tracks()
    hits: list[tuple[str, str]] = []
    for track_id in tracks:
        for trigger in tracks[track_id].get("triggers") or []:
            if trigger and trigger in text:
                hits.append((track_id, trigger))
                break
    return hits


def resolve_track(text: str, tracks: dict | None = None) -> tuple[str | None, list[tuple[str, str]]]:
    """Resolve a request to one track_id, or return (None, []) with no match.

    Raises AmbiguousTrackError when several tracks match, so the caller can
    ask the user instead of guessing.
    """
    hits = identify_track(text, tracks)
    track_ids: list[str] = []
    for track_id, _ in hits:
        if track_id not in track_ids:
            track_ids.append(track_id)
    if not track_ids:
        return None, []
    if len(track_ids) > 1:
        raise AmbiguousTrackError(track_ids)
    return track_ids[0], hits


def route(text: str, tracks: dict | None = None) -> str:
    """Resolve and return a single track_id; raises when ambiguous or unknown."""
    track_id, hits = resolve_track(text, tracks)
    if track_id is None:
        raise ConfigError("No track matched; provide a topic or an explicit track name")
    return track_id
