# Decision Module Improvement Plan

## Objective

Simplify `decision.py` to accept TypeSafeClient instances (sync or async) via dependency injection using `get_di("decision_model")`, following the pattern established in `chain.py` and `agent.py`.

---

## Current State Analysis

### 1. TypeSafe SDK Client Types

- **`TypeSafeClient`** (sync): Synchronous client for TypeSafe operations
- **`AsyncTypeSafeClient`** (async): Asynchronous client for TypeSafe operations
- Both expose identical `system_one()` API with same signature

### 2. Current `decision.py` Architecture

```
BaseDecision (extends BaseChain)
  ├── model: BaseDecisionModel (abstract)
  │   └── TypeSafeDecisionModel (concrete implementation)
  │       ├── client: Optional[AsyncTypeSafeClient]
  │       └── model: Optional[str]
  │
  └── _resolve_model(): Tries to get model from DI
```

**Issues:**

- Overly complex abstraction with `BaseDecisionModel` interface
- Fallback `get_di()` function with wrong signature
- Only supports `AsyncTypeSafeClient`, not sync variant
- Nested indirection: `BaseDecision` → `BaseDecisionModel` → `AsyncTypeSafeClient`

### 3. Reference Patterns

#### `chain.py` Pattern (Simple DI)

```python
def __init__(self, main_llm=None, ...):
    self._main_llm = main_llm or get_di("base_main_llm")
    self._clinical_llm = clinical_llm or get_di("base_clinical_llm")
```

#### `agent.py` Pattern (Simple DI)

```python
def __init__(self, llm=None, ...):
    self.llm = llm or get_di("function_llm")
```

**Key Principles:**

- Direct parameter injection with DI fallback
- No intermediate abstraction layers
- Simple, readable, testable

---

## Proposed Improvements

### Phase 1: Simplify Architecture

#### 1.1 Remove `BaseDecisionModel` Abstraction

**Rationale:** The interface adds complexity without benefit. Direct client usage is clearer.

**Current:**

```python
class BaseDecisionModel(ABC):
    @abstractmethod
    async def evaluate(self, *, state, decisions) -> Dict[str, Any]:
        pass

class TypeSafeDecisionModel(BaseDecisionModel):
    def __init__(self, client: Optional[AsyncTypeSafeClient] = None, ...):
        ...
    async def evaluate(self, *, state, decisions) -> Dict[str, Any]:
        ...
```

**Proposed:**

```python
class BaseDecision(BaseChain):
    def __init__(
        self,
        client: Optional[Union[TypeSafeClient, AsyncTypeSafeClient]] = None,
        model: Optional[str] = None,
    ):
        self.client = client or get_di("decision_client")
        self.model = model or get_di("decision_model")
```

#### 1.2 Support Both Sync and Async Clients

**Rationale:** Allow flexibility for different use cases.

```python
from typing import Union
from typesafe_sdk import TypeSafeClient, AsyncTypeSafeClient

ClientType = Union[TypeSafeClient, AsyncTypeSafeClient]

class BaseDecision(BaseChain):
    def __init__(
        self,
        client: Optional[ClientType] = None,
        model: Optional[str] = None,
    ):
        self.client = client or get_di("decision_client")
        self.model = model
        self._is_async = isinstance(self.client, AsyncTypeSafeClient)
```

### Phase 2: Update Bootstrap Pattern

#### 2.1 Bootstrap Configuration

**File:** `tests/bootstrap.py`

```python
from typesafe_sdk import AsyncTypeSafeClient  # or TypeSafeClient for sync

def bootstrap():
    # ... existing code ...

    # Option 1: Inject client directly
    di["decision_client"] = AsyncTypeSafeClient(model="gpt-4o")

    # Option 2: Inject model name (client created lazily)
    di["decision_model"] = "gpt-4o"
```

#### 2.2 Production Configuration

**File:** `src/dhti_elixir_base/mydi.py` or DI setup

```python
# In production DI setup
di["decision_client"] = AsyncTypeSafeClient(
    model=os.getenv("TYPESAFE_MODEL", "gpt-4o"),
    api_key=os.getenv("TYPESAFE_API_KEY")
)
```

### Phase 3: Simplify Invoke Logic

#### 3.1 Unified Invoke Method

```python
class BaseDecision(BaseChain):
    async def invoke(
        self,
        state: Dict[str, Any],
        decisions: Dict[str, Any],
        **kwargs,
    ) -> Dict[str, Any]:
        # Normalize decisions
        normalized = {
            name: self._normalize_definition(defn)
            for name, defn in decisions.items()
        }

        # Build questions
        questions = {
            name: self._build_question(defn)
            for name, defn in normalized.items()
        }

        # Call client
        if self._is_async:
            response = await self.client.system_one(
                state=state,
                questions=questions,
                model=self.model,
            )
        else:
            # For sync client, run in executor
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                self.client.system_one,
                state,
                questions,
            )

        return self._normalize_response(response)
```

#### 3.2 Sync Alternative (Optional)

```python
def invoke_sync(
    self,
    state: Dict[str, Any],
    decisions: Dict[str, Any],
) -> Dict[str, Any]:
    """Synchronous invoke for sync clients."""
    if self._is_async:
        raise RuntimeError("Use async invoke for async clients")

    normalized = {
        name: self._normalize_definition(defn)
        for name, defn in decisions.items()
    }

    questions = {
        name: self._build_question(defn)
        for name, defn in normalized.items()
    }

    response = self.client.system_one(
        state=state,
        questions=questions,
        model=self.model,
    )

    return self._normalize_response(response)
```

### Phase 4: Update Tests

#### 4.1 Test Bootstrap

```python
# tests/bootstrap.py
from typesafe_sdk import AsyncTypeSafeClient

def bootstrap():
    # ... existing code ...

    # For testing, use a mock or test client
    di["decision_client"] = AsyncTypeSafeClient(model="gpt-4o-mini")
```

#### 4.2 Test Patterns

```python
# tests/test_decision.py
@pytest.fixture
def decision_client():
    """Provide test client via DI."""
    return AsyncTypeSafeClient(model="gpt-4o-mini")

def test_with_injected_client(decision_client):
    decision = BaseDecision(client=decision_client)
    assert decision.client is decision_client

def test_with_di_client():
    # Client comes from DI
    decision = BaseDecision()
    assert decision.client is not None
```

---

## Implementation Checklist

### Core Changes

- [ ] Remove `BaseDecisionModel` abstract class
- [ ] Remove `TypeSafeDecisionModel` wrapper class
- [ ] Update `BaseDecision.__init__()` to accept client directly
- [ ] Add client type detection (sync vs async)
- [ ] Simplify `_resolve_model()` to `get_di("decision_client")`
- [ ] Update `invoke()` to use client directly
- [ ] Add optional `invoke_sync()` for sync clients

### Bootstrap Updates

- [ ] Update `tests/bootstrap.py` to register `decision_client`
- [ ] Document production DI setup pattern
- [ ] Add example configurations

### Test Updates

- [ ] Update test fixtures to use new pattern
- [ ] Add tests for sync client support
- [ ] Add tests for async client support
- [ ] Verify all 26 existing tests still pass

### Documentation

- [ ] Update module docstring with new usage pattern
- [ ] Add examples for both sync and async usage
- [ ] Document bootstrap configuration options

---

## Expected Benefits

1. **Simplicity:** Direct client injection, no intermediate abstractions
2. **Flexibility:** Support both sync and async TypeSafe clients
3. **Consistency:** Follows established patterns from `chain.py` and `agent.py`
4. **Testability:** Easy to mock/inject test clients
5. **Clarity:** Clearer data flow and responsibility boundaries

---

## Migration Path

### Step 1: Add New Pattern (Backward Compatible)

- Add client parameter to `BaseDecision.__init__()`
- Keep existing `TypeSafeDecisionModel` for backward compatibility
- Update tests to use new pattern

### Step 2: Deprecate Old Pattern

- Add deprecation warnings for `BaseDecisionModel`
- Update documentation
- Migrate internal usage

### Step 3: Remove Old Pattern

- Remove deprecated classes
- Clean up code

---

## Risk Assessment

| Risk                    | Likelihood | Impact | Mitigation                            |
| ----------------------- | ---------- | ------ | ------------------------------------- |
| Breaking existing tests | Medium     | Low    | Keep backward compatibility initially |
| Sync/async confusion    | Low        | Medium | Clear documentation and type hints    |
| DI configuration errors | Medium     | Low    | Provide clear bootstrap examples      |

---

## Next Steps

1. **Review this plan** with team/stakeholders
2. **Create feature branch** for implementation
3. **Implement Phase 1** (architecture simplification)
4. **Update tests** to verify new pattern
5. **Implement Phase 2-4** iteratively
6. **Run full test suite** to ensure no regressions
7. **Update documentation**
8. **Merge and deploy**

---

## Questions for Clarification

1. Should we maintain backward compatibility with `BaseDecisionModel`?
2. Do we need sync client support, or async-only is sufficient?
3. Should `invoke()` always be async, or provide both sync/async variants?
4. What's the preferred DI key: `decision_client` or `decision_model`?
5. Should we support lazy client creation (pass model name, create client later)?
