from ._operations import Operations
from ._transport import HttpClient, Response, SendHQError, TransportError

__all__ = ["SendHQ", "Response", "SendHQError", "TransportError"]


class SendHQ(Operations):
    def __init__(
        self, api_key: str | None = None, *,
        base_url: str | None = None, timeout: float = 15,
    ):
        self._request = HttpClient(api_key, base_url, timeout).invoke
