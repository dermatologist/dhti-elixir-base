# Decision Module

## Overview

The `decision.py` module provides a clean interface for TypeSafe SDK integration, using direct client injection following established patterns in the codebase.

## Architecture

### Direct Client Injection

The module uses a simple, direct approach:

```python
from typesafe_sdk import AsyncTypeSafeClient
from src.dhti_elixir_base.decision import BaseDecision

client = AsyncTypeSafeClient(model="gpt-4o", api_key="...")
decision = BaseDecision(client=client)
```

### Dependency Injection Support

Clients can also be provided via DI:

```python
from kink import di

di["decision_client"] = AsyncTypeSafeClient(model="gpt-4o", api_key="...")
decision = BaseDecision()  # Client comes from DI
```

## Supported Decision Types

### Shorthand Syntax

- `"yes/no"` → Noul (boolean)
- `[]` → Score (rating)
- `["a", "b"]` → Choice (selection)

### Rich Definitions

```python
{
    "type": "noul",
    "description": "Alert user"
}

{
    "type": "score",
    "description": "Risk score"
}

{
    "choices": ["cardiology", "oncology"],
    "description": "Select specialty"
}
```

## Usage Example

```python
from typesafe_sdk import AsyncTypeSafeClient
from src.dhti_elixir_base.decision import BaseDecision

# Initialize
client = AsyncTypeSafeClient(model="gpt-4o", api_key="your-key")
decision = BaseDecision(client=client)

# Invoke
result = await decision.invoke(
    state={"patient_id": "123", "age": 72},
    decisions={
        "interrupt": "yes/no",
        "risk": [],
        "specialty": ["cardiology", "oncology"],
    }
)

# Result format
# {
#     "interrupt": {"value": True, "confidence": 0.9, "type": "noul"},
#     "risk": {"value": 5, "confidence": 0.8, "type": "score"},
#     "specialty": {"value": "cardiology", "confidence": 0.95, "type": "choice"}
# }
```

## Implementation Details

### Client Type Detection

The module automatically detects whether the client is sync or async:

```python
self._is_async = isinstance(self.client, AsyncTypeSafeClient)
```

### Sync Client Support

Sync clients are automatically wrapped to run in an executor:

```python
if self._is_async:
    response = await self.client.system_one(...)
else:
    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(
        None,
        lambda: self.client.system_one(...)
    )
```

### Question Building

Normalized definitions are converted to TypeSafe question objects:

- `{"type": "noul"}` → `Noul(instructions=...)`
- `{"type": "score"}` → `Score(criteria=...)`
- `{"choices": [...]}` → `Choice(criteria={...})`

### Response Normalization

TypeSafe responses are normalized to a consistent format:

```python
{
    "value": ...,      # The decision value
    "confidence": ..., # Confidence score (if available)
    "type": ...        # "noul", "score", or "choice"
}
```

## Testing

### Mock Client Fixture

Tests use a mock client that passes `isinstance()` checks:

```python
@pytest.fixture
def mock_async_client():
    from unittest.mock import MagicMock
    from typesafe_sdk import AsyncTypeSafeClient

    client = MagicMock(spec=AsyncTypeSafeClient)

    async def mock_system_one(*args, **kwargs):
        # Return mock responses
        response = MagicMock()
        response.nouls = {...}
        response.choices = {...}
        response.scores = {...}
        return response

    client.system_one = mock_system_one
    return client
```

### Test Coverage

- 29 tests covering construction, normalization, and invocation
- 80% code coverage
- Both sync and async client support tested

## Design Principles

1. **Simplicity**: Direct client injection without intermediate abstractions
2. **Consistency**: Follows patterns from `chain.py` and `agent.py`
3. **Flexibility**: Supports both sync and async clients
4. **Clarity**: Clear error messages and validation
