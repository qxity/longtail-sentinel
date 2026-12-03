# LongTail Sentinel — daily brief (2026-12-03)

Screen of Solana long-tail tokens. Scores 0–100 (higher = safer to watch).
Data: CoinGecko API (price, market cap, FDV, 7d chart) + Solana RPC (supply, mint/freeze authority, largest holders).

## ZEREBRO — WATCH 84.9/100
Price $0.0208 · 24h -0.1% · mcap $20,810,562 · FDV $20,810,562 · 7d volatility 8.7% · pool reserve $1,499,201 (GeckoTerminal)
- holder concentration unknown (unavailable — public RPC throttles getTokenLargestAccounts (a dedicated RPC endpoint fixes this))
- mint authority renounced — supply cannot be inflated
- no freeze authority — holders cannot be frozen

## ZCAT — WATCH 71.4/100
Price $0.0208 · 24h +7.7% · mcap $20,080,893 · FDV $20,080,893 · 7d volatility 18.93% · pool reserve $479,269 (GeckoTerminal)
- 7d volatility 18.9% — choppy
- holder concentration unknown (unavailable — public RPC throttles getTokenLargestAccounts (a dedicated RPC endpoint fixes this))
- mint authority renounced — supply cannot be inflated
- no freeze authority — holders cannot be frozen

## ELON — CAUTION 66.7/100
Price $0.00000002 · 24h -3.1% · mcap $15,023,611 · FDV $15,023,611 · 7d volatility 10.57% · pool reserve $218,793 (GeckoTerminal)
- 7d volatility 10.6% — choppy
- holder concentration unknown (unavailable — public RPC throttles getTokenLargestAccounts (a dedicated RPC endpoint fixes this))
- mint authority still live — new tokens can be minted
- no freeze authority — holders cannot be frozen

## MPLX — CAUTION 59.4/100
Price $0.0466 · 24h -8.6% · mcap $21,950,620 · FDV $46,644,107 · 7d volatility 21.63% · pool reserve $1,310,638 (GeckoTerminal)
- only 47% of FDV circulating — unlock overhang
- 7d volatility 21.6% — very choppy
- 24h move -8.6% — notable
- holder concentration unknown (public RPC throttles getTokenLargestAccounts)
- mint/freeze authority unknown (Solana RPC unavailable)

## CLAUDIA — CAUTION 56.9/100
Price $0.0113 · 24h -20.1% · mcap $10,707,133 · FDV $10,707,133 · 7d volatility 69.84% · pool reserve $384,542 (GeckoTerminal)
- 7d volatility 69.8% — very choppy
- 24h move -20.1% — sharp move, verify the cause
- holder concentration unknown (unavailable — public RPC throttles getTokenLargestAccounts (a dedicated RPC endpoint fixes this))
- mint authority renounced — supply cannot be inflated
- no freeze authority — holders cannot be frozen
- 24h volume $4,443,498 is >5x pool reserves — rotation/wash risk

## SI — CAUTION 54.0/100
Price $0.0194 · 24h +27.0% · mcap $19,266,456 · FDV $19,266,456 · 7d volatility 43.09% · pool reserve $375,183 (GeckoTerminal)
- 7d volatility 43.1% — very choppy
- 24h move +27.0% — sharp move, verify the cause
- holder concentration unknown (unavailable — public RPC throttles getTokenLargestAccounts (a dedicated RPC endpoint fixes this))
- mint authority renounced — supply cannot be inflated
- no freeze authority — holders cannot be frozen
- 24h volume $3,941,630 is >5x pool reserves — rotation/wash risk

## STONK — CAUTION 50.5/100
Price $0.0616 · 24h +29.2% · mcap $46,953,690 · FDV $46,953,690 · 7d volatility 40.85% · pool reserve $2,640,114 (GeckoTerminal)
- 7d volatility 40.9% — very choppy
- 24h move +29.2% — sharp move, verify the cause
- holder concentration unknown (unavailable — public RPC throttles getTokenLargestAccounts (a dedicated RPC endpoint fixes this))
- mint/freeze authority unknown (Solana RPC unavailable)
- 24h volume $32,588,263 is >5x pool reserves — rotation/wash risk

## BLESS — AVOID 44.3/100
Price $0.0120 · 24h -22.8% · mcap $22,072,191 · FDV $119,848,521 · 7d volatility 28.72% · pool reserve $5,297 (GeckoTerminal)
- only 18% of FDV circulating — unlock overhang
- 7d volatility 28.7% — very choppy
- 24h move -22.8% — sharp move, verify the cause
- holder concentration unknown (unavailable — public RPC throttles getTokenLargestAccounts (a dedicated RPC endpoint fixes this))
- mint authority renounced — supply cannot be inflated
- no freeze authority — holders cannot be frozen
- very thin pool reserves $5,297 — easy to move / rug risk

## JELLYKIT — AVOID 39.5/100
Price $0.00015798 · 24h — · mcap $152,024 · FDV $152,024 · 7d volatility 61.42% · pool reserve $24,197 (GeckoTerminal)
- micro-cap $152,024 — thin, easy to move
- 7d volatility 61.4% — very choppy
- holder concentration unknown (unavailable — public RPC throttles getTokenLargestAccounts (a dedicated RPC endpoint fixes this))
- mint/freeze authority unknown (Solana RPC unavailable)
- very thin pool reserves $24,197 — easy to move / rug risk
- 24h volume $2,899,354 is >5x pool reserves — rotation/wash risk
- 24h volume $907,308 exceeds market cap — wash/rotation risk

## PQC — AVOID 37.0/100
Price $0.0004786 · 24h +1516.0% · mcap $457,846 · FDV $457,846 · 7d volatility 326.95% · pool reserve $43,911 (GeckoTerminal)
- micro-cap $457,846 — thin, easy to move
- 7d volatility 326.9% — very choppy
- 24h move +1516.0% — sharp move, verify the cause
- holder concentration unknown (unavailable — public RPC throttles getTokenLargestAccounts (a dedicated RPC endpoint fixes this))
- mint authority renounced — supply cannot be inflated
- no freeze authority — holders cannot be frozen
- thin pool reserves $43,911 — price moves easily
- 24h volume $2,570,155 is >5x pool reserves — rotation/wash risk
- 24h volume $3,166,878 exceeds market cap — wash/rotation risk

---
Data by CoinGecko API. Solana data via public JSON-RPC (read-only).
LongTail Sentinel never trades, signs or moves funds.