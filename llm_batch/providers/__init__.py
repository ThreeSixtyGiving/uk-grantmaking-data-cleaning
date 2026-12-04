from django.utils.module_loading import import_string

from .. import conf

DEFAULT_PROVIDER_PATH = "llm_batch.providers.mistral.MistralProvider"


def get_provider(provider_path=None):
    """Instantiate a provider class from a dotted path.

    Falls back to the ``LLM_BATCH_PROVIDER`` setting when no path is given.
    """
    path = (
        provider_path or conf.get_setting("LLM_BATCH_PROVIDER") or DEFAULT_PROVIDER_PATH
    )
    provider_class = import_string(path)
    return provider_class()


__all__ = ["get_provider", "DEFAULT_PROVIDER_PATH"]
