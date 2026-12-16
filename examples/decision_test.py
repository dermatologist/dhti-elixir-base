import asyncio
import os

from kink import di
from typesafe_sdk import AsyncTypeSafeClient, Choice, TypeSafeClient

from dhti_elixir_base import BaseDecision

di["decision_client"] = AsyncTypeSafeClient(
    api_key=os.environ["OPENROUTER_API_KEY"],
    base_url="https://openrouter.ai/api",
)
decision = BaseDecision()  # Client comes from DI


async def main():
    result = await decision.ainvoke(
        state={
            "ticket": "Chest pain in a 55-year-old male with a history of hypertension."
        },
        decisions={
            "myocardial infarction": "yes/no",
            "cardiac risk": [],
            "specialty": ["cardiology", "oncology"],
        },
    )
    print(result)


asyncio.run(main())


# Sync example
print("\n--- Sync Example ---")
sync_client = TypeSafeClient(
    api_key=os.environ["OPENROUTER_API_KEY"],
    base_url="https://openrouter.ai/api",
)
sync_decision = BaseDecision(client=sync_client)

sync_result = sync_decision.invoke(
    state={
        "ticket": "Chest pain in a 55-year-old male with a history of hypertension."
    },
    decisions={
        "myocardial infarction": "yes/no",
        "cardiac risk": [],
        "specialty": ["cardiology", "oncology"],
    },
)
print(sync_result)
