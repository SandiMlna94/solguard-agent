"""Realistic sample tokens for offline demo (no key, no network).

Three archetypes judges can run instantly: healthy, suspicious, dangerous.
Addresses are illustrative placeholders, not endorsements of real tokens.
"""
from .checks import TokenSnapshot

MOCK_TOKENS = {
    "healthy": TokenSnapshot(
        address="HeaLthy1111111111111111111111111111111111111",
        name="Healthy Example", symbol="HEALTH",
        price_usd=0.42, fdv_usd=42_000_000, market_cap_usd=38_000_000,
        liquidity_usd=4_800_000, volume_24h_usd=3_900_000,
        price_change_24h_pct=6.4, pool_created_at="2025-03-14T00:00:00Z",
        pool_count=12, buys_24h=8200, sells_24h=7600,
        buyers_24h=3100, sellers_24h=2900,
        top10_holder_pct=18.5,
        mint_authority_active=False, freeze_authority_active=False,
        has_website=True, has_socials=True, source="mock",
    ),
    "suspicious": TokenSnapshot(
        address="Susp1cious111111111111111111111111111111111",
        name="Suspicious Example", symbol="SUS",
        price_usd=0.0031, fdv_usd=3_100_000, market_cap_usd=2_400_000,
        liquidity_usd=120_000, volume_24h_usd=620_000,
        price_change_24h_pct=28.0, pool_created_at="2026-11-28T00:00:00Z",
        pool_count=2, buys_24h=2900, sells_24h=1700,
        buyers_24h=640, sellers_24h=380,
        top10_holder_pct=44.0,
        mint_authority_active=False, freeze_authority_active=False,
        has_website=True, has_socials=True, source="mock",
    ),
    "dangerous": TokenSnapshot(
        address="Danger0us1111111111111111111111111111111111",
        name="Dangerous Example", symbol="RUG",
        price_usd=0.00007, fdv_usd=7_000_000, market_cap_usd=900_000,
        liquidity_usd=6_500, volume_24h_usd=410_000,
        price_change_24h_pct=340.0, pool_created_at="2026-12-09T00:00:00Z",
        pool_count=1, buys_24h=2600, sells_24h=140,
        buyers_24h=180, sellers_24h=25,
        top10_holder_pct=71.0,
        mint_authority_active=True, freeze_authority_active=True,
        has_website=False, has_socials=False, source="mock",
    ),
}
