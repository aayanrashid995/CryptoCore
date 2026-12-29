#!/usr/bin/env python3
"""CryptoCore v2: Post-Quantum Threat Simulator.

Simulates the Harvest-Now-Decrypt-Later (HNDL) threat lifecycle:
  1. Classical key generation (RSA, ECC)
  2. Interception and ciphertext storage
  3. Quantum vulnerability assessment against published resource estimates

Usage:
    python harvest_simulator.py
    python harvest_simulator.py --rsa-size 4096 --ecc-size 384
"""
import argparse
import json
import os
import time

from cryptography.hazmat.primitives.asymmetric import rsa, ec, padding
from cryptography.hazmat.primitives import hashes

# ── Published quantum resource estimates (curated dataset) ─────────────────
# Each entry: (year, authors, logical_qubits, physical_qubits_approx, notes)

RSA_2048_ESTIMATES = [
    (2012, "Fowler et al.",        6_000,  1_000_000_000, "Surface code analysis"),
    (2017, "O'Gorman & Campbell",  6_000,    230_000_000, "Magic state factories"),
    (2021, "Gidney & Ekera",       6_144,     20_000_000, "3n logical, 0.3n^3 Toffoli"),
    (2025, "Gidney",               1_024,      1_000_000, "0.5n logical, <1 week runtime"),
]

ECC_256_ESTIMATES = [
    (2017, "Roetteler et al.",  2_314,  None,      "9n + 2*ceil(log2(n)) + 10 logical"),
    (2020, "Haener et al.",     2_124,  None,      "Improved point-addition circuits"),
    (2026, "Chevignard+",       1_193,  500_000,   "Surface code, 22 independent runs"),
    (2026, "IonQ",              1_457,   19_400,   "Trapped-ion qLDPC codes, 26 days"),
]


def generate_rsa_keys(key_size=2048):
    """Generate a standard RSA key pair."""
    print(f"[*] Generating RSA-{key_size} key pair...")
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=key_size)
    return private_key, private_key.public_key()


def generate_ecc_keys(curve_size=256):
    """Generate an ECC key pair for the given curve size."""
    curves = {256: ec.SECP256R1(), 384: ec.SECP384R1(), 521: ec.SECP521R1()}
    curve = curves.get(curve_size)
    if curve is None:
        raise ValueError(
            f"Unsupported curve size: {curve_size}. Use 256, 384, or 521."
        )
    print(f"[*] Generating ECC-{curve_size} key pair (secp{curve_size}r1)...")
    private_key = ec.generate_private_key(curve)
    return private_key, private_key.public_key()


def intercept_and_store(public_key, message, key_label="RSA-2048",
                        db_filename="harvested_database.json"):
    """Simulate a threat actor intercepting and storing encrypted traffic."""
    print(f"\n[!] Threat Actor: Intercepting {key_label} transmission...")

    ciphertext = public_key.encrypt(
        message.encode(),
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )

    record = {
        "timestamp": time.time(),
        "target_encryption": key_label,
        "ciphertext_hex": ciphertext.hex(),
    }

    mode = "a" if os.path.exists(db_filename) else "w"
    with open(db_filename, mode) as f:
        f.write(json.dumps(record) + "\n")

    print(f"[+] Ciphertext harvested and archived in {db_filename}")
    return ciphertext


def quantum_vulnerability_estimate(scheme, key_size, estimates):
    """Print a quantum vulnerability assessment using published resource estimates."""
    print(f"\n{'=' * 60}")
    print(f"  Quantum Vulnerability Assessment: {scheme}-{key_size}")
    print(f"{'=' * 60}")
    print(f"  Attack model: Shor's algorithm")
    print(f"  {'Year':<6} {'Authors':<22} {'Logical Q':>10} {'Physical Q':>14}  Notes")
    print(f"  {'-' * 6} {'-' * 22} {'-' * 10} {'-' * 14}  {'-' * 30}")

    for year, authors, logical, physical, notes in estimates:
        phys_str = f"~{physical:>12,}" if physical else f"{'--':>13}"
        print(f"  {year:<6} {authors:<22} {logical:>10,} {phys_str}  {notes}")

    latest = estimates[-1]
    print(f"\n  Latest estimate ({latest[0]}, {latest[1]}):")
    print(f"    Logical qubits:  {latest[2]:,}")
    if latest[3]:
        print(f"    Physical qubits: ~{latest[3]:,}")
    print(f"  Verdict: Vulnerable to future quantum decryption.")
    print(f"  Note: Estimates have dropped ~1000x since 2012.")
    print(f"         The threat is accelerating.\n")


def main():
    parser = argparse.ArgumentParser(
        description="CryptoCore v2: Post-Quantum Threat Simulator"
    )
    parser.add_argument(
        "--rsa-size", type=int, default=2048,
        choices=[1024, 2048, 3072, 4096],
        help="RSA key size in bits (default: 2048)",
    )
    parser.add_argument(
        "--ecc-size", type=int, default=256,
        choices=[256, 384, 521],
        help="ECC curve size in bits (default: 256)",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("  CryptoCore v2: Post-Quantum Threat Simulator")
    print("=" * 60)

    # 1. Generate classical keys
    rsa_priv, rsa_pub = generate_rsa_keys(args.rsa_size)
    _ecc_priv, _ecc_pub = generate_ecc_keys(args.ecc_size)

    # 2. Simulate sensitive data
    secret_data = (
        "CONFIDENTIAL: State secrets, intellectual property, "
        "and long-term infrastructure designs."
    )
    print(f"\n[+] Original transmission: '{secret_data}'")

    # 3. Execute the "Harvest Now" attack
    intercept_and_store(rsa_pub, secret_data, f"RSA-{args.rsa_size}")

    # 4. Assess quantum vulnerability using published estimates
    quantum_vulnerability_estimate("RSA", args.rsa_size, RSA_2048_ESTIMATES)
    quantum_vulnerability_estimate("ECC", args.ecc_size, ECC_256_ESTIMATES)

    print("=" * 60)
    print("  For probabilistic exposure analysis, run:")
    print("    python analysis/exposure_model.py")
    print("  For post-quantum key exchange benchmarks, run:")
    print("    python benchmarks/pqc_bench.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
