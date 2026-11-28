# Serial Execution Gating Forensic Verifier

[![License](https://img.shields.io/badge/License-Apache--2.0-green.svg)](LICENSE)

Synthetic deterministic SQLite schema, SQL audit suite, and Python invariant verifier accompanying the post-mortem manuscript draft:

> **Axel Domingo Padilla Arriaga**, *"Anatomy of Serial Execution Gating: A Forensic Telemetry Reconstruction of Uncaptured Arbitrage and Commissioning Locks in Autonomous Trading Pipelines"* (November 2026).

## Causal Model

In a multi-stage autonomous trading pipeline, actual capital deployment occurs if and only if four orthogonal control gates are simultaneously open:
$$P(\text{deploy}) = \prod_{i=1}^{4} G_i,$$
where:
- **$G_1$ (Live Activation Gate):** Production flag asserted (`prod_flag = 1`, `mode = 'LIVE'`, `executed > 0`).
- **$G_2$ (Pre-Signing Serialization Gate):** Valid transaction construction prior to cryptographic signing (no `TypeError: Unknown kwargs: ['gasPrice']` abort).
- **$G_3$ (Settlement Solvency Gate):** Non-zero settlement reserve balance (avoiding 100% blocked solvency guard checks).
- **$G_4$ (Multifractal Regime Filter):** Statistical pass probability $\mathbb{E}[G_4] = 60 / 45,392 \approx 1.32 \times 10^{-3}$ (`99.87%` spectral-width veto rate).

## Privacy & Scope Notice

This repository contains **only synthetic deterministic fixtures** reproducing the schema structure and mathematical gate invariants. **Zero** real database dumps, backups, private tokens, or wallet addresses are included.

## Repository Structure

```text
├── src/
│   ├── schema_fixture.py       # Synthetic 10-schema SQLite DDL & deterministic fixture generator
│   └── invariant_verifier.py   # SQL + Python 4-gate forensic invariant verifier & SHA-256 digest
├── sql/audit_invariants.sql    # Standalone read-only SQL verification queries
├── tests/test_serial_gating_verifier.py
└── paper/paper_serial_gating_forensic.tex
```

## Offline Verification

```bash
pytest -v tests/test_serial_gating_verifier.py
python3 src/invariant_verifier.py
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
