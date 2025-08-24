from flask import Flask, render_template, request, redirect, url_for, flash, Response
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, UniqueConstraint
from decimal import Decimal, InvalidOperation
import csv
import io
import os
import re

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "devkey")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///wallets.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

NETWORKS = [
    ("bitcoin", "Bitcoin"),
    ("ethereum", "Ethereum"),
    ("bsc", "BNB Smart Chain"),
    ("polygon", "Polygon"),
    ("solana", "Solana"),
    ("tron", "Tron"),
    ("litecoin", "Litecoin"),
]

def validate_address(network: str, address: str) -> bool:
    address = (address or "").strip()
    if network in {"ethereum", "bsc", "polygon"}:
        return bool(re.fullmatch(r"0x[a-fA-F0-9]{40}", address))
    if network == "bitcoin":
        return bool(re.fullmatch(r"(bc1[0-9a-z]{25,79}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})", address))
    if network == "litecoin":
        return bool(re.fullmatch(r"(ltc1[0-9a-z]{25,90}|[LM3][a-km-zA-HJ-NP-Z1-9]{26,33})", address))
    if network == "tron":
        return bool(re.fullmatch(r"T[1-9A-HJ-NP-Za-km-z]{33}", address))
    if network == "solana":
        return bool(re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", address))
    return False

class Wallet(db.Model):
    __tablename__ = "wallets"
    id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(120), nullable=False)
    network = db.Column(db.String(32), nullable=False)
    currency = db.Column(db.String(16), nullable=False)  # e.g., BTC, ETH, USDT
    address = db.Column(db.String(128), nullable=False)
    is_watch_only = db.Column(db.Boolean, nullable=False, default=True)
    balance = db.Column(db.Numeric(20, 8), nullable=False, default=0)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    __table_args__ = (UniqueConstraint('network', 'address', name='uq_network_address'),)

    def __repr__(self):
        return f"<Wallet {self.id} {self.label!r} {self.network}:{self.currency}>"



@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    network = request.args.get("network", "").strip()
    wallets = Wallet.query
    if q:
        like = f"%{q}%"
        wallets = wallets.filter(db.or_(
            Wallet.label.ilike(like),
            Wallet.currency.ilike(like),
            Wallet.address.ilike(like),
            Wallet.notes.ilike(like)
        ))
    if network:
        wallets = wallets.filter(Wallet.network == network)
    wallets = wallets.order_by(Wallet.created_at.desc(), Wallet.id.desc()).all()
    return render_template("list.html", wallets=wallets, q=q, network=network, NETWORKS=NETWORKS)

@app.route("/create", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        return save_from_form()
    return render_template("form.html", wallet=None, NETWORKS=NETWORKS)

@app.route("/edit/<int:wallet_id>", methods=["GET", "POST"])
def edit(wallet_id):
    wallet = Wallet.query.get_or_404(wallet_id)
    if request.method == "POST":
        return save_from_form(wallet)
    return render_template("form.html", wallet=wallet, NETWORKS=NETWORKS)

def save_from_form(wallet=None):
    form = request.form
    label = form.get("label", "").strip()
    network = form.get("network", "").strip()
    currency = (form.get("currency", "") or "").strip().upper()
    address = form.get("address", "").strip()
    is_watch_only = bool(form.get("is_watch_only"))
    notes = (form.get("notes", "") or "").strip()

    if not label:
        flash("Label is required.", "danger")
        return render_template("form.html", wallet=wallet, NETWORKS=NETWORKS)
    if network not in dict(NETWORKS):
        flash("Please select a valid network.", "danger")
        return render_template("form.html", wallet=wallet, NETWORKS=NETWORKS)
    if not currency or not re.fullmatch(r"[A-Z0-9]{2,10}", currency):
        flash("Currency must be 2–10 uppercase letters/digits (e.g., BTC, ETH, USDT).", "danger")
        return render_template("form.html", wallet=wallet, NETWORKS=NETWORKS)
    if not address:
    	flash("Address is required.", "danger")
    	return render_template("form.html", wallet=wallet, NETWORKS=NETWORKS)

    balance_input = (form.get("balance") or "").strip()
    if balance_input:
        try:
            balance = Decimal(balance_input)
        except InvalidOperation:
            flash("Balance must be a number.", "danger")
            return render_template("form.html", wallet=wallet, NETWORKS=NETWORKS)
    else:
        balance = Decimal("0")

    if wallet is None:
        wallet = Wallet()

    wallet.label = label
    wallet.network = network
    wallet.currency = currency
    wallet.address = address
    wallet.is_watch_only = is_watch_only
    wallet.balance = balance
    wallet.notes = notes or None

    try:
        db.session.add(wallet)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        if "uq_network_address" in str(e).lower():
            flash("This network+address already exists.", "danger")
            return render_template("form.html", wallet=wallet, NETWORKS=NETWORKS)
        flash("Error saving wallet entry.", "danger")
        return render_template("form.html", wallet=wallet, NETWORKS=NETWORKS)

    flash("Wallet saved.", "success")
    return redirect(url_for("index"))

@app.route("/delete/<int:wallet_id>", methods=["POST"])
def delete(wallet_id):
    wallet = Wallet.query.get_or_404(wallet_id)
    db.session.delete(wallet)
    db.session.commit()
    flash("Wallet deleted.", "success")
    return redirect(url_for("index"))

# ---------- CSV Export ----------
@app.route("/export.csv")
def export_csv():
    wallets = Wallet.query.order_by(Wallet.id.asc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["label", "network", "currency", "address", "balance", "is_watch_only", "notes"])
    for w in wallets:
        writer.writerow([
            w.label,
            w.network,
            w.currency,
            w.address,
            str(w.balance or 0),
            "1" if w.is_watch_only else "0",
            (w.notes or "").replace("\n", "\\n"),
        ])
    csv_data = output.getvalue()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=wallets_export.csv"}
    )

# ---------- CSV Import ----------
@app.route("/import", methods=["GET", "POST"])
def import_csv():
    if request.method == "POST":
        file = request.files.get("file")
        mode = request.form.get("mode", "skip")  # skip | update | upsert
        if not file or not file.filename.lower().endswith(".csv"):
            flash("Please upload a .csv file.", "danger")
            return render_template("import.html", NETWORKS=NETWORKS)

        try:
            content = file.read().decode("utf-8", errors="replace")
        except Exception:
            flash("Could not read file. Ensure it is UTF-8 encoded.", "danger")
            return render_template("import.html", NETWORKS=NETWORKS)

        reader = csv.DictReader(io.StringIO(content))
        required = {"label", "network", "currency", "address"}
        if not required.issubset({c.strip() for c in reader.fieldnames or []}):
            flash("CSV must include columns: label, network, currency, address", "danger")
            return render_template("import.html", NETWORKS=NETWORKS)

        created = 0
        updated = 0
        skipped = 0
        errors = 0

        for row in reader:
            label = (row.get("label") or "").strip()
            network = (row.get("network") or "").strip()
            currency = (row.get("currency") or "").strip().upper()
            address = (row.get("address") or "").strip()
            balance_str = (row.get("balance") or "").strip()
            is_watch_only = (row.get("is_watch_only") or "").strip() in {"1", "true", "True", "YES", "yes"}
            notes = (row.get("notes") or "").replace("\\n", "\n").strip()

            if not label or network not in dict(NETWORKS) or not currency or not address or not validate_address(network, address):
                errors += 1
                continue

            try:
                balance = Decimal(balance_str) if balance_str else Decimal("0")
            except InvalidOperation:
                errors += 1
                continue

            existing = Wallet.query.filter_by(network=network, address=address).first()

            if existing:
                if mode in {"update", "upsert"}:
                    existing.label = label
                    existing.currency = currency
                    existing.balance = balance
                    existing.is_watch_only = is_watch_only
                    existing.notes = notes or None
                    updated += 1
                else:
                    skipped += 1
            else:
                if mode in {"skip", "upsert"}:
                    w = Wallet(
                        label=label,
                        network=network,
                        currency=currency,
                        address=address,
                        balance=balance,
                        is_watch_only=is_watch_only,
                        notes=notes or None,
                    )
                    db.session.add(w)
                    created += 1
                else:
                    skipped += 1

        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            flash("Database error during import.", "danger")
            return render_template("import.html", NETWORKS=NETWORKS)

        flash(f"Import complete: {created} created, {updated} updated, {skipped} skipped, {errors} errors.", "success")
        return redirect(url_for("index"))

    return render_template("import.html", NETWORKS=NETWORKS)
# Create tables at startup (Flask 3+ compatible)
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
