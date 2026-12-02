from abc import ABC, abstractmethod
from logging import raiseExceptions
from uuid import uuid4
from datetime import datetime


class AccountFrozenError(Exception):
    pass

class AccountClosedError(Exception):
    pass

class InvalidOperationError(ValueError):
    pass

class InsufficientFundsError(Exception):
    pass


class AbstractAccount(ABC):
    _used_ids = set()


    def __init__(self, profile_data, balance, account_status, uuid = None ):
        if uuid is None:
            uuid = uuid4().hex[:8]
            while uuid in self._used_ids:
                uuid = uuid4().hex[:8]
        else:
            if not isinstance(uuid, str) or not uuid.strip():
                raise ValueError("Строка не должна быть пустой")
            uuid = uuid.strip()
            if uuid in self._used_ids:
                raise ValueError("Даннный номер уже занят")

        self._uuid = uuid
        self.profile_data = profile_data
        self._account_status = account_status
        self._balance = balance
        self._used_ids.add(uuid)


    @property
    def uuid(self):
        return self._uuid

    @abstractmethod
    def deposit(self, amount):
        pass

    @abstractmethod
    def withdraw(self, amount):
        pass

    @abstractmethod
    def get_account_info(self):
        pass



class BankAccount(AbstractAccount):
    ALLOWWED_CURRENCY = ("USD", "EUR", "RUB", "CNY", "KZT")
    ACCOUNT_STATUS = ("FROZEN", "CLOSED", "ACTIVE")
    def __init__(self, profile_data, balance, account_status, currency, uuid = None, withdrawal_limit=50_000):
        if not isinstance(profile_data, str) or not profile_data.strip():
            raise ValueError("Имя владельца должно быть непустой строкой")
        if account_status not in self.ACCOUNT_STATUS:
            raise ValueError("Unknown account status")

        if currency not in BankAccount.ALLOWWED_CURRENCY:
            raise ValueError("Доступные валюты: USD, EUR, RUB, CNY, KZT")
        if type(balance) not in ( int, float ):
            raise ValueError("Баланс должен быть числом")
        if not(0 <= balance < float('inf')):
            raise ValueError("Баланс должен быть конечным числом от нуля")
        if type(withdrawal_limit) not in (int, float) or not (0 < withdrawal_limit < float("inf")):
            raise ValueError("Лимит снятия должен быть положительным конечным числом")

        super().__init__(profile_data, balance, account_status, uuid=uuid)
        self.currency = currency
        self.withdrawal_limit = withdrawal_limit

    def _check_operation(self, operation):
        if self._account_status == "FROZEN":
            raise AccountFrozenError("Аккаунт заморожен")
        if self._account_status == "CLOSED":
            raise AccountClosedError("Аккаунт закрыт")
        if self._account_status != "ACTIVE":
            raise ValueError("Неизвестный статус")
        if type(operation) not in (int, float) or not (0 < operation < float("inf")):
            raise InvalidOperationError("Сумма операции должна быть положительным конечным числом")

        current_hour = datetime.now().hour
        if 0 <= current_hour < 5:
            raise InvalidOperationError("Денежные операции недоступны с 00:00 до 05:00")


    def _check_withdrawal_limit(self, amount):
        if amount > self.withdrawal_limit:
            raise InvalidOperationError("Превышен лимит на одно снятие")

    def deposit(self, amount):
        self._check_operation(amount)
        new_balance = self._balance + amount
        if new_balance == float('inf'):
            raise ValueError("Недопустимый баланс")
        else:
            self._balance = new_balance


    def withdraw(self, amount):
        self._check_operation(amount)
        self._check_withdrawal_limit(amount)
        if self._balance < amount:
            raise InsufficientFundsError("Недостаточно средств")
        else:
            self._balance -= amount


    def get_account_info(self):
        return {
            "Profile": self.profile_data,
            "AccountStatus": self._account_status,
            "Balance": self._balance,
            "Currency": self.currency,
            "uuid": self._uuid,
        }

    def __str__(self):
        return (
            f"{type(self).__name__} | {self.profile_data} | "
            f"№ ****{self.uuid[-4:]} | {self._account_status} | "
            f"{self._balance} {self.currency}"
        )

class SavingsAccount(BankAccount):

    def __init__(self, profile_data, balance, account_status, currency, min_balance, monthly_rate, uuid = None):

        super().__init__(profile_data, balance, account_status, currency, uuid = uuid)
        self.min_balance = min_balance
        self.monthly_rate = monthly_rate


    def withdraw(self, amount):
        self._check_operation(amount)
        new_balance = self._balance - amount
        if new_balance < 0:
            raise InsufficientFundsError("Недостаточно средств")

        if new_balance < self.min_balance:
            raise InvalidOperationError("После снятия остаток будет ниже минимума")

        self._balance = new_balance

    def apply_monthly_interest(self):
        monthly_interest_sum = self.monthly_rate * self._balance / 100
        if monthly_interest_sum > 0:
            self.deposit(monthly_interest_sum)

    def get_account_info(self):
        return {'Profile': self.profile_data,
                'AccountStatus': self._account_status,
                'Balance': self._balance,
                'Currency': self.currency,
                'MinBalance': self.min_balance,
                'MonthlyRate': self.monthly_rate,
                'uuid': self._uuid,}

    def __str__(self):
        return (
            f"{super().__str__()} | Минимальный остаток: {self.min_balance} {self.currency}"
            f" | Ставка в месяц: {self.monthly_rate}%"
        )


class PremiumAccount(BankAccount):
    def __init__(self, profile_data, balance, account_status, currency, withdrawal_fee, overdraft_limit = 10000, uuid = None, withdrawal_limit = 150000):
        if type(overdraft_limit) not in (int, float) or not (0 <= overdraft_limit < float("inf")):
            raise ValueError("Лимит овердрафта должен быть неотрицательным конечным числом")
        if type(withdrawal_fee) not in (int, float) or not (0 <= withdrawal_fee < float("inf")):
            raise ValueError("Комиссия должна быть неотрицательным конечным числом")
        super().__init__(profile_data, balance, account_status, currency, uuid = uuid, withdrawal_limit = withdrawal_limit)
        self.overdraft_limit = overdraft_limit
        self.withdrawal_fee = withdrawal_fee

    def withdraw(self, amount):
        self._check_operation(amount)
        self._check_withdrawal_limit(amount)
        new_balance = self._balance - amount - self.withdrawal_fee
        if new_balance < -self.overdraft_limit:
            raise InsufficientFundsError("Превышен лимит овердрафта")

        self._balance = new_balance
    def __str__(self):
        return (f"{super().__str__()} | Лимит на снятие: {self.withdrawal_limit} {self.currency} | "
                f"Лимит овердрафта: {self.overdraft_limit} | Комиссия на снятие: {self.withdrawal_fee}")

    def get_account_info(self):
        info = super().get_account_info()
        info["withdrawal_fee"] = self.withdrawal_fee
        info["overdraft_limit"] = self.overdraft_limit
        info["withdrawal_limit"] = self.withdrawal_limit
        return info



class InvestmentAccount(BankAccount):
    def __init__(self, profile_data, balance, account_status, currency, uuid = None):
        super().__init__(profile_data, balance, account_status, currency, uuid = uuid)
        self.portfolio = {"stocks": 0, "bonds": 0, "etf": 0}

    def invest(self, asset_type, amount):
        if asset_type not in self.portfolio:
            raise InvalidOperationError("Несуществующий тип активов")
        self._check_operation(amount)
        if amount > self._balance:
            raise InsufficientFundsError("Недостаточно средств для инвестиции")
        self._balance -= amount
        self.portfolio[asset_type] += amount


    def project_yearly_growth(self, growth_rates):
        total_growth = 0

        for asset_type, rate in growth_rates.items():
            amount = self.portfolio[asset_type]
            total_growth += amount * rate / 100

        return total_growth


    def __str__(self):
        return (f"{super().__str__()} | Инвестиционный портфель {self.portfolio}")

    def get_account_info(self):
        info = super().get_account_info()
        info['Portfolio'] = self.portfolio.copy()
        return info

    def withdraw(self, amount):
        self._check_operation(amount)

        if amount > self._balance:
            raise InsufficientFundsError("Недостаточно свободных средств для снятия")

        self._balance -= amount


class Client:
    CLIENT_STATUSES = ('ACTIVE', 'BLOCKED')
    def __init__(self,full_name, age, contacts, password, client_status= "ACTIVE", uuid = None):
        if type(age) is not int or age < 18:
            raise ValueError("Возраст должен быть целым числом от 18 лет")
        self.full_name = full_name
        self.age = age
        self.account_ids = []
        self.client_status = client_status
        self.uuid = uuid4().hex if uuid is None else uuid
        self.contacts = contacts
        self.password = password
        self.failed_attempts = 0

class Bank:
    def __init__(self):
        self.clients = {}
        self.accounts = {}
        self.suspicious_actions = []

    def add_client(self, client):
        if client.uuid in self.clients:
            raise InvalidOperationError("not avaliable")

        self.clients[client.uuid] = client

    def open_account(self, client_id, balance, currency):
        if client_id not in self.clients:
            raise InvalidOperationError("Клиент с таким ID не найден")

        client = self.clients[client_id]


        account = BankAccount(
            profile_data=client.full_name,
            balance=balance,
            account_status="ACTIVE",
            currency=currency
        )

        self.accounts[account.uuid] = account
        client.account_ids.append(account.uuid)
        return account


    def freeze_account(self, account_id):
        account = self.search_accounts(account_id)

        if account._account_status == "CLOSED":
            raise AccountClosedError("Счёт уже закрыт")

        if account._account_status == "FROZEN":
            raise InvalidOperationError("Счёт уже заморожен")

        account._account_status = "FROZEN"


    def close_account(self, account_id):
        account = self.search_accounts(account_id)



        if account._account_status == "CLOSED":
            raise AccountClosedError("Счёт уже закрыт")

        account._account_status = "CLOSED"


    def unfreeze_account(self, account_id):
        account = self.search_accounts(account_id)

        if account._account_status == "ACTIVE":
            raise InvalidOperationError("Счёт уже активен")

        if account._account_status == "CLOSED":
            raise AccountClosedError("Счёт закрыт")

        if account._account_status == "FROZEN":
            account._account_status = "ACTIVE"


    def authenticate_client(self, client_id, password):
        if client_id not in self.clients:
            raise InvalidOperationError("Клиент с таким ID не найден")



        client = self.clients[client_id]

        if client.client_status == "BLOCKED":
            raise InvalidOperationError("Вход заблокирован")

        if password != client.password:
            client.failed_attempts += 1

            if client.failed_attempts >= 3:
                client.client_status = "BLOCKED"

                self.suspicious_actions.append({
                    "client_id": client.uuid,
                    "action": "Три неверные попытки входа подряд",
                    "time": datetime.now(),
                })

                raise InvalidOperationError("Три неверные попытки. Вход заблокирован")

            raise InvalidOperationError("Неверный пароль")

        client.failed_attempts = 0
        return True

    def search_accounts(self, account_id):
        if account_id not in self.accounts:
            raise InvalidOperationError("Счёт с таким номером не найден")

        account = self.accounts[account_id]

        return account

    def get_total_balance(self, client_id):
        if client_id not in self.clients:
            raise InvalidOperationError("Клиент с таким ID не найден")

        client = self.clients[client_id]
        total_balance = {}

        for account_id in client.account_ids:
            account = self.search_accounts(account_id)
            info = account.get_account_info()
            currency = info["Currency"]

            if currency not in total_balance:
                total_balance[currency] = 0

            total_balance[currency] += info["Balance"]

        return total_balance

    def get_clients_ranking(self, currency="RUB"):
        ranking = []

        for client_id, client in self.clients.items():
            totals = self.get_total_balance(client_id)
            balance = totals.get(currency, 0)
            ranking.append((client.full_name, balance))

        ranking.sort(key=lambda entry: entry[1], reverse=True)
        return ranking


# 1. Создаём банк и регистрируем двух клиентов
bank = Bank()

ivan = Client("Иван Петров", 20, {}, password="ivan123")
anna = Client("Анна Смирнова", 22, {}, password="anna123")

bank.add_client(ivan)
bank.add_client(anna)

assert len(bank.clients) == 2

# 2. Ивану открываем два счёта, Анне — один
ivan_rub = bank.open_account(ivan.uuid, 1000, "RUB")
ivan_usd = bank.open_account(ivan.uuid, 50, "USD")
anna_rub = bank.open_account(anna.uuid, 5000, "RUB")

assert ivan.account_ids == [ivan_rub.uuid, ivan_usd.uuid]
assert anna.account_ids == [anna_rub.uuid]
assert bank.get_total_balance(ivan.uuid) == {"RUB": 1000, "USD": 50}
print("Счета открыты и привязаны к своим владельцам")

# 3. Иван ошибается один раз, затем вводит правильный пароль
try:
    bank.authenticate_client(ivan.uuid, "ошибка")
except InvalidOperationError as error:
    print(error)  # Неверный пароль

assert ivan.failed_attempts == 1
assert bank.authenticate_client(ivan.uuid, "ivan123") is True
assert ivan.failed_attempts == 0
print("Иван вошёл, счётчик ошибок сброшен")

# 4. Анна ошибается три раза подряд
for attempt in range(1, 4):
    try:
        bank.authenticate_client(anna.uuid, "ошибка")
    except InvalidOperationError as error:
        print(f"Попытка {attempt}: {error}")

assert anna.client_status == "BLOCKED"
assert ivan.client_status == "ACTIVE"

# После блокировки даже правильный пароль не даёт Анне войти
try:
    bank.authenticate_client(anna.uuid, "anna123")
except InvalidOperationError as error:
    print(error)  # Вход заблокирован
else:
    raise AssertionError("Заблокированному клиенту удалось войти")

# 5. Замораживаем только рублёвый счёт Ивана
bank.freeze_account(ivan_rub.uuid)

assert ivan_rub.get_account_info()["AccountStatus"] == "FROZEN"
assert ivan_usd.get_account_info()["AccountStatus"] == "ACTIVE"

try:
    ivan_rub.withdraw(100)
except AccountFrozenError as error:
    print(error)  # Аккаунт заморожен
else:
    raise AssertionError("Удалось снять деньги с замороженного счёта")

assert ivan_rub.get_account_info()["Balance"] == 1000

# 6. Размораживаем счёт и проверяем итоговый статус
bank.unfreeze_account(ivan_rub.uuid)
assert ivan_rub.get_account_info()["AccountStatus"] == "ACTIVE"

print("Все проверки пройдены")










