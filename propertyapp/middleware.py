"""Keeps a visitor signed in while they are active, without a database write on every page."""
import time

REFRESH_AFTER = 60  # seconds


class KeepSessionAlive:
    """Renews the session at most once a minute, which restarts its expiry timer."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        session = getattr(request, 'session', None)
        if session is not None and not session.is_empty():
            now = int(time.time())
            seen = session.get('_seen', 0)
            # Checked again: reading an expired session leaves it empty.
            if not session.is_empty() and now - seen >= REFRESH_AFTER:
                session['_seen'] = now
        return response
