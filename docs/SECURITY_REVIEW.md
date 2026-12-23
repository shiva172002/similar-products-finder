# Defensive security review

| Area | Source finding and disposition |
|---|---|
| Authentication | Protected routers use an admin dependency. Protected HTML and OpenAPI checks run in middleware. Hosted mode requires a configured password of at least 16 characters and forces Secure cookies. Local demo login is intentionally public knowledge. |
| Session and CSRF | Random session tokens are HTTP-only and SameSite Strict. Sessions are process-local for one hour. Browser POST origins are checked. Use a trusted reverse proxy with correct forwarded scheme and host. |
| Upload and output | Review upload enforces a 512 KiB ceiling, UTF-8 CSV and a 100-row limit. The parser returns in-memory results. Review displays escape user input and CSV exports quote and prefix formula-like values. |
| Artifact trust | Model paths are fixed repository paths. Build from a reviewed checkout and give the server read-only artifact access. |
| Errors | Generic 500 responses preserve server-side error details. Keep request logging and stack traces in controlled logs. |
| Dependencies | Existing installed requirements pass pip check. This checks compatibility. A current CVE scan was outside the verified checks. |

The local test suite checks unauthorized analytics access, expired sessions, invalid inputs, file upload limits, and missing artifacts. Host externally only behind HTTPS with upstream authentication or network access controls, login and request rate limits, a body-size ceiling, and synthetic records. The password is a demo control for a single operator. The code has no centralized session store or per-attempt login throttling. Default same-origin use requires no permissive CORS.
