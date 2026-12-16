"""Regression guard for an import cycle between litellm.llms and litellm.proxy.

litellm.llms.* must stay importable without pulling in litellm.proxy.utils:
Python 3.13 is stricter about partially-initialized modules and surfaces
cycles that Python 3.12 silently tolerated.
"""


def test_isolation_module_does_not_pull_in_proxy_utils():
    """Layering guard: litellm.llms.* must not transitively import
    litellm.proxy.utils, which would reintroduce the import cycle."""
    import importlib
    import sys

    for mod in [
        "litellm.proxy.utils",
        "litellm.proxy.management_endpoints.common_utils",
        "litellm.llms.base_llm.managed_resources.isolation",
    ]:
        sys.modules.pop(mod, None)

    importlib.import_module("litellm.llms.base_llm.managed_resources.isolation")
    assert "litellm.proxy.utils" not in sys.modules
    assert "litellm.proxy.management_endpoints.common_utils" not in sys.modules
