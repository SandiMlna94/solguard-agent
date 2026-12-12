"""Data providers: mock (default, no key/no network) and CoinGecko live.

Live mode activates only when COINGECKO_API_KEY is set in the environment.
The key is never hardcoded and never printed. HTTP goes through curl
(stdlib urllib is unreliable on this VM for large API bodies).
"""
import json
import os
import subprocess

from .checks import TokenSnapshot
from .mock_data import MOCK_TOKENS


class ProviderError(Exception):
    pass


def get_snapshot(address: str, mode: str = "auto") -> TokenSnapshot:
    """mode: auto (live iff key set) | mock | live"""
    key = os.environ.get("COINGECKO_API_KEY", "").strip()
    if mode == "mock" or (mode == "auto" and not key):
        return _mock(address)
    if mode == "live" and not key:
        raise ProviderError(
            "Mode live butuh env COINGECKO_API_KEY (klaim Analyst gratis via "
            "form Long Tail). Tanpa key, pakai --mock."
        )
    return _live(address, key)


def _mock(address: str) -> TokenSnapshot:
    for snap in MOCK_TOKENS.values():
        if snap.address == address:
            return snap
    raise ProviderError(
        f"Alamat {address} tidak ada di data contoh mock. "
        f"Coba salah satu: {', '.join(MOCK_TOKENS)} "
        f"(atau jalankan --demo). Untuk token asli, isi COINGECKO_API_KEY."
    )


# ---------------------------------------------------------------- live mode
# Analyst/Pro keys must hit pro-api.coingecko.com (api.coingecko.com balas
# HTTP 400 error 10010); demo keys hit api.coingecko.com. Uji live 12 Des 2026.
BASES = (
    ("https://pro-api.coingecko.com/api/v3/onchain/networks/solana",
     "x-cg-pro-api-key"),
    ("https://api.coingecko.com/api/v3/onchain/networks/solana",
     "x-cg-demo-api-key"),
)
BASE = BASES[0][0]


def _curl_json(path: str, key: str):
    # path = suffix setelah .../networks/solana, mis. "/tokens/<addr>/pools"
    for base, header in BASES:
        url = base + path
        proc = subprocess.run(
            ["curl", "-sS", "-m", "30", "-w", "\n%{http_code}",
             "-H", "accept: application/json", "-H", f"{header}: {key}", url],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise ProviderError(f"curl gagal: {proc.stderr.strip()[:200]}")
        body, _, code = proc.stdout.rpartition("\n")
        code = code.strip()
        if code == "200":
            try:
                return json.loads(body)
            except json.JSONDecodeError:
                raise ProviderError("Respons API bukan JSON valid.")
        if code in ("400", "401", "403") and header == "x-cg-pro-api-key":
            continue
        if code == "401":
            raise ProviderError("API key ditolak (401) — cek COINGECKO_API_KEY.")
        if code == "429":
            raise ProviderError("Rate limit CoinGecko (429) — tunggu sebentar lalu coba lagi.")
        if code == "404":
            raise ProviderError("Token tidak ditemukan di CoinGecko onchain (404) — cek alamatnya.")
        raise ProviderError(f"CoinGecko API error HTTP {code}: {body[:200]}")
    raise ProviderError("API key ditolak untuk header pro maupun demo.")


def _f(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _live(address: str, key: str) -> TokenSnapshot:
    token = _curl_json(f"/tokens/{address}", key)
    attrs = token.get("data", {}).get("attributes", {})

    pools = _curl_json(f"/tokens/{address}/pools?page=1", key)
    pool_list = pools.get("data", []) or []
    pattrs = [p.get("attributes", {}) for p in pool_list]
    # Kalibrasi live 11 Des 2026 (GeckoTerminal publik, data sama):
    # - likuiditas = total reserve semua pool, bukan pool terdalam saja
    #   (BONK: pool terdalam $188K vs total $1,3M — verdict meleset).
    # - umur = pool tertua (rekam jejak token), bukan pool terdalam
    #   (wSOL pool terdalam baru 5 hari padahal token mapan).
    # - sinyal transaksi/harga dari pool bervolume tertinggi.
    def reserve(p):
        return _f(p.get("reserve_in_usd")) or 0
    def vol24(p):
        return _f((p.get("volume_usd") or {}).get("h24")) or 0
    main = max(pattrs, key=vol24, default={})
    tx = main.get("transactions", {}).get("h24", {}) or {}
    created = [p["pool_created_at"] for p in pattrs if p.get("pool_created_at")]

    snap = TokenSnapshot(
        address=address,
        name=attrs.get("name") or "Unknown",
        symbol=attrs.get("symbol") or "?",
        price_usd=_f(attrs.get("price_usd")),
        fdv_usd=_f(attrs.get("fdv_usd")),
        market_cap_usd=_f(attrs.get("market_cap_usd")),
        liquidity_usd=_f(attrs.get("total_reserve_in_usd")) or (reserve(max(pattrs, key=reserve)) if pattrs else None),
        volume_24h_usd=_f((attrs.get("volume_usd") or {}).get("h24")) or (vol24(main) or None),
        price_change_24h_pct=_f((main.get("price_change_percentage") or {}).get("h24")),
        pool_created_at=min(created) if created else None,
        pool_count=len(pool_list) or None,
        buys_24h=tx.get("buys"),
        sells_24h=tx.get("sells"),
        buyers_24h=tx.get("buyers"),
        sellers_24h=tx.get("sellers"),
        source="coingecko-live",
    )

    # Optional enrichment — absence must not kill the report (UNKNOWN checks).
    try:
        info = _curl_json(f"/tokens/{address}/info", key)
        ia = info.get("data", {}).get("attributes", {})
        snap.has_website = bool(ia.get("websites"))
        snap.has_socials = bool(
            ia.get("twitter_handle") or ia.get("telegram_handle") or ia.get("discord_url")
        )
    except ProviderError:
        pass
    try:
        holders = _curl_json(f"/tokens/{address}/top_holders", key)
        # Bentuk asli API (uji live 12 Des 2026): data.attributes.holders[]
        # dengan {rank,address,label,amount,percentage,value}. Holder berlabel
        # LP/burn dikecualikan — pool likuiditas bukan pihak yang bisa dump
        # (wSOL: LP 30,1% dari total top-10 59,6%; tanpa LP = 29,5%).
        rows = holders.get("data", {}).get("attributes", {}).get("holders", []) or []
        burn_addrs = {"11111111111111111111111111111111",
                      "1nc1nerator11111111111111111111111111111111"}
        pcts = []
        for r in rows:
            label = (r.get("label") or "").lower()
            if "lp" in label or "burn" in label or r.get("address") in burn_addrs:
                continue
            p = _f(r.get("percentage"))
            if p is not None:
                pcts.append(p)
        if pcts:
            snap.top10_holder_pct = sum(pcts[:10])
    except Exception:
        pass
    _enrich_authorities(snap)
    return snap


def _enrich_authorities(snap: TokenSnapshot) -> None:
    """Mint/freeze authority tidak ada di CoinGecko API — baca langsung dari
    mint account via Solana public RPC (tanpa key). Layout SPL mint:
    mint_authority COption di byte 0-3, freeze_authority COption di byte 46-49
    (sama untuk Token-2022). Gagal = tetap UNKNOWN, tidak mengarang."""
    import base64

    payload = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
        "params": [snap.address, {"encoding": "base64"}],
    })
    try:
        proc = subprocess.run(
            ["curl", "-sS", "-m", "20", "-H", "content-type: application/json",
             "-d", payload, "https://api.mainnet-beta.solana.com"],
            capture_output=True, text=True,
        )
        value = json.loads(proc.stdout)["result"]["value"]
        raw = base64.b64decode(value["data"][0])
        if len(raw) >= 50:
            snap.mint_authority_active = int.from_bytes(raw[0:4], "little") == 1
            snap.freeze_authority_active = int.from_bytes(raw[46:50], "little") == 1
    except Exception:
        pass
