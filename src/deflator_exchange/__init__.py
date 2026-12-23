"""GDP deflator and exchange rate reference tables."""

from .deflator_exchange import (
    DEFLATOR_DECIMALS,
    EXCHANGE_SIG_DIGITS,
    build_deflator_table,
    build_exchange_table,
    main,
    write_table,
)

__version__ = "0.1.0"

__all__ = [
    "DEFLATOR_DECIMALS",
    "EXCHANGE_SIG_DIGITS",
    "build_deflator_table",
    "build_exchange_table",
    "main",
    "write_table",
]
