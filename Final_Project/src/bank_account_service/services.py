"""Domain exceptions and banking business logic service layer (Labs 1, 2, 4)."""

from bank_account_service.models import Account, Client, Transaction
from bank_account_service.repositories import BankRepositoryProtocol


class BankError(Exception):
    """Base domain exception for banking operations."""


class NotFoundError(BankError):
    """Raised when a client or account does not exist."""


class DuplicateResourceError(BankError):
    """Raised when creating a client email or account number that already exists."""


class InsufficientFundsError(BankError):
    """Raised when a withdrawal or transfer exceeds available account balance."""


class InvalidTransferError(BankError):
    """Raised when a transfer targets the same source and destination account."""


class BankService:
    """Orchestrates validated banking operations against BankRepositoryProtocol."""

    def __init__(self, repo: BankRepositoryProtocol) -> None:
        self.repo = repo

    def create_client(self, full_name: str, email: str) -> Client:
        if self.repo.get_client_by_email(email) is not None:
            raise DuplicateResourceError(f"Client with email '{email.strip()}' already exists")
        return self.repo.create_client(full_name, email)

    def list_clients(self) -> list[Client]:
        return self.repo.list_clients()

    def create_account(
        self, client_id: int, account_number: str, initial_balance: float = 0.0
    ) -> Account:
        if self.repo.get_client(client_id) is None:
            raise NotFoundError(f"Client {client_id} not found")
        if self.repo.get_account_by_number(account_number) is not None:
            raise DuplicateResourceError(f"Account '{account_number.strip()}' already exists")
        return self.repo.create_account(client_id, account_number, initial_balance)

    def get_account(self, account_id: int) -> Account:
        account = self.repo.get_account_by_id(account_id)
        if account is None:
            raise NotFoundError(f"Account {account_id} not found")
        return account

    def list_accounts(
        self,
        *,
        min_balance: float | None = None,
        sort_by: str = "id",
    ) -> list[Account]:
        items = self.repo.list_accounts(min_balance=min_balance)
        if sort_by == "balance":
            return sorted(items, key=lambda a: (-a.balance, a.account_number))
        if sort_by == "account_number":
            return sorted(items, key=lambda a: a.account_number)
        return items

    def deposit(self, account_id: int, amount: float) -> Account:
        account = self.get_account(account_id)
        return self.repo.deposit_atomic(account, amount)

    def withdraw(self, account_id: int, amount: float) -> Account:
        account = self.get_account(account_id)
        if account.balance < amount:
            raise InsufficientFundsError("Insufficient funds")
        return self.repo.withdraw_atomic(account, amount)

    def transfer(
        self, source_account_id: int, target_account_id: int, amount: float
    ) -> tuple[Account, Account]:
        if source_account_id == target_account_id:
            raise InvalidTransferError("Source and target accounts must differ")
        source = self.get_account(source_account_id)
        target = self.get_account(target_account_id)
        if source.balance < amount:
            raise InsufficientFundsError("Insufficient funds")
        return self.repo.transfer_atomic(source, target, amount)

    def list_transactions(self, account_id: int) -> list[Transaction]:
        self.get_account(account_id)
        return self.repo.list_account_transactions(account_id)

    def statistics(self) -> dict[str, object]:
        return self.repo.statistics()
