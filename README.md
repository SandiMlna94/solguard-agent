# 🛡️ SolGuard Agent

**Agent pemeriksa keamanan token Solana** — entry Long Tail Hackathon
(CoinGecko API × Superteam), track **AI Agents**.

Tempel alamat token Solana, agent mengambil data onchain dari CoinGecko,
menjalankan 9 pemeriksaan keamanan, lalu mengeluarkan **skor risiko 0–100 +
verdict 🟢 AMAN / 🟡 WASPADA / 🔴 BERBAHAYA** beserta alasan per cek —
dalam hitungan detik, sebelum kamu swap.

## Masalah

Setiap hari ribuan token Solana baru lahir; sebagian besar rug, honeypot,
atau wash-trading. Trader retail tidak punya waktu memeriksa likuiditas,
konsentrasi holder, authority, dan pola transaksi satu per satu — dan
dashboard yang ada menampilkan angka mentah, bukan keputusan.

## Solusi

SolGuard menerjemahkan heuristik audit keamanan profesional (pola dari
Trail of Bits *solana-vulnerability-scanner* + checklist
*solana-program-audit*) ke level token, di atas data onchain CoinGecko:

| Cek | Sinyal |
|---|---|
| Kedalaman likuiditas | pool tipis = exit trap |
| Rasio FDV/likuiditas | valuasi kertas di atas pool mungil |
| Volume vs likuiditas | turnover absurd = wash trading |
| Umur pool | pool baru = jendela rug paling rawan |
| Konsentrasi top-10 holder | kendali terpusat = dump terkoordinasi |
| Mint/freeze authority | supply bisa dicetak ulang / wallet dibekukan |
| Keseimbangan buy/sell 24 jam | pola pump/dump satu arah |
| Pergerakan harga 24 jam | volatilitas pump-and-dump |
| Identitas proyek | web/sosmed resmi atau anonim total |

Prinsip kejujuran: **data yang tidak tersedia = ❔ UNKNOWN dan tetap
mengurangi skor** — agent tidak pernah mengarang atau diam-diam meluluskan.

## Arsitektur

```
alamat token ──▶ provider ──▶ TokenSnapshot ──▶ 9 checks ──▶ skor + verdict
                 ├─ mock (default, offline, 3 token contoh)
                 └─ live CoinGecko onchain API (COINGECKO_API_KEY)
```

- `solguard/checks.py` — heuristik + scoring (murni, teruji unit test)
- `solguard/providers.py` — mock & live (token, pools, info, top holders)
- `solguard/mock_data.py` — 3 arketipe: sehat / mencurigakan / berbahaya
- `solguard/cli.py` — antarmuka CLI + output JSON
- `tests/test_checks.py` — unit test logika skor & jalur error

Python 3 stdlib saja — nol dependency, jalan di mana pun.

## Cara menjalankan

```bash
# Demo offline (tanpa API key, tanpa jaringan) — 3 token contoh
python3 -m solguard.cli --demo

# Satu token contoh
python3 -m solguard.cli dangerous

# Token asli (live) — isi key dulu, jangan pernah hardcode
export COINGECKO_API_KEY="<key Analyst/demo kamu>"
python3 -m solguard.cli <alamat-token-solana>

# Output JSON (untuk integrasi agent lain)
python3 -m solguard.cli healthy --json

# Tes
python3 -m unittest discover -s tests -v
```

Tanpa `COINGECKO_API_KEY`, mode otomatis memakai mock. Mode live menangani
key salah (401), rate limit (429), dan token tidak ditemukan (404) dengan
pesan error yang jelas.

## Outline naskah video demo (maks 3 menit)

1. **0:00–0:20 Hook** — "Token ini naik 340% sehari. Aman, atau rug yang
   menunggu?" Tempel alamatnya ke SolGuard.
2. **0:20–0:50 Masalah** — ribuan token baru/hari, dashboard cuma angka
   mentah, trader tidak sempat audit manual.
3. **0:50–1:50 Demo** — jalankan `--demo`: token sehat 🟢, mencurigakan 🟡,
   berbahaya 🔴. Sorot 3 cek paling menentukan (likuiditas, konsentrasi
   holder, authority). Lalu satu token asli mode live via CoinGecko API.
4. **1:50–2:30 Pembeda** — heuristik dari arsenal audit Solana profesional,
   bukan sekadar menampilkan data; UNKNOWN tidak pernah disembunyikan.
5. **2:30–3:00 Penutup** — skor + verdict dalam hitungan detik sebelum
   swap; roadmap: alert Telegram, cek program/authority via RPC,
   integrasi wallet pre-trade warning.

## Status & roadmap sebelum submit

- [x] Kerangka agent + 9 cek + scoring + CLI + mock + live provider + tes
- [x] API key CoinGecko Analyst diterima 11 Des 2026 (Analyst s.d. 31 Des 2026), disimpan di luar repo
- [x] Kalibrasi live via GeckoTerminal publik (11 Des 2026): wSOL 95 🟢,
  BONK 85 🟢, token trending umur 2 hari 42 🔴. Perbaikan dari kalibrasi:
  likuiditas = total reserve semua pool, umur = pool tertua, sinyal
  transaksi dari pool bervolume tertinggi, mint/freeze authority dibaca
  langsung dari mint account via Solana public RPC. Data top-holder
  butuh API key (401 di endpoint publik) → UNKNOWN jujur sampai key ada.
- [x] Uji live CoinGecko API dengan key Analyst (12 Des 2026): wSOL
  100/100 🟢 (9/9 PASS, top-10 holder 28,1%), BONK 78/100 🟢 (top-10
  40,4% → WARN konsentrasi; selisih dari 85 kemarin murni data holder
  asli menggantikan UNKNOWN), token trending umur <1 hari CALYPSO
  40/100 🔴 (turnover 90x, harga +3.387%/24 jam). Perbaikan dari uji
  live: key Analyst/Pro wajib root URL `pro-api.coingecko.com` (root
  biasa balas HTTP 400/10010), parsing `top_holders` sesuai bentuk asli
  API, holder berlabel LP/burn dikecualikan dari konsentrasi.
- [x] Repo GitHub publik: github.com/SandiMlna94/solguard-agent
- [x] Video demo 79 detik (kinetic mograph, voiceover + caption)
- [ ] Posting X tag @coingecko_api + @superteam

> Skor adalah heuristik keamanan, bukan nasihat finansial.
