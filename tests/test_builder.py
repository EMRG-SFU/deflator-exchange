"""Tests for the deflator and exchange table builder.

The parity test rebuilds both tables from a folder of raw downloads and compares
them byte for byte with tables built earlier (for example the technology database
baseline of 2026-12-22). Neither folder is committed, so the test runs only when
both environment variables are set:

    DEFLATOR_EXCHANGE_RAW_DIR       the raw downloads
    DEFLATOR_EXCHANGE_EXPECTED_DIR  currency-deflator.csv and currency-exchange.csv
                                    (or currency_deflator.csv and currency_exchange.csv)
"""

import os
from pathlib import Path

import pandas as pd
import pytest

import deflator_exchange as dx
from deflator_exchange import deflator_exchange as mod

RAW = os.environ.get("DEFLATOR_EXCHANGE_RAW_DIR")
EXPECTED = os.environ.get("DEFLATOR_EXCHANGE_EXPECTED_DIR")


def _expected(name: str) -> Path:
    folder = Path(EXPECTED)
    for candidate in (name, name.replace("-", "_")):
        if (folder / candidate).exists():
            return folder / candidate
    raise FileNotFoundError(f"{name} not found in {folder}")


def test_no_cims_import():
    assert "CIMS" not in mod.__dict__
    assert not any(name.startswith("CIMS") for name in __import__("sys").modules)


def test_raw_dir_overrides_default():
    assert mod._raw(mod.WORLD_BANK_FILE, None) == mod.WORLD_BANK_FILE
    assert mod._raw(mod.WORLD_BANK_FILE, Path("elsewhere")) == Path("elsewhere") / mod.WORLD_BANK_FILE.name


def test_write_table_rounding(tmp_path):
    table = pd.DataFrame({"Context": ["CAD_per_JPY"], "Year": [2025], "Value": [0.00923456789012345], "Source": ["x"]})
    dx.write_table(table, tmp_path / "e.csv", "exchange")
    assert (tmp_path / "e.csv").read_text().splitlines()[1] == "CAD_per_JPY,2025,0.00923456789012,x"
    with pytest.raises(ValueError):
        dx.write_table(table, tmp_path / "e.csv", "other")


@pytest.mark.skipif(not (RAW and EXPECTED), reason="set DEFLATOR_EXCHANGE_RAW_DIR and DEFLATOR_EXCHANGE_EXPECTED_DIR")
@pytest.mark.parametrize("kind", ["deflator", "exchange"])
def test_parity(tmp_path, kind):
    if kind == "deflator":
        table = dx.build_deflator_table(raw_dir=Path(RAW))
    else:
        table = dx.build_exchange_table(raw_dir=Path(RAW))
    out = tmp_path / f"currency-{kind}.csv"
    dx.write_table(table, out, kind)
    assert out.read_bytes() == _expected(f"currency-{kind}.csv").read_bytes()
