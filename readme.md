# CryptoCore: Post-Quantum Threat Simulator & HNDL Exposure Analysis

![Python Version](https://img.shields.io/badge/python-3.10%2B-blue)
![Go Version](https://img.shields.io/badge/go-1.24%2B-00ADD8)
![License](https://img.shields.io/badge/license-MIT-green)
![Status](https://img.shields.io/badge/status-v2-brightgreen)

## Overview

CryptoCore is a research toolkit for studying the **Harvest-Now-Decrypt-Later (HNDL)** threat to classical cryptography. It combines a threat simulator, a probabilistic exposure model, and production-grade benchmarks of hybrid post-quantum key exchange.

The project accompanies the research report *"When Is Harvested Ciphertext Already Lost? Quantifying HNDL Exposure and the Measured Cost of Hybrid Post-Quantum Key Exchange."*

### What's in the box

| Module | Purpose | Research question |
| --- | --- | --- |
| `harvest_simulator.py` | HNDL threat simulation with curated quantum resource estimates | RQ1: How far do linear qubit heuristics diverge from published fault-tolerant estimates? |
| `analysis/exposure_model.py` | Probabilistic Mosca inequality with Expected Harvest Loss metric | RQ2: What is the probability that harvested data is decrypted within its secrecy lifetime? |
| `benchmarks/pqc_bench.py` | Primitive-level microbenchmarks (ML-KEM-768, X25519, ECDH, RSA) | RQ3: What does hybrid PQ key exchange cost? |
| `benchmarks/tls_bench/` | Go TLS 1.3 handshake overhead measurement | RQ3: Protocol-level cost on real network profiles |

## The Problem: Harvest Now, Decrypt Later

Classical encryption (RSA, ECC) is vulnerable to Shor's algorithm on a future quantum computer. Adversaries who record encrypted traffic today can decrypt it once such a machine exists. This makes the quantum threat a **present-day problem** for any data whose secrecy lifetime exceeds the time until a cryptographically relevant quantum computer (CRQC) arrives.

The [2025 Global Risk Institute survey](https://globalriskinstitute.org/publication/quantum-threat-timeline-report-2025b/) puts the probability of a CRQC within 10 years at **28–49%** and within 15 years at **51–70%**.

## Key Findings

1. **Heuristic gap.** The v1 linear qubit heuristic (2*n* for RSA, 6*n* for ECC) overshoots the latest RSA-2048 logical qubit estimate by 4x (Gidney 2025: ~1,024 logical qubits vs. the heuristic's 4,096).
2. **High exposure probability.** For data with a 20-year secrecy lifetime, the exposure probability exceeds **84%** regardless of migration speed. The NIST IR 8547 deadlines implicitly accept an Expected Harvest Loss of 67–79%.
3. **Low cost of mitigation.** Hybrid post-quantum key exchange (X25519 + ML-KEM-768) adds only **177 µs and 2.3 kB** to a TLS 1.3 handshake — negligible on any real network path.

## Installation & Usage

### Prerequisites

- Python 3.10+
- Go 1.24+ (for TLS benchmarks only)

### Setup

```bash
git clone https://github.com/aayanrashid995/CryptoCore.git
cd CryptoCore
pip install -r requirements.txt
```

### Run the threat simulator

```bash
python harvest_simulator.py
```

```bash
# Custom key sizes
python harvest_simulator.py --rsa-size 4096 --ecc-size 384
```

### Run the probabilistic exposure model (RQ2)

```bash
python analysis/exposure_model.py
```

Outputs exposure probabilities and Expected Harvest Loss for healthcare, financial, government and NIST-deadline scenarios, plus a 100,000-record Monte Carlo cross-check.

### Run primitive-level benchmarks (RQ3)

```bash
python benchmarks/pqc_bench.py
```

Benchmarks ML-KEM-768 (keygen, encapsulate, decapsulate), X25519, ECDH P-256, and RSA-2048 over 10,000 iterations each.

### Run TLS 1.3 handshake benchmarks (RQ3)

```bash
cd benchmarks/tls_bench
go build -o tls_bench .
./tls_bench
```

Measures handshake latency and bytes on the wire for X25519, X25519+ML-KEM-768, P256+ML-KEM-768, P384+ML-KEM-1024, ML-KEM-1024, and P-256 over 5,000 handshakes each.

## Quantum Resource Estimates

The simulator now tracks published fault-tolerant resource estimates rather than using fixed heuristics.

### RSA-2048

| Year | Authors | Logical qubits | Physical qubits |
| --- | --- | --- | --- |
| 2012 | Fowler et al. | ~6,000 | ~1 billion |
| 2017 | O'Gorman & Campbell | ~6,000 | ~230 million |
| 2021 | Gidney & Ekera | ~6,144 | ~20 million |
| 2025 | Gidney | ~1,024 | <1 million |

### ECC-256

| Year | Authors | Logical qubits | Physical qubits |
| --- | --- | --- | --- |
| 2017 | Roetteler et al. | 2,314 | — |
| 2020 | Haener et al. | 2,124 | — |
| 2026 | Chevignard+ | ~1,193 | <500,000 |
| 2026 | IonQ | 1,457 | ~19,400 |

## Project Structure

```
CryptoCore/
├── harvest_simulator.py          # v2 threat simulator with CLI and curated estimates
├── analysis/
│   └── exposure_model.py         # Probabilistic HNDL exposure model (RQ2)
├── benchmarks/
│   ├── pqc_bench.py              # Primitive-level PQC benchmarks (RQ3)
│   └── tls_bench/
│       ├── main.go               # TLS 1.3 handshake benchmarks (RQ3)
│       └── go.mod
├── requirements.txt
└── readme.md
```

## Contributing

Contributions welcome, especially in:
- ARM and constrained-device benchmarks
- ML-DSA (FIPS 204) signature benchmarks
- Bandwidth-constrained link emulation
- Alternative CRQC arrival distributions for the exposure model

Open an issue or submit a pull request.

## License

MIT License — see the LICENSE file for details.

## References

- Gidney, C. "How to factor 2048-bit RSA integers with less than a million noisy qubits." arXiv:2505.15917, 2025.
- Gidney, C. and Ekera, M. "How to factor 2048-bit RSA integers in 8 hours using 20 million noisy qubits." Quantum 5, 433, 2021.
- Roetteler, M. et al. "Quantum resource estimates for computing elliptic curve discrete logarithms." ASIACRYPT 2017.
- Mosca, M. and Piani, M. "Quantum Threat Timeline Report 2025." Global Risk Institute, 2026.
- NIST IR 8547: "Transition to Post-Quantum Cryptography Standards." October 2026.
