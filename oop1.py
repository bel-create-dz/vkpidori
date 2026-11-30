from abc import ABC, abstractmethod
from uuid import uuid4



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


# 1. Накопительные счета
s1 = SavingsAccount("Анна", 10_000, "ACTIVE", "RUB", min_balance=1000, monthly_rate=2)
s2 = SavingsAccount("Иван", 3000, "ACTIVE", "RUB", min_balance=1000, monthly_rate=1)

s1.apply_monthly_interest()
print(s1.get_account_info()["Balance"])  # 10200 с учётом 2%

try:
    s2.withdraw(2500)  # Осталось бы 500 при минимуме 1000
except InvalidOperationError as error:
    print(error)

# 2. Премиальные счета
p1 = PremiumAccount("Илья", 1000, "ACTIVE", "RUB", withdrawal_fee=50)
p2 = PremiumAccount("Ольга", 200_000, "ACTIVE", "RUB", withdrawal_fee=100)

p1.withdraw(1200)
print(p1.get_account_info()["Balance"])  # -250 с учётом комиссии

p2.withdraw(100_000)
print(p2.get_account_info()["Balance"])  # 99900

# 3. Инвестиционные счета
i1 = InvestmentAccount("Максим", 10_000, "ACTIVE", "RUB")
i2 = InvestmentAccount("Мария", 5000, "ACTIVE", "RUB")

i1.invest("stocks", 3000)
i1.invest("bonds", 2000)
i2.invest("etf", 1000)

rates = {"stocks": 10, "bonds": 4, "etf": 7}
print(i1.project_yearly_growth(rates))  # 380.0
print(i2.project_yearly_growth(rates))  # 70.0


















