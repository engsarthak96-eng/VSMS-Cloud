# VSMS CSRF + Session Reliability Fix

- Flask `SECRET_KEY` now persists locally in `.vsms_secret_key` unless `VSMS_SECRET_KEY` is configured.
- This prevents normal Flask session invalidation on every server restart.
- CSRF nonce is initialized in `before_request`.
- Registration forms use an explicit CSRF field.
- Login remains exempt because it is a public authentication endpoint.
- Registration/login responses are marked `no-store` to prevent stale cached forms.
- A stale registration tab is redirected to a freshly tokenized registration page.
- `.vsms_secret_key` is ignored by Git.

This does not weaken the administrator workshop/device binding.
