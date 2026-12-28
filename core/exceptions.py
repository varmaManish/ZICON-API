from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


class BaseAPIException(APIException):
    default_code = "ERROR"

    def __init__(self, code=None, message=None, status_code=None, details=None):
        super().__init__(detail=message or self.default_detail, code=code or self.default_code)
        if status_code:
            self.status_code = status_code
        self.details = details or {}


class AuthenticationException(BaseAPIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Authentication credentials were not provided or are invalid."
    default_code = "NOT_AUTHENTICATED"


class ForbiddenException(BaseAPIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Forbidden."
    default_code = "FORBIDDEN"


class TierLimitExceeded(BaseAPIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Your plan's limit for this resource has been reached."
    default_code = "TIER_LIMIT_EXCEEDED"


class PreconditionFailed(BaseAPIException):
    status_code = status.HTTP_412_PRECONDITION_FAILED
    default_detail = "The resource changed since you loaded it."
    default_code = "PRECONDITION_FAILED"


class ValidationException(BaseAPIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Validation error."
    default_code = "VALIDATION_ERROR"


class ResourceNotFound(BaseAPIException):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Not found."
    default_code = "NOT_FOUND"


def api_exception_handler(exc, context):
    """Uniform error body: {code, message, details}."""
    response = exception_handler(exc, context)
    if response is None:
        return None
    code = getattr(exc, "default_code", "ERROR")
    if hasattr(exc, "get_codes"):
        codes = exc.get_codes()
        code = codes if isinstance(codes, str) else code
    details = getattr(exc, "details", None) or (
        response.data if isinstance(response.data, (dict, list)) else {}
    )
    message = getattr(exc, "detail", "Error")
    if not isinstance(message, str):
        message = "Request failed."
    response.data = {"code": str(code).upper(), "message": message, "details": details}
    return response
