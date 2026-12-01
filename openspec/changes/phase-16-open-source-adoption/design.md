# Design

The client is synchronous httpx. The caller supplies the token. Errors redact `Authorization`. Retries cover GET and idempotent POST on 502, 503, and 504. Reconnect is a new invoke. `inventory-hint` uses the existing chat response.
