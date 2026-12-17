"""Operator commands. Run on the server: python -m app.cli beta list | approve <email> | suspend <email>
                         python -m app.cli retention purge-audit   (delete audit events older than 12 months)"""
from __future__ import annotations

import sys

from app.db.session import SessionLocal
from app.models.identity import Account, User


def main(argv: list[str]) -> int:
    if argv[:2] == ["retention", "purge-audit"]:
        from datetime import datetime, timedelta, timezone

        from app.models.agents import AuditLog

        with SessionLocal() as db:
            n = db.query(AuditLog).filter(AuditLog.created_at < datetime.now(timezone.utc) - timedelta(days=365)).delete()
            db.commit()
        print(f"Deleted {n} audit event(s) older than 12 months.")
        return 0
    if not argv or argv[0] != "beta" or len(argv) < 2 or argv[1] not in {"list", "approve", "suspend"}:
        print(__doc__)
        return 2
    with SessionLocal() as db:
        if argv[1] == "list":
            for a in db.query(Account).order_by(Account.created_at).all():
                owner = db.get(User, a.owner_user_id)
                print(f"{a.beta_status:<10} {a.name}  <{owner.email if owner else '?'}>")
            return 0
        if len(argv) != 3:
            print("Give the owner's email address.")
            return 2
        owner = db.query(User).filter(User.email == argv[2].lower().strip()).first()
        accounts = db.query(Account).filter(Account.owner_user_id == owner.id).all() if owner else []
        if not accounts:
            print("No account is owned by that email address.")
            return 1
        for a in accounts:
            a.beta_status = "approved" if argv[1] == "approve" else "suspended"
        db.commit()
        print(f"{argv[1]}d {len(accounts)} account(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
