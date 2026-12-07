"""Compatibility default for the legacy Chat Completions client."""

# Keep the existing legacy tool protocol until the Responses migration is tested.
# This is not a shared-traffic entitlement or authorization policy.
DEFAULT_OPENAI_MODEL = "gpt-5.4-mini"
