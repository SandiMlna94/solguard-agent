"""SolGuard Agent CLI.

Usage:
  python3 -m solguard.cli --demo                  # 3 sample tokens, offline
  python3 -m solguard.cli healthy                 # one sample (mock)
  python3 -m solguard.cli <solana-address>        # live iff COINGECKO_API_KEY set
  python3 -m solguard.cli <address> --mock|--live [--json]
"""
import argparse
import json
import sys

from .checks import analyze
from .mock_data import MOCK_TOKENS
from .providers import ProviderError, get_snapshot

ICON = {"PASS": "✅", "WARN": "⚠️ ", "FAIL": "❌", "UNKNOWN": "❔"}
VERDICT_ICON = {"AMAN": "🟢", "WASPADA": "🟡", "BERBAHAYA": "🔴"}


def render(report) -> str:
    t = report.snapshot
    lines = [
        f"🛡️  SolGuard Agent — laporan risiko token Solana",
        f"Token   : {t.name} (${t.symbol})",
        f"Alamat  : {t.address}",
        f"Sumber  : {t.source}",
        f"Skor    : {report.score}/100",
        f"Verdict : {VERDICT_ICON[report.verdict]} {report.verdict}",
        "-" * 64,
    ]
    for c in report.checks:
        pts = f" (-{c.points})" if c.points else ""
        lines.append(f"{ICON[c.status]} {c.name}{pts}\n     {c.detail}")
    lines.append("-" * 64)
    lines.append("Catatan: skor adalah heuristik keamanan, bukan nasihat finansial.")
    return "\n".join(lines)


def to_json(report) -> str:
    t = report.snapshot
    return json.dumps({
        "token": {"name": t.name, "symbol": t.symbol, "address": t.address},
        "source": t.source,
        "score": report.score,
        "verdict": report.verdict,
        "checks": [
            {"name": c.name, "status": c.status, "points_deducted": c.points,
             "detail": c.detail}
            for c in report.checks
        ],
    }, indent=2, ensure_ascii=False)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="solguard", description=__doc__)
    ap.add_argument("address", nargs="?", help="alamat token Solana / nama contoh (healthy|suspicious|dangerous)")
    ap.add_argument("--demo", action="store_true", help="jalankan 3 token contoh (offline)")
    ap.add_argument("--mock", action="store_true", help="paksa mode mock")
    ap.add_argument("--live", action="store_true", help="paksa mode live (butuh COINGECKO_API_KEY)")
    ap.add_argument("--json", action="store_true", help="output JSON")
    args = ap.parse_args(argv)

    mode = "mock" if args.mock else "live" if args.live else "auto"
    targets = list(MOCK_TOKENS.values()) if args.demo else None
    try:
        if targets is None:
            if not args.address:
                ap.print_help()
                return 2
            if args.address in MOCK_TOKENS:
                targets = [MOCK_TOKENS[args.address]]
            else:
                targets = [get_snapshot(args.address, mode)]
    except ProviderError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    for i, snap in enumerate(targets):
        if i:
            print("\n" + "=" * 64 + "\n")
        report = analyze(snap)
        print(to_json(report) if args.json else render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
