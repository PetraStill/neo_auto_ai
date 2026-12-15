from dataclasses import dataclass
from decimal import Decimal

@dataclass
class CostTracker:
    """Облік одного тарифу протягом одного облікового періоду."""
    input_per_million: Decimal
    output_per_million: Decimal
    budget_usd: Decimal
    total_input_tokens: int = 0
    total_output_tokens: int = 0

    def __post_init__(self) -> None:
        prices = (self.input_per_million, self.output_per_million, self.budget_usd)
        if any(not price.is_finite() or price < 0 for price in prices) or self.budget_usd == 0:
            raise ValueError("Введіть невід’ємні тарифи та додатний бюджет.")

    def record(self, input_tokens: int, output_tokens: int) -> None:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("Кількості токенів мають бути невід’ємними.")
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens

    @property
    def total_cost_usd(self) -> Decimal:
        return (self.total_input_tokens * self.input_per_million
                + self.total_output_tokens * self.output_per_million) / 1_000_000

    @property
    def budget_remaining(self) -> Decimal:
        return self.budget_usd - self.total_cost_usd

    def check_budget(self) -> tuple[bool, str]:
        if self.total_cost_usd >= self.budget_usd:
            return False, "Бюджет вичерпано."
        if self.total_cost_usd >= self.budget_usd * Decimal("0.8"):
            return True, "Використано щонайменше 80% бюджету."
        return True, "Витрати в межах бюджету."

if __name__ == "__main__":
    # Умовні ціни у доларах США за мільйон токенів.
    tracker = CostTracker(Decimal("1.50"), Decimal("7.50"), Decimal("50.00"))
    tracker.record(5_000, 2_000)
    print(f"Вартість: {tracker.total_cost_usd:.4f}, залишок: {tracker.budget_remaining:.2f}")
    print(tracker.check_budget()[1])
