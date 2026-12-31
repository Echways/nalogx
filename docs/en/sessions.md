[nalogx](../../README.en.md) · [Русский](../ru/sessions.md)

# Sessions and recovery

Use one `Client` per account in a single asyncio event loop. It reuses
connections. The client’s default timeout is 15 seconds per network operation.
Proxy settings from the environment are disabled. Close the client with
`async with` or `await api.aclose()`.

Login returns `Session(token, device_id, refresh_token=None)`.
To restore a session, pass the object to `Client(session)`. After a refresh,
save the current `api.session` in the application’s secure storage. The library
does not write secrets to disk. Do not share a refresh token between processes.
To switch accounts, create a new client.

After an HTTP 401 on a read, a client with a refresh token refreshes the session
under a lock and retries the GET once. To refresh explicitly, call
`await api.refresh()`. If refresh fails partway through, the session is cleared.
Delete the old copy and log in again with a new client.

**POST requests are never retried automatically.** If the response is lost while
creating a receipt, the operation may still have succeeded. First check the
income log in the account portal. Do the same if a task is cancelled during a
write.

| Exception from `nalogx` | What to check |
| --- | --- |
| AuthError | Whether a session and refresh token are available |
| ApiError | HTTP status in `.status`. For 401, check authorization |
| NetworkError | Service availability and the outcome of the last operation |
| ProtocolError | Response format, including the ID of the created receipt |

These exceptions inherit from `Error`. Invalid arguments can raise `ValueError` or `TypeError` before a request is sent.

A 401 clears a session without a refresh token. Start a new client to log in again.

On 429 or 503, `ApiError.retry_after` exposes the raw `Retry-After` header
(seconds or an HTTP date), or `None` if absent. Limit read retries. Check the
portal before repeating a write even when the header is present.
