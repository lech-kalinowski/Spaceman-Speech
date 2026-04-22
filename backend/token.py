import os

# Cloudflare API token (AI Gateway - Read or broader). Override with env in production.
token = os.environ.get("CF_AIG_TOKEN", "")

# From the Cloudflare dashboard (required for …/v1/{account_id}/{gateway_id}/compat/…).
# Prefer env; you can set a default as the second argument for local use only.
account_id = os.environ.get("CF_ACCOUNT_ID", "")
gateway_id = os.environ.get("CF_AI_GATEWAY_ID", "default")
