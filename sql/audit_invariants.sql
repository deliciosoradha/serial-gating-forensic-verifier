-- Read-only SQL forensic audit queries verifying the four series-coupled
-- commissioning gates (G1..G4) and zero on-chain principal deployment invariants.

-- Gate G1: Cash-and-carry production flag & execution status
SELECT
    COUNT(*) AS total_intents,
    SUM(CASE WHEN prod_flag = 1 THEN 1 ELSE 0 END) AS prod_flag_enabled,
    SUM(executed) AS executed_intents
FROM cash_carry_intents;

-- Gate G2: Router pre-signing serialization failures vs signed transactions
SELECT
    COUNT(*) AS total_attempts,
    SUM(signed) AS signed_txs,
    SUM(CASE WHEN error_message LIKE '%gasPrice%' THEN 1 ELSE 0 END) AS presign_gasprice_errors
FROM router_actions;

-- Gate G3: Settlement solvency guard coverage
SELECT
    COUNT(*) AS total_checks,
    SUM(CASE WHEN verdict = 'blocked' THEN 1 ELSE 0 END) AS blocked_checks,
    MAX(settlement_balance_usd) AS max_settlement_balance_usd
FROM settlement_guard_checks;

-- Gate G4: Multifractal statistical veto rate
SELECT
    COUNT(*) AS total_windows,
    SUM(CASE WHEN verdict = 'veto' THEN 1 ELSE 0 END) AS veto_count,
    SUM(CASE WHEN verdict = 'pass' THEN 1 ELSE 0 END) AS pass_count,
    ROUND(100.0 * SUM(CASE WHEN verdict = 'veto' THEN 1 ELSE 0 END) / COUNT(*), 2) AS veto_pct
FROM multifractal_gradings;

-- Global Zero-Deployment Audit
SELECT
    (SELECT COUNT(*) FROM cash_carry_positions) AS open_cc_positions,
    (SELECT COALESCE(MAX(equity_usd), 0.0) FROM hurst_exec_equity) AS max_hurst_equity,
    (SELECT COALESCE(MAX(vault_btc + operating_btc), 0.0) FROM router_reserves) AS max_reserve_btc,
    (SELECT COUNT(*) FROM asset_deployments) AS deployed_contracts;
