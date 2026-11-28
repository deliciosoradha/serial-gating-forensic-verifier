from __future__ import annotations

import math
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from invariant_verifier import verify_forensic_invariants
from schema_fixture import build_synthetic_fixture


def test_default_forensic_fixture_reproduces_four_series_gates():
    conn = build_synthetic_fixture()
    v = verify_forensic_invariants(conn)

    # Exact 4-gate commissioning failure profile from the paper
    assert v.g1_prod_flag_open == 0
    assert v.g2_presign_valid == 0
    assert v.g3_settlement_funded == 0
    assert v.g4_multifractal_veto_rate > 0.998
    assert math.isclose(v.g4_multifractal_veto_rate, 45_332 / 45_392, rel_tol=1e-9)
    assert math.isclose(v.g4_multifractal_pass_rate, 60 / 45_392, rel_tol=1e-9)
    assert v.p_deploy == 0.0

    # Zero confirmed on-chain loss and zero locked liquidity
    assert v.confirmed_signed_txs == 0
    assert v.executed_intents == 0
    assert v.open_positions == 0
    assert v.deployed_contracts == 0
    assert v.max_equity_usd == 0.0
    assert v.max_reserve_btc == 0.0
    assert v.zero_onchain_principal_loss_invariant is True
    assert v.zero_locked_liquidity_invariant is True
    assert len(v.audit_digest_sha256) == 64


def test_series_conjunction_blocks_deployment_if_any_single_gate_is_closed():
    # Opening G2+G3+G4 while G1=0 still blocks deployment
    v1 = verify_forensic_invariants(
        build_synthetic_fixture(prod_flag=0, router_serialization_fixed=True, settlement_funded_usd=1000.0)
    )
    assert v1.p_deploy == 0.0

    # Opening G1+G3+G4 while G2=0 still blocks deployment
    v2 = verify_forensic_invariants(
        build_synthetic_fixture(prod_flag=1, router_serialization_fixed=False, settlement_funded_usd=1000.0)
    )
    assert v2.p_deploy == 0.0

    # Opening G1+G2+G4 while G3=0 still blocks deployment
    v3 = verify_forensic_invariants(
        build_synthetic_fixture(prod_flag=1, router_serialization_fixed=True, settlement_funded_usd=0.0)
    )
    assert v3.p_deploy == 0.0

    # Opening G1+G2+G3 while G4 has 0 passes still blocks deployment
    v4 = verify_forensic_invariants(
        build_synthetic_fixture(
            prod_flag=1,
            router_serialization_fixed=True,
            settlement_funded_usd=1000.0,
            multifractal_passes=0,
        )
    )
    assert v4.p_deploy == 0.0

    # Opening ALL four gates yields P(deploy) > 0 and triggers non-zero activity detection
    v_all = verify_forensic_invariants(
        build_synthetic_fixture(
            prod_flag=1,
            router_serialization_fixed=True,
            settlement_funded_usd=1000.0,
            multifractal_passes=60,
        )
    )
    assert v_all.p_deploy > 0.0
    assert v_all.zero_onchain_principal_loss_invariant is False
    assert v_all.zero_locked_liquidity_invariant is False


def test_sql_audit_queries_execute_cleanly_against_fixture():
    conn = build_synthetic_fixture()
    sql_path = REPO_ROOT / "sql" / "audit_invariants.sql"
    statements = [s.strip() for s in sql_path.read_text(encoding="utf-8").split(";") if s.strip()]
    results = [conn.execute(stmt).fetchall() for stmt in statements]
    assert len(results) == 5
    # Gate 1: 0 prod_flag, 0 executed
    assert results[0][0][1] == 0 and results[0][0][2] == 0
    # Gate 2: 2 attempts, 0 signed, 2 gasPrice errors
    assert results[1][0] == (2, 0, 2)
    # Gate 3: 100% blocked, 0.0 balance
    assert results[2][0][0] == results[2][0][1] and results[2][0][2] == 0.0
    # Gate 4: 99.87% veto
    assert results[3][0][3] == 99.87
    # Global zero-deployment audit
    assert results[4][0] == (0, 0.0, 0.0, 0)
