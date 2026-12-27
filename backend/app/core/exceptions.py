from typing import Optional


class AppError(Exception):
    def __init__(self, message: str, code: str = "APP_ERROR", status_code: int = 500, detail: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.detail = detail or message


class ProviderError(AppError):
    def __init__(self, provider: str, message: str, retryable: bool = False, quota_exceeded: bool = False):
        super().__init__(
            message=message,
            code=f"{provider.upper()}_{'QUOTA' if quota_exceeded else 'ERROR'}",
            status_code=429 if quota_exceeded else 502,
            detail=message,
        )
        self.provider = provider
        self.retryable = retryable
        self.quota_exceeded = quota_exceeded
