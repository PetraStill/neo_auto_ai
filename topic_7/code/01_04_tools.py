import operator

from crewai import Agent
from crewai.tools import BaseTool, tool
from pydantic import BaseModel, Field

OPERATIONS = {"add": operator.add, "subtract": operator.sub,
              "multiply": operator.mul, "divide": operator.truediv}


@tool("Demo Search")
def search_web(query: str) -> str:
    """Повертає демонстраційну відповідь для запиту без доступу до мережі."""
    return f"Демонстраційна заглушка пошуку. Запит: {query}"


class CalculatorInput(BaseModel):
    left: float = Field(allow_inf_nan=False)
    operation: str
    right: float = Field(allow_inf_nan=False)


class CalculatorTool(BaseTool):
    name: str = "Calculator"
    description: str = "Обчислює add, subtract, multiply або divide для двох чисел."
    args_schema: type[BaseModel] = CalculatorInput

    def _run(self, left: float, operation: str, right: float) -> str:
        calculate = OPERATIONS.get(operation)
        if calculate is None:
            return f"Невідома операція: {operation}."
        if operation == "divide" and right == 0:
            return "Ділення на нуль неможливе."
        return str(calculate(left, right))


analyst = Agent(
    role="Data Analyst",
    goal="Аналізувати надані дані та виконувати обчислення",
    backstory="Аналітик даних із математичною освітою.",
    tools=[search_web, CalculatorTool()],
    llm="openai/gpt-4.1-mini",
)
