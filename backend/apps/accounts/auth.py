from rest_framework.authentication import SessionAuthentication


class SessionAuth401(SessionAuthentication):
    """Session auth that answers 401 (not 403) when unauthenticated."""

    def authenticate_header(self, request):
        return "Session"
