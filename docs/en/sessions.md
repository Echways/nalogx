[nalogx](../../README.en.md) · [Русский](../ru/sessions.md)

# Sessions and recovery

Use one `Client` per account in a single asyncio event loop. It reuses connections. The default HTTPX timeout is 15 seconds per network operation. Proxy settings from the environment are disabled. Close the client with `async with` or `await api.aclose()`.

## Restore a session

Login returns `Session(token, device_id, refresh_token=None)`. To restore a session, pass the object to `Client(session)`. After a refresh, save the current `api.session` in the application’s secure storage. The library does not write secrets to disk. Do not share a refresh token across processes. To switch accounts, create a new client.

## Refresh a session

After an HTTP 401 on a read, a client with a refresh token refreshes the session under a lock and retries the GET once. To refresh manually, call `await api.refresh()`. If refresh is interrupted, the session is cleared. Delete the old copy and log in again with a new client.

## Errors

**POST requests are never retried automatically.** If the response is lost while creating a receipt, the operation may still have succeeded. First check the income log in the account portal. Do the same if a task is cancelled during a write.

| Exception from `nalogx` | What to check |
| --- | --- |
| AuthError | Check that a session and refresh token are available |
| ApiError | Check the HTTP status in `.status`. For 401, check authorization |
| NetworkError | Check service availability and the outcome of the last operation |
| ProtocolError | Check the response format, including duplicate JSON keys and the new receipt ID |

All these exceptions inherit from `Error`. Invalid arguments can raise `ValueError` or `TypeError` before a request is sent.

On HTTP 401, a session without a refresh token is cleared. Create a new client to log in again.

On 429 or 503, `ApiError.retry_after` contains the raw `Retry-After` header value (seconds or an HTTP date), or `None`. Limit read retries. Before repeating a write, check the outcome in the account portal, even if the header is present.
