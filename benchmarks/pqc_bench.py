#!/usr/bin/env python3
"""Primitive-level microbenchmarks: ML-KEM-768, X25519, RSA-2048, ECDH P-256.

Outputs a JSON file with median and p99 timings in microseconds.
"""
import json, statistics, time, sys

from cryptography.hazmat.primitives.asymmetric import rsa, ec, padding, x25519
from cryptography.hazmat.primitives.asymmetric import mlkem
from cryptography.hazmat.primitives import hashes

ITERATIONS = 10_000
WARMUP = 1_000

def bench(label, setup_fn, fn, n=ITERATIONS, warmup=WARMUP):
    """Benchmark fn() for n iterations after warmup. Returns (median_us, p99_us)."""
    ctx = setup_fn()
    for _ in range(warmup):
        fn(ctx)
    times = []
    for _ in range(n):
        t0 = time.perf_counter_ns()
        fn(ctx)
        t1 = time.perf_counter_ns()
        times.append((t1 - t0) / 1000)  # ns → µs
    times.sort()
    med = statistics.median(times)
    p99 = times[int(len(times) * 0.99)]
    print(f"  {label}: median={med:.1f} µs  p99={p99:.1f} µs")
    return {"label": label, "median_us": round(med, 2), "p99_us": round(p99, 2),
            "iterations": n}

def main():
    results = []
    print("=== Primitive-level PQC benchmarks ===\n")

    # ML-KEM-768  keygen + encaps + decaps
    def mlkem_setup():
        sk = mlkem.MLKEM768PrivateKey.generate()
        pk = sk.public_key()
        return {"sk": sk, "pk": pk}

    def mlkem_keygen(_ctx):
        mlkem.MLKEM768PrivateKey.generate()

    def mlkem_encaps(ctx):
        ctx["pk"].encapsulate()

    def mlkem_decaps(ctx):
        ctx["sk"].decapsulate(ctx["ct"])

    def mlkem_setup_with_ct():
        sk = mlkem.MLKEM768PrivateKey.generate()
        pk = sk.public_key()
        ss, ct = pk.encapsulate()  # returns (shared_secret, ciphertext)
        return {"sk": sk, "pk": pk, "ct": ct}

    results.append(bench("ML-KEM-768 keygen", lambda: {}, mlkem_keygen))
    results.append(bench("ML-KEM-768 encapsulate", mlkem_setup, mlkem_encaps))
    results.append(bench("ML-KEM-768 decapsulate", mlkem_setup_with_ct, mlkem_decaps))

    # X25519
    def x25519_setup():
        sk = x25519.X25519PrivateKey.generate()
        pk = sk.public_key()
        peer_sk = x25519.X25519PrivateKey.generate()
        peer_pk = peer_sk.public_key()
        return {"sk": sk, "peer_pk": peer_pk}

    def x25519_exchange(ctx):
        ctx["sk"].exchange(ctx["peer_pk"])

    results.append(bench("X25519 key-exchange", x25519_setup, x25519_exchange))

    # ECDH P-256
    def ecdh_setup():
        sk = ec.generate_private_key(ec.SECP256R1())
        pk = sk.public_key()
        peer_sk = ec.generate_private_key(ec.SECP256R1())
        peer_pk = peer_sk.public_key()
        return {"sk": sk, "peer_pk": peer_pk}

    def ecdh_exchange(ctx):
        ctx["sk"].exchange(ec.ECDH(), ctx["peer_pk"])

    results.append(bench("ECDH P-256 key-exchange", ecdh_setup, ecdh_exchange))

    # RSA-2048 encrypt / decrypt
    def rsa_setup():
        sk = rsa.generate_private_key(65537, 2048)
        pk = sk.public_key()
        msg = b"benchmark-payload-32-bytes-xxxxx"
        ct = pk.encrypt(msg, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),
                                           algorithm=hashes.SHA256(), label=None))
        return {"sk": sk, "pk": pk, "msg": msg, "ct": ct}

    def rsa_encrypt(ctx):
        ctx["pk"].encrypt(ctx["msg"],
                          padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),
                                       algorithm=hashes.SHA256(), label=None))

    def rsa_decrypt(ctx):
        ctx["sk"].decrypt(ctx["ct"],
                          padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),
                                       algorithm=hashes.SHA256(), label=None))

    results.append(bench("RSA-2048 encrypt", rsa_setup, rsa_encrypt))
    results.append(bench("RSA-2048 decrypt", rsa_setup, rsa_decrypt))

    out = "/tmp/claude-0/s/187865280022/scratchpad/pqc_bench_results.json"
    with open(out, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults written to {out}")

if __name__ == "__main__":
    main()
