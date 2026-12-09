# Local integration credentials

Inject credentials through the deployment environment or a local secret store.
Never add credential values to Git, starter configs, packaged builds, logs, or verification screenshots.

| Integration | Environment variables |
| --- | --- |
| Verification email | `CRYPTKEY_SMTP_USER`, `CRYPTKEY_SMTP_PASSWORD`, optional `CRYPTKEY_SMTP_HOST` and `CRYPTKEY_SMTP_PORT` (default Gmail STARTTLS on port 587) |
| Duo client | `CRYPTKEY_DUO_CLIENT_ID`, `CRYPTKEY_DUO_CLIENT_SECRET`, `CRYPTKEY_DUO_API_HOSTNAME`, `CRYPTKEY_DUO_REDIRECT_URI` |
| Legacy config session key | `CRYPTKEY_SECRET_KEY` |

The example Duo configuration is intentionally blank. Keep any populated demo
config outside the checkout, or in an ignored `*.local.conf`.
The historical binary and archive are no longer distributed in the current tree.
Rebuild only after reviewing dependencies and configuring a test environment.
If a prior credential appeared in Git, replace it at its provider. Removing it
from current files does not remove old commits or revoke it.
