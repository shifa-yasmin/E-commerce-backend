
from rest_framework_simplejwt.authentication import JWTAuthentication


class CookieJWTAuthentication(JWTAuthentication):

    def authenticate(self, request):

        header = self.get_header(request)

        if header is not None:
            raw_token = self.get_raw_token(header)

            if raw_token is None:
                return None
        else:
            raw_token = request.COOKIES.get("access")

            if not raw_token:
                return None

            raw_token = raw_token.encode("utf-8")

        validated_token = self.get_validated_token(raw_token)

        return self.get_user(validated_token), validated_token
