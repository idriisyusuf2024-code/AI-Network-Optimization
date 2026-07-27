from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken


@database_sync_to_async
def _get_user_from_token(token: str):
    from django.contrib.auth import get_user_model

    user_model = get_user_model()
    try:
        validated_token = AccessToken(token)
        return user_model.objects.get(pk=validated_token["user_id"])
    except (TokenError, user_model.DoesNotExist):
        return AnonymousUser()


class JWTAuthMiddleware(BaseMiddleware):
    """Channels middleware authenticating WebSocket connections via the
    same JWT access tokens used everywhere else in the API.

    Browsers can't set an `Authorization` header during a WebSocket
    handshake, so the token is passed as a query parameter instead:
    `ws://host/ws/telemetry/?token=<access token>`. This is the standard
    workaround for JWT-over-WebSocket and replaces Django's session/cookie
    based `AuthMiddlewareStack`, which has no notion of our JWTs.
    """

    async def __call__(self, scope, receive, send):
        query_string = scope.get("query_string", b"").decode()
        token = parse_qs(query_string).get("token", [None])[0]
        scope["user"] = await _get_user_from_token(token) if token else AnonymousUser()
        return await super().__call__(scope, receive, send)
