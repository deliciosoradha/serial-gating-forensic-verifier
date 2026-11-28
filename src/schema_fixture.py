"""
Deterministic synthetic SQLite schema and fixture generator reproducing the
10 read-only telemetry schemas audited in:
  A. D. Padilla Arriaga, "Anatomy of Serial Execution Gating: A Forensic
  Telemetry Reconstruction of Uncaptured Arbitrage and Commissioning Locks
  in Autonomous Trading Pipelines" (November 2026).

Contains ZERO real database dumps, credentials, or wallet keys. All rows are
synthetically generated to reproduce the exact four series-coupled gate
invariants (G1..G4) for offline SQL + Python audit verification.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

DDL_SCHEMA = """
CREATE TABLE funding_observations (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    symbol TEXT NOT NULL,
    funding_apr_pct REAL NOT NULL
);

CREATE TABLE funding_alerts (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    symbol TEXT NOT NULL,
    apr_pct REAL NOT NULL,
    ref_notional_usd REAL NOT NULL,
    sent INTEGER NOT NULL
);

CREATE TABLE amm_quotes (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    pair TEXT NOT NULL,
    spread_bps REAL NOT NULL
);

CREATE TABLE amm_arb_hits (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    pair TEXT NOT NULL,
    hypothetical_profit_usd REAL NOT NULL,
    alerted INTEGER NOT NULL
);

CREATE TABLE basis_snapshots (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    symbol TEXT NOT NULL,
    basis_bps REAL NOT NULL
);

CREATE TABLE hurst_readings (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    symbol TEXT NOT NULL,
    hurst_exponent REAL NOT NULL
);

CREATE TABLE multifractal_gradings (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    spectral_width REAL NOT NULL,
    verdict TEXT NOT NULL CHECK (verdict IN ('veto', 'pass'))
);

CREATE TABLE hurst_exec_equity (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    equity_usd REAL NOT NULL,
    open_positions INTEGER NOT NULL
);

CREATE TABLE hurst_exec_intents (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    side TEXT NOT NULL,
    notional_usd REAL NOT NULL
);

CREATE TABLE settlement_guard_checks (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    settlement_balance_usd REAL NOT NULL,
    verdict TEXT NOT NULL CHECK (verdict IN ('blocked', 'allowed')),
    reason TEXT NOT NULL
);

CREATE TABLE settlement_rejections (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    requested_usd REAL NOT NULL,
    reason TEXT NOT NULL
);

CREATE TABLE cash_carry_intents (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    leg TEXT NOT NULL CHECK (leg IN ('OPEN', 'CLOSE')),
    notional_usd REAL NOT NULL,
    prod_flag INTEGER NOT NULL,
    mode TEXT NOT NULL,
    executed INTEGER NOT NULL
);

CREATE TABLE cash_carry_positions (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    symbol TEXT NOT NULL,
    size_usd REAL NOT NULL
);

CREATE TABLE router_actions (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    mode TEXT NOT NULL,
    ok INTEGER NOT NULL,
    signed INTEGER NOT NULL,
    tx_hash TEXT,
    error_message TEXT
);

CREATE TABLE router_reserves (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    vault_btc REAL NOT NULL,
    operating_btc REAL NOT NULL
);

CREATE TABLE asset_registry (
    id INTEGER PRIMARY KEY,
    asset_code TEXT NOT NULL,
    status TEXT NOT NULL,
    contract_addr TEXT,
    deploy_txid TEXT
);

CREATE TABLE asset_deployments (
    id INTEGER PRIMARY KEY,
    asset_code TEXT NOT NULL,
    contract_addr TEXT NOT NULL,
    deploy_txid TEXT NOT NULL
);

CREATE TABLE local_allocator_epochs (
    id INTEGER PRIMARY KEY,
    ts_utc TEXT NOT NULL,
    locked_utxos INTEGER NOT NULL,
    edge_usd REAL NOT NULL
);
"""


def build_synthetic_fixture(
    db_path: str | Path = ":memory:",
    *,
    prod_flag: int = 0,
    router_serialization_fixed: bool = False,
    settlement_funded_usd: float = 0.0,
    multifractal_total: int = 45_392,
    multifractal_passes: int = 60,
) -> sqlite3.Connection:
    """
    Create a deterministic synthetic SQLite telemetry database reproducing
    the four series-coupled execution gates:
      G1: prod_flag == 1 (live activation asserted)
      G2: router_serialization_fixed (valid pre-sign Web3 transaction construction)
      G3: settlement_funded_usd > 0.0 (non-zero settlement reserve)
      G4: multifractal pass ratio (default 60 / 45,392 -> 99.87% veto rate)
    """
    conn = sqlite3.connect(str(db_path))
    conn.executescript(DDL_SCHEMA)

    # 1. Funding scanner (representative sample preserving paper invariants)
    conn.executemany(
        "INSERT INTO funding_observations (ts_utc, symbol, funding_apr_pct) VALUES (?, ?, ?)",
        [
            ("2026-08-03T00:00:00Z", "XMR", 27.5),
            ("2026-08-15T12:00:00Z", "PONS", 23.3),
            ("2026-09-13T00:00:00Z", "NEAR", 12.2),
        ],
    )
    conn.executemany(
        "INSERT INTO funding_alerts (ts_utc, symbol, apr_pct, ref_notional_usd, sent) VALUES (?, ?, ?, ?, ?)",
        [("2026-08-10T00:00:00Z", "XMR", 27.5, 50.0, 1) for _ in range(10)],
    )

    # 2. Cross-venue AMM scanner (16 hypothetical opportunities, 0 alerted)
    conn.executemany(
        "INSERT INTO amm_quotes (ts_utc, pair, spread_bps) VALUES (?, ?, ?)",
        [
            ("2026-08-05T00:00:00Z", "USDC/WETH", 4.2),
            ("2026-08-06T00:00:00Z", "USDC/cbBTC", 3.1),
            ("2026-08-07T00:00:00Z", "USDC/AERO", 8.5),
        ],
    )
    conn.executemany(
        "INSERT INTO amm_arb_hits (ts_utc, pair, hypothetical_profit_usd, alerted) VALUES (?, ?, ?, ?)",
        [("2026-08-12T00:00:00Z", "USDC/WETH", round(0.05 + 0.65 * i, 2), 0) for i in range(16)],
    )

    # 3 & 4. Basis and Hurst observations (non-transactional)
    conn.execute("INSERT INTO basis_snapshots (ts_utc, symbol, basis_bps) VALUES ('2026-08-04T00:00:00Z', 'BTC', 18.4)")
    conn.execute("INSERT INTO hurst_readings (ts_utc, symbol, hurst_exponent) VALUES ('2026-08-04T00:00:00Z', 'ETH', 0.52)")

    # 5. Multifractal regime filter (exact 45,332 vetoes / 60 passes by default -> 99.87% veto)
    vetoes = multifractal_total - multifractal_passes
    conn.executemany(
        "INSERT INTO multifractal_gradings (ts_utc, spectral_width, verdict) VALUES (?, ?, ?)",
        [("2026-08-20T00:00:00Z", 0.62, "veto")] * vetoes
        + [("2026-08-20T00:01:00Z", 0.31, "pass")] * multifractal_passes,
    )

    # 6. Hurst execution engine quiescence
    conn.executemany(
        "INSERT INTO hurst_exec_equity (ts_utc, equity_usd, open_positions) VALUES (?, ?, ?)",
        [("2026-09-01T00:00:00Z", 0.0, 0)] * 32,
    )

    # 7. Settlement solvency guard (G3)
    guard_verdict = "allowed" if settlement_funded_usd > 0.0 else "blocked"
    guard_reason = "sufficient_liquidity" if settlement_funded_usd > 0.0 else "zero_settlement_wallet_liquidity"
    conn.executemany(
        "INSERT INTO settlement_guard_checks (ts_utc, settlement_balance_usd, verdict, reason) VALUES (?, ?, ?, ?)",
        [("2026-08-25T00:00:00Z", settlement_funded_usd, guard_verdict, guard_reason)] * 126,
    )
    if settlement_funded_usd <= 0.0:
        conn.execute(
            "INSERT INTO settlement_rejections (ts_utc, requested_usd, reason) VALUES ('2026-08-25T00:05:00Z', 32.835, 'zero_settlement_wallet_liquidity')"
        )

    # 8. Cash-and-carry executor (G1)
    cc_mode = "LIVE" if prod_flag == 1 else "DRY_RUN"
    all_gates_open = (
        prod_flag == 1
        and router_serialization_fixed
        and settlement_funded_usd > 0.0
        and multifractal_passes > 0
    )
    cc_executed = 1 if all_gates_open else 0
    conn.executemany(
        "INSERT INTO cash_carry_intents (ts_utc, leg, notional_usd, prod_flag, mode, executed) VALUES (?, ?, ?, ?, ?, ?)",
        [("2026-08-01T00:00:00Z", "OPEN", 100.0, prod_flag, cc_mode, cc_executed)] * 13
        + [("2026-08-02T00:00:00Z", "CLOSE", 100.0, prod_flag, cc_mode, cc_executed)] * 11,
    )
    if all_gates_open:
        conn.execute(
            "INSERT INTO cash_carry_positions (ts_utc, symbol, size_usd) VALUES ('2026-08-01T00:01:00Z', 'ETH', 100.0)"
        )

    # 9. On-chain router (G2)
    if router_serialization_fixed:
        conn.executemany(
            "INSERT INTO router_actions (ts_utc, mode, ok, signed, tx_hash, error_message) VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("2026-08-03T00:00:00Z", "LIVE", 1, 1, "0x" + "1" * 64, None),
                ("2026-08-03T00:01:00Z", "LIVE", 1, 1, "0x" + "2" * 64, None),
            ],
        )
    else:
        conn.executemany(
            "INSERT INTO router_actions (ts_utc, mode, ok, signed, tx_hash, error_message) VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("2026-08-03T00:00:00Z", "LIVE", 0, 0, None, "TypeError: Unknown kwargs: ['gasPrice']"),
                ("2026-08-03T00:01:00Z", "LIVE", 0, 0, None, "TypeError: Unknown kwargs: ['gasPrice']"),
            ],
        )
    conn.executemany(
        "INSERT INTO router_reserves (ts_utc, vault_btc, operating_btc) VALUES (?, ?, ?)",
        [("2026-08-10T00:00:00Z", 0.0, 0.0)] * 10,
    )

    # 10. Asset deployment registry & local allocator
    conn.executemany(
        "INSERT INTO asset_registry (asset_code, status, contract_addr, deploy_txid) VALUES (?, ?, ?, ?)",
        [
            ("ASSET-A", "pending", None, None),
            ("ASSET-B", "pending", None, None),
            ("ASSET-C", "pending", None, None),
        ],
    )
    conn.executemany(
        "INSERT INTO local_allocator_epochs (ts_utc, locked_utxos, edge_usd) VALUES (?, ?, ?)",
        [("2026-09-25T17:46:00Z", 3, 0.0)] * 25,
    )

    conn.commit()
    return conn
