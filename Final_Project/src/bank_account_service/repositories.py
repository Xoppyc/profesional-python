"""Repository protocol (Lab 4) and SQLAlchemy persistence implementation (Lab 7)."""

from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from bank_account_service.models import Account, Client, Transaction


class BankRepositoryProtocol(Protocol):
    def create_client(self, full_name: str, email: str) -> Client: ...
    def get_client(self, client_id: int) -> Client | None: ...
    def get_client_by_email(self, email: str) -> Client | None: ...
    def get_or_create_client(self, full_name: str, email: str) -> Client: ...
    def list_clients(self) -> list[Client]: ...
    def create_account(
        self, client_id: int, account_number: str, initial_balance: float
    ) -> Account: ...
    def get_account_by_id(self, account_id: int) -> Account | None: ...
    def get_account_by_number(self, account_number: str) -> Account | None: ...
    def list_accounts(self, min_balance: float | None = None) -> list[Account]: ...
    def deposit_atomic(self, account: Account, amount: float) -> Account: ...
    def withdraw_atomic(self, account: Account, amount: float) -> Account: ...
    def transfer_atomic(
        self, source: Account, target: Account, amount: float
    ) -> tuple[Account, Account]: ...
    def list_account_transactions(self, account_id: int) -> list[Transaction]: ...
    def statistics(self) -> dict[str, object]: ...


class BankRepository:
    """SQLAlchemy persistence layer for clients, accounts, and ledger transactions."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_client(self, full_name: str, email: str) -> Client:
        client = Client(full_name=full_name.strip(), email=email.strip().lower())
        self.db.add(client)
        self.db.commit()
        self.db.refresh(client)
        return client

    def get_client(self, client_id: int) -> Client | None:
        return self.db.get(Client, client_id)

    def get_client_by_email(self, email: str) -> Client | None:
        stmt = select(Client).where(func.lower(Client.email) == email.strip().lower())
        return self.db.scalar(stmt)

    def get_or_create_client(self, full_name: str, email: str) -> Client:
        existing = self.get_client_by_email(email)
        if existing is not None:
            return existing
        return self.create_client(full_name, email)

    def list_clients(self) -> list[Client]:
        return list(self.db.scalars(select(Client).order_by(Client.id)).all())

    def create_account(
        self, client_id: int, account_number: str, initial_balance: float
    ) -> Account:
        account = Account(
            client_id=client_id,
            account_number=account_number.strip().upper(),
            balance=round(initial_balance, 2),
        )
        self.db.add(account)
        self.db.flush()
        if initial_balance > 0.0:
            self.db.add(
                Transaction(
                    account_id=account.id,
                    operation="initial_deposit",
                    amount=round(initial_balance, 2),
                )
            )
        self.db.commit()
        self.db.refresh(account)
        return account

    def get_account_by_id(self, account_id: int) -> Account | None:
        return self.db.get(Account, account_id)

    def get_account_by_number(self, account_number: str) -> Account | None:
        stmt = select(Account).where(Account.account_number == account_number.strip().upper())
        return self.db.scalar(stmt)

    def list_accounts(self, min_balance: float | None = None) -> list[Account]:
        stmt = select(Account).order_by(Account.id)
        if min_balance is not None:
            stmt = stmt.where(Account.balance >= min_balance)
        return list(self.db.scalars(stmt).all())

    def deposit_atomic(self, account: Account, amount: float) -> Account:
        rounded = round(amount, 2)
        account.balance = round(account.balance + rounded, 2)
        self.db.add(Transaction(account_id=account.id, operation="deposit", amount=rounded))
        self.db.commit()
        self.db.refresh(account)
        return account

    def withdraw_atomic(self, account: Account, amount: float) -> Account:
        rounded = round(amount, 2)
        account.balance = round(account.balance - rounded, 2)
        self.db.add(Transaction(account_id=account.id, operation="withdraw", amount=rounded))
        self.db.commit()
        self.db.refresh(account)
        return account

    def transfer_atomic(
        self, source: Account, target: Account, amount: float
    ) -> tuple[Account, Account]:
        # Commit both balance adjustments and double-entry ledger rows in one transaction.
        rounded = round(amount, 2)
        try:
            source.balance = round(source.balance - rounded, 2)
            target.balance = round(target.balance + rounded, 2)
            self.db.add(
                Transaction(account_id=source.id, operation="transfer_out", amount=rounded)
            )
            self.db.add(
                Transaction(account_id=target.id, operation="transfer_in", amount=rounded)
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.db.refresh(source)
        self.db.refresh(target)
        return source, target

    def list_account_transactions(self, account_id: int) -> list[Transaction]:
        stmt = (
            select(Transaction)
            .where(Transaction.account_id == account_id)
            .order_by(Transaction.id.desc())
        )
        return list(self.db.scalars(stmt).all())

    def statistics(self) -> dict[str, object]:
        count = self.db.scalar(select(func.count(Account.id))) or 0
        total = self.db.scalar(select(func.sum(Account.balance))) or 0.0
        avg = self.db.scalar(select(func.avg(Account.balance)))
        richest = self.db.scalar(
            select(Account).order_by(Account.balance.desc(), Account.id).limit(1)
        )
        op_rows = self.db.execute(
            select(Transaction.operation, func.count(Transaction.id)).group_by(
                Transaction.operation
            )
        ).all()
        breakdown = {str(op): int(cnt) for op, cnt in op_rows}
        return {
            "total_accounts": int(count),
            "total_balance": round(float(total), 2),
            "average_balance": round(float(avg), 2) if avg is not None else None,
            "richest_account": richest,
            "operations_breakdown": dict(sorted(breakdown.items())),
        }
