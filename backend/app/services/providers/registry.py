from __future__ import annotations

from .base import POSProvider, ProviderType
from .square import SquareProvider

_providers: dict[ProviderType, POSProvider] = {}


def get_provider(provider_type: ProviderType) -> POSProvider:
    if provider_type not in _providers:
        if provider_type == ProviderType.SQUARE:
            _providers[provider_type] = SquareProvider()
        else:
            raise ValueError(f"Unsupported provider: {provider_type}")
    return _providers[provider_type]
