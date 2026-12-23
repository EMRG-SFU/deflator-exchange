# Currency deflator and exchange rate tables

Builds two reference tables for converting costs between currencies and
dollar-years, the CIMS way: **deflate first, within the source currency, then
exchange** at the target year.

- `currency-deflator.csv`: GDP deflators at market prices, by currency and year.
- `currency-exchange.csv`: annual average exchange rates for every directed pair
  of covered currencies.

CIMS (EMRG-SFU/cims) and the technology database (brad-griffin/technology-database)
both build their tables with this package, each from the raw downloads in its own
data folder. Neither the raw downloads nor the tables are committed here.

## Install and run

```
pip install "deflator-exchange @ git+https://github.com/EMRG-SFU/deflator-exchange@v0.1.0"

deflator-exchange --raw-dir data/extracted/currency --out-dir data/processed/currency
```

`python -m deflator_exchange` works too. Both folders default to the CIMS layout
shown above, relative to the working folder. From Python:

```python
from pathlib import Path
import deflator_exchange as dx

raw = Path("data/extracted/currency")
dx.write_table(dx.build_deflator_table(raw_dir=raw), Path("out/currency-deflator.csv"), "deflator")
dx.write_table(dx.build_exchange_table(raw_dir=raw), Path("out/currency-exchange.csv"), "exchange")
```

The raw folder must hold the six downloads listed under "Coverage and sources"
below, under the file names in `deflator_exchange.py`.

## Tests

```
pip install -e ".[dev]"
pytest
```

The parity test rebuilds both tables and compares them byte for byte with tables
built earlier. It runs only when `DEFLATOR_EXCHANGE_RAW_DIR` (the raw downloads) and
`DEFLATOR_EXCHANGE_EXPECTED_DIR` (the expected tables) are set.

## The tables

Both files use the same three-column contract, plus a `Source` column that the
loader ignores:

| Column | `processed/currency/currency-deflator.csv` | `processed/currency/currency-exchange.csv` |
| --- | --- | --- |
| `Context` | ISO currency code (e.g. `CAD`, `USD`) | rate name, `<TARGET>_per_<SOURCE>` (e.g. `CAD_per_USD`) |
| `Year` | dollar-year | year the rate applies to |
| `Value` | price index for that currency/year | units of target currency per one source currency |

### Use in CIMS

CIMS's `CurrencyConverter` reads both tables, for the model's optional currency
conversion and for the data pipeline (`CIMS.data_processing.utils.currency`), so a
value converted in the pipeline and one converted by the model agree exactly. The
`currency_*` settings in the CIMS control file choose the year and currency assumed
for bare `$` units.

### Conversion order and why it matters

A value is **deflated first, within its own (source) currency, and only then
exchanged** into the target currency:

```
factor = deflator[source_currency][target_year] / deflator[source_currency][source_year]
         x exchange[target_per_source][target_year]
```

Rebasing within the source (foreign) currency using the GDP deflator at market prices
ensures that the value is adjusted consistently for changes in the domestic price
level of output, preserving the real economic meaning of the original estimate.
Performing this step first avoids mixing inflation dynamics across countries. The
subsequent conversion to CAD using the exchange rate then translates this real value
into the target currency, separating time (inflation) effects from space (currency)
effects and maintaining consistency with national accounts principles.

Two consequences follow:

- **Use the GDP deflator at market prices**, not CPI. CPI tracks the price level of a
  consumption basket; the GDP deflator tracks the price level of domestic output,
  which is the right reference for the cost and price estimates CIMS carries.
- **The conversion is not symmetric.** The two directions deflate in different
  currencies and exchange in different years, so USD 2010 -> CAD 2020 -> USD 2010 does
  not return the original value. Convert once, from the currency and dollar-year the
  estimate was published in; do not chain or reverse conversions.

Deflator values only ever enter the calculation as a ratio of two years *within the
same currency*, so each currency may use its own index base, and the tables carry
each source's own base year rather than a rebased one.

Exchange rates must be present in the direction being requested — `_exchange_factor`
looks up the exact `<TARGET>_per_<SOURCE>` key and neither inverts nor chains rates —
so all 42 directed pairs among the covered currencies are supplied.

In CIMS, the `currency_table_coverage` check reports any (currency, dollar-year)
pair in the model data that these tables cannot convert to the configured target.

## Coverage and sources

The deflator table covers **1960-2100** (EUR from 1995) and the exchange table
**1999-2025**, for **CAD, USD, EUR, GBP, JPY, INR, CNY, DKK, AUD, SEK and CHF**, plus
the pre-euro **NLG** and **DEM**. Deflators after 2025 are forecasts (see below).

| Table | Series | Source |
| --- | --- | --- |
| Deflator | GDP deflator at market prices, `NY.GDP.DEFL.ZS` | World Bank WDI (CAD, USD, GBP, JPY, INR, CNY) |
| Deflator | Euro area GDP at market prices, deflator | ECB, `MNA.A.N.I10.W2.S1.S1.B.B1GQ._Z._Z._Z.IX.D.N` (EUR) |
| Deflator | GDP at market prices, deflator (`PGDP`), forecast years only | OECD Economic Outlook 117 long-term scenarios, scenario `BAU1` |
| Exchange | Monthly average rates, 2017 onward | Statistics Canada / Bank of Canada |
| Exchange | Legacy monthly average noon rates, through 2016 | Bank of Canada (discontinued 2017-04-28) |

Both tables are built from the raw downloads in the raw folder. Rerun the builder
to refresh or extend them; the year range follows whatever the raw
files support, so a longer export needs no code change. Per-row provenance is
recorded in the `Source` column.

Three details are worth knowing when reading these tables:

- **The exchange table is spliced at 2016/2017.** The Bank of Canada's current
  bilateral series begins 2017-01; everything earlier comes from the discontinued
  legacy series. The builder prefers the current series wherever both carry a month.
  The two overlap Jan-Apr 2017 and agree to within 0.0004 CAD/USD, but genuine
  market moves across that seam can be large (GBP fell ~7% between the 2016 and 2017
  annual averages), so it is the first place to look if a conversion looks wrong.
- **Only complete 12-month calendar years are averaged**, so the current partial
  year is never emitted as an annual rate.
- **Exchange values carry 12 significant digits, not fixed decimals.** One table
  spans `CAD_per_JPY` (~0.0092) to `JPY_per_CAD` (~108); fixed decimals would strip
  the small rates to a few significant figures and break reciprocal consistency.

### Forecast deflators (future dollar-years)

A value quoted in a future dollar-year, such as `2030_USD`, needs only that
currency's deflator for 2030: the exchange step happens at the target year, which
is historical. The builder extends each currency's deflator past its last
historical year H (2025) with the OECD long-term GDP deflator path, spliced at H:

```
deflator[X][y] = deflator[X][H] * oecd[X][y] / oecd[X][H]    for y > H
```

So the OECD series supplies growth only; historical values and base years are
untouched, and no existing conversion changes. The `Source` column of forecast rows
starts with `Forecast:`. When the next historical year is published, rerun the
builder and the splice point moves forward on its own.

The raw file, `oecd_2026_gdp-deflator-forecast.csv`, is the OECD download filtered
to the `PGDP` measure and the `BAU1` scenario. The six EO117 scenarios agree to
within about 0.5% on deflators through 2050. To use another, download that scenario
and set `OECD_SCENARIO` in `deflator_exchange.py` to match.

The download leaves out the OECD's purchasing power parity (`PPP`) measure: a PPP
is not a market exchange rate, and conversions never need a future exchange rate
unless the *target* year is in the future. The exchange table therefore still ends
at the last complete year of market rates.

Cross rates are derived through CAD (`A_per_B = CAD_per_B / CAD_per_A`), since the
published rates are all quoted against the Canadian dollar.
