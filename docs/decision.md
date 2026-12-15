# Decision Module

The `decision` module provides a decision-making framework built on the TypeSafe SDK, supporting boolean decisions, multiple-choice selections, and scoring mechanisms.

**Installation**

```bash
pip install "dhti-elixir-base[decision]"
```

## Quick Start

```python
from typesafe_sdk import AsyncTypeSafeClient
from dhti_elixir_base.decision import BaseDecision

client = AsyncTypeSafeClient(model="typesafe/jev-1.14", api_key="your-api-key")
decision = BaseDecision(client=client)

result = await decision.ainvoke(
    state={"patient_symptoms": "chest pain"},
    decisions={
        "is_emergency": "yes/no",
        "risk_level": [],
        "department": ["cardiology", "emergency", "general"]
    }
)
```

### Synchronous Usage

```python
from typesafe_sdk import TypeSafeClient
from dhti_elixir_base.decision import BaseDecision

client = TypeSafeClient(model="typesafe/jev-1.14", api_key="your-api-key")
decision = BaseDecision(client=client)

result = decision.invoke(
    state={"patient_symptoms": "chest pain"},
    decisions={
        "is_emergency": "yes/no",
        "risk_level": [],
        "department": ["cardiology", "emergency", "general"]
    }
)
```

## Decision Types

- **Boolean**: `"yes/no"`, `"bool"`, `"true/false"`
- **Choice**: `["option1", "option2", "option3"]`
- **Score**: `[]` (empty list)

## Using Decision in a Chain

The `BaseDecision` class extends `BaseChain`, making it a runnable component:

```python
from dhti_elixir_base.decision import BaseDecision
from dhti_elixir_base.chain import BaseChain

decision_node = BaseDecision(client=client)

chain = BaseChain(
    name="triage_chain",
    nodes=[
        {"name": "assessment", "runnable": assessment_logic},
        {"name": "decision", "runnable": decision_node.bind(decisions={
            "is_emergency": "yes/no",
            "department": ["er", "icu", "ward"]
        })},
        {"name": "action", "runnable": action_logic}
    ]
)

result = await chain.invoke({"patient_data": {...}})
```

## Dependency Injection

```python
from kink import di
from typesafe_sdk import AsyncTypeSafeClient

di["decision_client"] = AsyncTypeSafeClient(model="gpt-4o", api_key="...")
decision = BaseDecision()  # Uses DI client automatically
```

## Response Format

```python
{
    "is_emergency": {"value": True, "confidence": 0.95, "type": "noul"},
    "department": {"value": "cardiology", "confidence": 0.87, "type": "choice"},
    "risk_score": {"value": 7.5, "confidence": 0.92, "type": "score"}
}
```
