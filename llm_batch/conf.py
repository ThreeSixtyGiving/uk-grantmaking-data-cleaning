"""Access to llm_batch settings, following Django conventions.

All settings are read lazily from ``django.conf.settings`` so tests and
projects can override them with ``override_settings``.
"""

from django.conf import settings

DEFAULTS = {
    "LLM_BATCH_PROVIDER": "llm_batch.providers.mistral.MistralProvider",
    "LLM_BATCH_MODEL": "mistral-large-latest",
    "LLM_BATCH_MISTRAL_API_KEY": None,
    "LLM_BATCH_BATCH_ENDPOINT": "/v1/chat/completions",
    "LLM_BATCH_POLLABLE_STATUSES": ("VALIDATING", "IN_PROGRESS", "QUEUED", "RUNNING"),
}


def get_setting(name):
    """Return an llm_batch setting, falling back to the app default."""
    return getattr(settings, name, DEFAULTS.get(name))
