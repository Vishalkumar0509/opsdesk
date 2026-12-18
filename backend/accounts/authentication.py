from rest_framework.authentication import SessionAuthentication


class APIOrSessionAuthentication(SessionAuthentication):
    """Use Django sessions while returning 401 for unauthenticated API calls."""

    def authenticate_header(self, request):
        return "Session"
