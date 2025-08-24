# Crypto Wallet Manager (Flask + SQLite) — CSV Import/Export

This version adds **CSV export** and **CSV import** (skip/update/upsert).

## Export
- Click **Export CSV** in the navbar, or visit `/export.csv`.
- File name: `wallets_export.csv`
- Columns: `label, network, currency, address, balance, is_watch_only, notes`

## Import
- Navigate to **Import CSV** or `/import`
- Upload a `.csv` with at least: `label, network, currency, address`
- Optional: `balance, is_watch_only (1/0/true/false), notes`
- Choose a conflict mode:
  - **Skip**: keep existing, ignore incoming duplicates
  - **Update**: modify existing only (no new rows)
  - **Upsert**: update existing + create new for non-duplicates

### Sample CSV
```csv
label,network,currency,address,balance,is_watch_only,notes
Treasury BTC,bitcoin,BTC,bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kygt080,0.5,1,Main cold wallet
Ops ETH,ethereum,ETH,0x52908400098527886E0F7030069857D2E4169EE7,12.345,0,Hot wallet
USDT on Tron,tron,USDT,TYMwiL6g6C5kQ1QyL7CgiQm6H6o7nR8m9a,10000,1,USDT TRC-20
```

> Notes: newline characters in `notes` are preserved via `\n` in CSV.

## Run locally
```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open: http://127.0.0.1:5000

## Security
This demo **does not** store private keys/seed phrases. Store secrets securely (hardware wallet, KMS/HSM).
