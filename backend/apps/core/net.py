"""Client address helper. X-Forwarded-For is client-controlled, so it is only trusted for a known proxy count."""
from django.conf import settings


def client_ip(request):
    remote = request.META.get("REMOTE_ADDR", "") or ""
    count = getattr(settings, "TRUSTED_PROXY_COUNT", 0)
    if count <= 0:
        return remote
    hops = [h.strip() for h in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if h.strip()]
    # With N trusted proxies each appending one entry, the real client is the Nth entry from the right;
    # anything the client prepended itself sits further left and is ignored.
    return hops[-count] if len(hops) >= count else remote


def ip_is_meaningful():
    """Per-IP limits only make sense if the address identifies the client (not a shared proxy)."""
    return not (settings.BEHIND_PROXY and settings.TRUSTED_PROXY_COUNT <= 0)
