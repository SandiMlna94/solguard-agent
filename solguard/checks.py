"""Token-level security heuristics for Solana tokens.

Inspired by our Solana audit arsenal (Trail of Bits solana-vulnerability-scanner
+ solana-program-audit checklist), translated from program-level patterns to
what onchain market data can actually prove about a token:

- missing signer/ownership checks  -> mint & freeze authority still live
- PDA / account validation         -> pool authenticity signals (age, depth)
- arbitrary CPI / spoofed accounts -> wash-trading & concentration signals

Rule: a check only scores what the data supports. Missing data = UNKNOWN,
never a silent pass.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class TokenSnapshot:
    address: str
    name: str = "Unknown"
    symbol: str = "?"
    price_usd: float | None = None
    fdv_usd: float | None = None
    market_cap_usd: float | None = None
    liquidity_usd: float | None = None          # deepest pool reserve
    volume_24h_usd: float | None = None
    price_change_24h_pct: float | None = None
    pool_created_at: str | None = None          # ISO-8601
    pool_count: int | None = None
    buys_24h: int | None = None
    sells_24h: int | None = None
    buyers_24h: int | None = None
    sellers_24h: int | None = None
    top10_holder_pct: float | None = None       # % supply in top-10 wallets
    mint_authority_active: bool | None = None   # None = data unavailable
    freeze_authority_active: bool | None = None
    has_website: bool | None = None
    has_socials: bool | None = None
    source: str = "mock"


@dataclass
class CheckResult:
    name: str
    status: str            # PASS | WARN | FAIL | UNKNOWN
    points: int            # deducted from 100
    detail: str


@dataclass
class Report:
    snapshot: TokenSnapshot
    checks: list = field(default_factory=list)

    @property
    def score(self) -> int:
        return max(0, 100 - sum(c.points for c in self.checks))

    @property
    def verdict(self) -> str:
        s = self.score
        if s >= 75:
            return "AMAN"
        if s >= 45:
            return "WASPADA"
        return "BERBAHAYA"


def _fmt_usd(v):
    if v is None:
        return "n/a"
    if v >= 1_000_000:
        return f"${v/1_000_000:.2f}M"
    if v >= 1_000:
        return f"${v/1_000:.1f}K"
    return f"${v:.2f}"


def check_liquidity(t):
    if t.liquidity_usd is None:
        return CheckResult("Kedalaman likuiditas", "UNKNOWN", 5, "data likuiditas tidak tersedia")
    v = t.liquidity_usd
    if v >= 500_000:
        return CheckResult("Kedalaman likuiditas", "PASS", 0, f"likuiditas pool utama {_fmt_usd(v)} — exit mudah")
    if v >= 50_000:
        return CheckResult("Kedalaman likuiditas", "WARN", 10, f"likuiditas {_fmt_usd(v)} — slippage besar untuk posisi menengah")
    return CheckResult("Kedalaman likuiditas", "FAIL", 25, f"likuiditas cuma {_fmt_usd(v)} — rug/exit trap sangat mudah")


def check_fdv_liquidity_ratio(t):
    if not t.fdv_usd or not t.liquidity_usd:
        return CheckResult("Rasio FDV/likuiditas", "UNKNOWN", 5, "FDV atau likuiditas tidak tersedia")
    r = t.fdv_usd / t.liquidity_usd
    if r <= 20:
        return CheckResult("Rasio FDV/likuiditas", "PASS", 0, f"FDV {_fmt_usd(t.fdv_usd)} = {r:.1f}x likuiditas — wajar")
    if r <= 100:
        return CheckResult("Rasio FDV/likuiditas", "WARN", 10, f"FDV {r:.0f}x likuiditas — harga ditopang pool tipis")
    if t.liquidity_usd >= 1_000_000 and r <= 250:
        # Kalibrasi live 11 Des 2026 (BONK): token mapan likuiditasnya banyak
        # di CEX, rasio onchain memang besar — tapi pool ≥$1M tetap menyerap
        # jual wajar, jadi WARN bukan FAIL.
        return CheckResult("Rasio FDV/likuiditas", "WARN", 10, f"FDV {r:.0f}x likuiditas onchain — besar, tapi likuiditas absolut {_fmt_usd(t.liquidity_usd)} masih menyerap jual wajar")
    return CheckResult("Rasio FDV/likuiditas", "FAIL", 20, f"FDV {r:.0f}x likuiditas — valuasi kertas, jual sedikit saja harga runtuh")


def check_volume_liquidity(t):
    """Wash-trading signal: absurd turnover vs pool depth."""
    if t.volume_24h_usd is None or not t.liquidity_usd:
        return CheckResult("Volume vs likuiditas (wash trading)", "UNKNOWN", 5, "volume/likuiditas tidak tersedia")
    r = t.volume_24h_usd / t.liquidity_usd
    if r <= 3:
        return CheckResult("Volume vs likuiditas (wash trading)", "PASS", 0, f"turnover 24 jam {r:.2f}x likuiditas — organik")
    if r <= 10:
        return CheckResult("Volume vs likuiditas (wash trading)", "WARN", 10, f"turnover {r:.1f}x likuiditas — aktivitas tidak wajar, curigai bot/wash")
    return CheckResult("Volume vs likuiditas (wash trading)", "FAIL", 20, f"turnover {r:.0f}x likuiditas — pola wash trading klasik")


def check_pool_age(t, now=None):
    if not t.pool_created_at:
        return CheckResult("Umur pool", "UNKNOWN", 5, "tanggal pembuatan pool tidak tersedia")
    try:
        created = datetime.fromisoformat(t.pool_created_at.replace("Z", "+00:00"))
    except ValueError:
        return CheckResult("Umur pool", "UNKNOWN", 5, f"format tanggal tidak dikenal: {t.pool_created_at}")
    now = now or datetime.now(timezone.utc)
    days = (now - created).days
    if days >= 90:
        return CheckResult("Umur pool", "PASS", 0, f"pool berumur {days} hari — sudah teruji waktu")
    if days >= 7:
        return CheckResult("Umur pool", "WARN", 8, f"pool baru {days} hari — rekam jejak pendek")
    return CheckResult("Umur pool", "FAIL", 15, f"pool baru {days} hari — jendela rug paling rawan")


def check_holder_concentration(t):
    if t.top10_holder_pct is None:
        return CheckResult("Konsentrasi holder (top-10)", "UNKNOWN", 5, "data top holder tidak tersedia dari endpoint")
    p = t.top10_holder_pct
    if p <= 30:
        return CheckResult("Konsentrasi holder (top-10)", "PASS", 0, f"top-10 pegang {p:.1f}% supply — tersebar")
    if p <= 50:
        return CheckResult("Konsentrasi holder (top-10)", "WARN", 12, f"top-10 pegang {p:.1f}% supply — satu dump bisa mengguncang harga")
    return CheckResult("Konsentrasi holder (top-10)", "FAIL", 25, f"top-10 pegang {p:.1f}% supply — kendali terpusat, dump terkoordinasi mudah")


def check_authorities(t):
    """Program-audit translation: live mint/freeze authority = missing
    signer/ownership discipline at token level."""
    if t.mint_authority_active is None and t.freeze_authority_active is None:
        return CheckResult("Mint/freeze authority", "UNKNOWN", 5, "status authority tidak tersedia dari endpoint")
    bad = []
    if t.mint_authority_active:
        bad.append("mint authority MASIH AKTIF (supply bisa dicetak ulang)")
    if t.freeze_authority_active:
        bad.append("freeze authority MASIH AKTIF (wallet bisa dibekukan)")
    if not bad:
        return CheckResult("Mint/freeze authority", "PASS", 0, "mint & freeze authority sudah dicabut")
    pts = 20 if len(bad) == 2 else 15
    return CheckResult("Mint/freeze authority", "FAIL", pts, "; ".join(bad))


def check_trade_balance(t):
    if t.buys_24h is None or t.sells_24h is None or (t.buys_24h + t.sells_24h) == 0:
        return CheckResult("Keseimbangan buy/sell 24 jam", "UNKNOWN", 5, "data transaksi tidak tersedia")
    total = t.buys_24h + t.sells_24h
    buy_pct = t.buys_24h / total * 100
    uniq = ""
    if t.buyers_24h is not None and t.sellers_24h is not None:
        uniq = f", {t.buyers_24h} buyer unik vs {t.sellers_24h} seller unik"
    if 35 <= buy_pct <= 65:
        return CheckResult("Keseimbangan buy/sell 24 jam", "PASS", 0, f"{buy_pct:.0f}% buy dari {total} tx{uniq} — dua arah sehat")
    if 20 <= buy_pct <= 80:
        return CheckResult("Keseimbangan buy/sell 24 jam", "WARN", 8, f"{buy_pct:.0f}% buy dari {total} tx{uniq} — timpang")
    return CheckResult("Keseimbangan buy/sell 24 jam", "FAIL", 15, f"{buy_pct:.0f}% buy dari {total} tx{uniq} — pola pump/dump satu arah")


def check_price_move(t):
    if t.price_change_24h_pct is None:
        return CheckResult("Pergerakan harga 24 jam", "UNKNOWN", 3, "data perubahan harga tidak tersedia")
    p = t.price_change_24h_pct
    if abs(p) <= 30:
        return CheckResult("Pergerakan harga 24 jam", "PASS", 0, f"{p:+.1f}% dalam 24 jam — normal untuk Solana")
    if abs(p) <= 100:
        return CheckResult("Pergerakan harga 24 jam", "WARN", 8, f"{p:+.1f}% dalam 24 jam — volatilitas ekstrem")
    return CheckResult("Pergerakan harga 24 jam", "FAIL", 15, f"{p:+.1f}% dalam 24 jam — pola pump-and-dump / kolaps")


def check_metadata(t):
    if t.has_website is None and t.has_socials is None:
        return CheckResult("Identitas proyek (web/sosmed)", "UNKNOWN", 3, "metadata proyek tidak tersedia")
    if t.has_website and t.has_socials:
        return CheckResult("Identitas proyek (web/sosmed)", "PASS", 0, "website + sosmed resmi terdaftar")
    if t.has_website or t.has_socials:
        return CheckResult("Identitas proyek (web/sosmed)", "WARN", 5, "identitas proyek hanya sebagian")
    return CheckResult("Identitas proyek (web/sosmed)", "FAIL", 10, "tanpa website/sosmed — proyek anonim total")


ALL_CHECKS = [
    check_liquidity,
    check_fdv_liquidity_ratio,
    check_volume_liquidity,
    check_pool_age,
    check_holder_concentration,
    check_authorities,
    check_trade_balance,
    check_price_move,
    check_metadata,
]


def analyze(snapshot: TokenSnapshot) -> Report:
    return Report(snapshot=snapshot, checks=[fn(snapshot) for fn in ALL_CHECKS])
