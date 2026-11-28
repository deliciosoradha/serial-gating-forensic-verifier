"""
SQL + Python Forensic Invariant Verifier for Series-Coupled Execution Gating.

Evaluates the four orthogonal commissioning gates:
  G1: Production live flag asserted (`prod_flag = 1`, `mode = 'LIVE'`)
  G2: Pre-signing transaction serialization succeeds (zero `gasPrice`/pre-sign faults)
  G3: Settlement solvency guard observes non-zero liquidity (`verdict != 'blocked'`)
  G4: Multifractal statistical pass probability E[G4] = passes / total

Under series-coupled gating:
  P(deploy) = G1 * G2 * G3 * E[G4]
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ForensicVerdict:
    g1_prod_flag_open: int
    g2_presign_valid: int
    g3_settlement_funded: int
    g4_multifractal_pass_rate: float
    g4_multifractal_veto_rate: float
    p_deploy: float
    confirmed_signed_txs: int
    executed_intents: int
    open_positions: int
    deployed_contracts: int
    max_equity_usd: float
    max_reserve_btc: float
    zero_onchain_principal_loss_invariant: bool
    zero_locked_liquidity_invariant: bool
    audit_digest_sha256: str


def verify_forensic_invariants(conn: sqlite3.Connection) -> ForensicVerdict:
    cur = conn.cursor()

    # Gate 1: production live flag
    live_intents, executed_intents = cur.execute(
        "SELECT COALESCE(SUM(CASE WHEN prod_flag = 1 THEN 1 ELSE 0 END), 0), "
        "COALESCE(SUM(executed), 0) FROM cash_carry_intents"
    ).fetchone()
    g1 = 1 if live_intents > 0 else 0

    # Gate 2: pre-sign Web3 serialization integrity
    total_router, signed_router = cur.execute(
        "SELECT COUNT(*), COALESCE(SUM(signed), 0) FROM router_actions"
    ).fetchone()
    g2 = 1 if (total_router > 0 and signed_router > 0) else 0

    # Gate 3: settlement solvency guard
    total_checks, allowed_checks = cur.execute(
        "SELECT COUNT(*), COALESCE(SUM(CASE WHEN verdict = 'allowed' THEN 1 ELSE 0 END), 0) "
        "FROM settlement_guard_checks"
    ).fetchone()
    g3 = 1 if (total_checks > 0 and allowed_checks > 0) else 0

    # Gate 4: multifractal statistical regime filter
    mf_total, mf_passes = cur.execute(
        "SELECT COUNT(*), COALESCE(SUM(CASE WHEN verdict = 'pass' THEN 1 ELSE 0 END), 0) "
        "FROM multifractal_gradings"
    ).fetchone()
    g4_pass_rate = (mf_passes / mf_total) if mf_total > 0 else 0.0
    g4_veto_rate = 1.0 - g4_pass_rate

    p_deploy = float(g1 * g2 * g3) * g4_pass_rate

    # Global zero-loss / zero-locked-liquidity invariants
    open_cc_positions = cur.execute("SELECT COUNT(*) FROM cash_carry_positions").fetchone()[0]
    hurst_max_equity, hurst_max_pos = cur.execute(
        "SELECT COALESCE(MAX(equity_usd), 0.0), COALESCE(MAX(open_positions), 0) FROM hurst_exec_equity"
    ).fetchone()
    max_reserve_btc = cur.execute(
        "SELECT COALESCE(MAX(vault_btc + operating_btc), 0.0) FROM router_reserves"
    ).fetchone()[0]
    deployed_contracts = cur.execute(
        "SELECT COUNT(*) FROM asset_deployments"
    ).fetchone()[0] + cur.execute(
        "SELECT COUNT(*) FROM asset_registry WHERE contract_addr IS NOT NULL OR deploy_txid IS NOT NULL"
    ).fetchone()[0]

    total_open_positions = int(open_cc_positions) + int(hurst_max_pos)
    zero_loss = (
        signed_router == 0
        and executed_intents == 0
        and total_open_positions == 0
        and hurst_max_equity == 0.0
    )
    zero_locked = (
        deployed_contracts == 0
        and max_reserve_btc == 0.0
        and g3 == 0
    )

    payload = {
        "g1": g1,
        "g2": g2,
        "g3": g3,
        "g4_pass_rate": round(g4_pass_rate, 8),
        "p_deploy": round(p_deploy, 8),
        "signed_txs": int(signed_router),
        "executed_intents": int(executed_intents),
        "open_positions": total_open_positions,
        "deployed_contracts": int(deployed_contracts),
        "zero_loss": zero_loss,
        "zero_locked": zero_locked,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

    return ForensicVerdict(
        g1_prod_flag_open=g1,
        g2_presign_valid=g2,
        g3_settlement_funded=g3,
        g4_multifractal_pass_rate=g4_pass_rate,
        g4_multifractal_veto_rate=g4_veto_rate,
        p_deploy=p_deploy,
        confirmed_signed_txs=int(signed_router),
        executed_intents=int(executed_intents),
        open_positions=total_open_positions,
        deployed_contracts=int(deployed_contracts),
        max_equity_usd=float(hurst_max_equity),
        max_reserve_btc=float(max_reserve_btc),
        zero_onchain_principal_loss_invariant=zero_loss,
        zero_locked_liquidity_invariant=zero_locked,
        audit_digest_sha256=digest,
    )


if __name__ == "__main__":
    from schema_fixture import build_synthetic_fixture

    conn = build_synthetic_fixture()
    verdict = verify_forensic_invariants(conn)
    print(json.dumps(asdict(verdict), indent=2))
