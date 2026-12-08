"""Interactive menu-driven CLI (Lab 1) backed by BankService."""

from bank_account_service.database import Base, SessionLocal, engine
from bank_account_service.repositories import BankRepository
from bank_account_service.services import BankError, BankService


def run_interactive_menu() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        service = BankService(BankRepository(session))
        while True:
            print(
                "\n=== Bank Account Service CLI ===\n"
                "1. List clients\n"
                "2. Register client\n"
                "3. Open account\n"
                "4. List accounts\n"
                "5. Deposit\n"
                "6. Withdraw\n"
                "7. Transfer\n"
                "8. Portfolio statistics\n"
                "0. Exit"
            )
            choice = input("Select option: ").strip()
            try:
                if choice == "1":
                    for c in service.list_clients():
                        print(f"[{c.id}] {c.full_name} <{c.email}>")
                elif choice == "2":
                    name = input("Full name: ")
                    email = input("Email: ")
                    created = service.create_client(name, email)
                    print(f"Created client [{created.id}] {created.full_name}")
                elif choice == "3":
                    cid = int(input("Client ID: "))
                    acc_num = input("Account number (e.g. UA0001): ")
                    bal = float(input("Initial balance: "))
                    acc = service.create_account(cid, acc_num, bal)
                    print(f"Opened [{acc.id}] {acc.account_number} (balance={acc.balance:.2f})")
                elif choice == "4":
                    for a in service.list_accounts():
                        print(f"[{a.id}] {a.account_number} | balance={a.balance:.2f}")
                elif choice == "5":
                    aid = int(input("Account ID: "))
                    amt = float(input("Amount: "))
                    acc = service.deposit(aid, amt)
                    print(f"New balance: {acc.balance:.2f}")
                elif choice == "6":
                    aid = int(input("Account ID: "))
                    amt = float(input("Amount: "))
                    acc = service.withdraw(aid, amt)
                    print(f"New balance: {acc.balance:.2f}")
                elif choice == "7":
                    src = int(input("Source Account ID: "))
                    dst = int(input("Target Account ID: "))
                    amt = float(input("Amount: "))
                    s_acc, t_acc = service.transfer(src, dst, amt)
                    print(f"Done. Source={s_acc.balance:.2f}, Target={t_acc.balance:.2f}")
                elif choice == "8":
                    stats = service.statistics()
                    print(
                        f"Accounts: {stats['total_accounts']} | "
                        f"Total: {stats['total_balance']} | Avg: {stats['average_balance']}"
                    )
                elif choice == "0":
                    break
                else:
                    print("Unknown option.")
            except (ValueError, BankError) as exc:
                print(f"Error: {exc}")
