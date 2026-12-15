import socket
import sys
import time

TARGETS = [
    ("github.com", 443, "GitHub SCM"),
    ("mirror.gcr.io", 443, "Google Container Mirror (Trivy DB)"),
    ("storage.googleapis.com", 443, "Google Cloud Storage (Harness Plugin Binaries)"),
]

print("=== Bug 11 Showcase: Harness Cloud Runner Outbound Connectivity ===")
print(f"Runner Host: {socket.gethostname()}\n")

any_failed = False
for host, port, label in TARGETS:
    ip = socket.gethostbyname(host)
    t0 = time.monotonic()
    try:
        sock = socket.create_connection((ip, port), timeout=8.0)
        sock.close()
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        print(f"[PASS] {label}: {host} ({ip}:{port}) connected in {elapsed_ms:.0f}ms")
    except OSError as exc:
        any_failed = True
        elapsed_s = time.monotonic() - t0
        print(f"[FAIL] {label}: {host} ({ip}:{port}) timed out after {elapsed_s:.1f}s -> {exc}")

if any_failed:
    print("\nResult: REPRODUCED - Hosted runner cannot reach Google-backed endpoints on TCP 443.")
    sys.exit(1)
print("\nResult: All endpoints reachable.")
