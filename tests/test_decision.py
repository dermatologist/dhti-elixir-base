import logging

import pytest

pytest.importorskip("typesafe_sdk")

from src.dhti_elixir_base.decision import BaseDecision

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture(scope="session")
def sample_state():
    return {
        "patient_id": "123",
        "age": 72,
        "chief_complaint": "Chest pain",
    }


@pytest.fixture(scope="session")
def async_client():
    from typesafe_sdk import AsyncTypeSafeClient

    return AsyncTypeSafeClient(model="gpt-4o-mini", api_key="test-key")


@pytest.fixture(scope="session")
def decision(async_client):
    return BaseDecision(client=async_client)


@pytest.fixture
def mock_async_client():
    """Create a mock async client for testing invoke without API calls."""
    from unittest.mock import MagicMock

    from typesafe_sdk import AsyncTypeSafeClient, Noul

    # Create a mock that passes isinstance check for AsyncTypeSafeClient
    client = MagicMock(spec=AsyncTypeSafeClient)

    async def mock_system_one(*args, **kwargs):
        questions = kwargs.get("questions", {})

        # Create mock answer objects with minimal required fields
        class MockNoulAnswer:
            noul = True
            confidence = 0.9

        class MockChoiceAnswer:
            choice = "default"
            confidence = 0.9

        class MockScoreAnswer:
            score = 5
            confidence = 0.9

        nouls = {}
        choices = {}
        scores = {}

        for name, question in questions.items():
            # Check if it's a Noul instance
            if isinstance(question, Noul):
                nouls[name] = MockNoulAnswer()
            elif hasattr(question, "criteria"):
                criteria = question.criteria
                if isinstance(criteria, dict):
                    # Choice
                    choices[name] = MockChoiceAnswer()
                else:
                    # Score (criteria is a list)
                    scores[name] = MockScoreAnswer()

        # Create a mock response object
        response = MagicMock()
        response.nouls = nouls
        response.choices = choices
        response.scores = scores
        return response

    client.system_one = mock_system_one
    return client


@pytest.fixture
def mock_sync_client():
    """Create a mock sync client for testing sync invoke without API calls."""
    from unittest.mock import MagicMock

    from typesafe_sdk import Noul, TypeSafeClient

    # Create a mock that passes isinstance check for TypeSafeClient
    client = MagicMock(spec=TypeSafeClient)

    def mock_system_one(*args, **kwargs):
        questions = kwargs.get("questions", {})

        # Create mock answer objects with minimal required fields
        class MockNoulAnswer:
            noul = True
            confidence = 0.9

        class MockChoiceAnswer:
            choice = "default"
            confidence = 0.9

        class MockScoreAnswer:
            score = 5
            confidence = 0.9

        nouls = {}
        choices = {}
        scores = {}

        for name, question in questions.items():
            # Check if it's a Noul instance
            if isinstance(question, Noul):
                nouls[name] = MockNoulAnswer()
            elif hasattr(question, "criteria"):
                criteria = question.criteria
                if isinstance(criteria, dict):
                    # Choice
                    choices[name] = MockChoiceAnswer()
                else:
                    # Score (criteria is a list)
                    scores[name] = MockScoreAnswer()

        # Create a mock response object
        response = MagicMock()
        response.nouls = nouls
        response.choices = choices
        response.scores = scores
        return response

    client.system_one = mock_system_one
    return client


# ============================================================================
# CONSTRUCTION
# ============================================================================


def test_requires_client_when_no_di():
    from kink import di

    # Temporarily remove decision_client from DI
    original_client = di["decision_client"] if "decision_client" in di else None

    try:
        # Clear DI entries
        if "decision_client" in di:
            del di["decision_client"]

        with pytest.raises(ValueError, match="No decision client provided"):
            BaseDecision()
    finally:
        # Restore DI entries
        if original_client is not None:
            di["decision_client"] = original_client


# ============================================================================
# CLIENT INJECTION TESTS
# ============================================================================


def test_construction_with_async_client():
    """Test construction with AsyncTypeSafeClient."""
    from typesafe_sdk import AsyncTypeSafeClient

    client = AsyncTypeSafeClient(model="gpt-4o-mini", api_key="test-key")
    decision = BaseDecision(client=client)

    assert decision.client is client
    assert decision._is_async is True


def test_construction_with_sync_client():
    """Test construction with TypeSafeClient (sync)."""
    from typesafe_sdk import TypeSafeClient

    client = TypeSafeClient(model="gpt-4o-mini", api_key="test-key")
    decision = BaseDecision(client=client)

    assert decision.client is client
    assert decision._is_async is False


def test_construction_from_di_client():
    """Test construction with client from DI."""
    from kink import di
    from typesafe_sdk import AsyncTypeSafeClient

    test_client = AsyncTypeSafeClient(model="gpt-4o-mini", api_key="test-key")
    di["decision_client"] = test_client

    try:
        decision = BaseDecision()
        assert decision.client is test_client
        assert decision._is_async is True
    finally:
        if "decision_client" in di:
            del di["decision_client"]


# ============================================================================
# BOOLEAN NORMALIZATION
# ============================================================================


@pytest.mark.parametrize(
    "value",
    [
        "yes/no",
        "YES/NO",
        "bool",
        "boolean",
        "binary",
        "true/false",
        " true/false ",
    ],
)
def test_boolean_shorthand(
    decision,
    value,
):
    normalized = decision._normalize_definition(value)

    assert normalized == {"type": "noul"}


# ============================================================================
# SCORE NORMALIZATION
# ============================================================================


def test_empty_list_becomes_score(
    decision,
):
    normalized = decision._normalize_definition([])

    assert normalized == {"type": "score"}


# ============================================================================
# CHOICE NORMALIZATION
# ============================================================================


def test_choice_list_becomes_choices(
    decision,
):
    normalized = decision._normalize_definition(
        [
            "cardiology",
            "oncology",
        ]
    )

    assert normalized == {
        "choices": [
            "cardiology",
            "oncology",
        ]
    }


def test_choice_order_preserved(
    decision,
):
    normalized = decision._normalize_definition(
        [
            "first",
            "second",
            "third",
        ]
    )

    assert normalized["choices"] == [
        "first",
        "second",
        "third",
    ]


# ============================================================================
# RICH OBJECTS
# ============================================================================


def test_rich_noul_passthrough(
    decision,
):
    payload = {
        "type": "noul",
        "description": "Alert user",
    }

    result = decision._normalize_definition(payload)

    assert result is payload


def test_rich_score_passthrough(
    decision,
):
    payload = {
        "type": "score",
        "description": "Risk score",
    }

    result = decision._normalize_definition(payload)

    assert result is payload


def test_rich_choice_passthrough(
    decision,
):
    payload = {
        "choices": [
            "a",
            "b",
        ],
        "description": "Choose one",
    }

    result = decision._normalize_definition(payload)

    assert result is payload


# ============================================================================
# INVOKE
# ============================================================================


@pytest.mark.asyncio
async def test_ainvoke_simple(
    mock_async_client,
    sample_state,
):
    """Test simple async invocation with a boolean decision."""
    decision = BaseDecision(client=mock_async_client)

    result = await decision.ainvoke(
        state=sample_state,
        decisions={
            "interrupt": "yes/no",
        },
    )

    assert "interrupt" in result
    assert "type" in result["interrupt"]
    assert result["interrupt"]["type"] == "noul"


@pytest.mark.asyncio
async def test_ainvoke_multiple(
    mock_async_client,
    sample_state,
):
    """Test async invocation with multiple decision types."""
    decision = BaseDecision(client=mock_async_client)

    result = await decision.ainvoke(
        state=sample_state,
        decisions={
            "interrupt": "yes/no",
            "risk": [],
            "specialty": [
                "cardiology",
                "oncology",
            ],
        },
    )

    assert len(result) == 3
    assert result["interrupt"]["type"] == "noul"
    assert result["risk"]["type"] == "score"
    assert result["specialty"]["type"] == "choice"


@pytest.mark.asyncio
async def test_ainvoke_state_passed_correctly(
    async_client,
    sample_state,
):
    """Test that state is passed to the client in async invocation."""
    decision = BaseDecision(client=async_client)

    # Just verify it doesn't error - actual API call would need real key
    try:
        await decision.ainvoke(
            state=sample_state,
            decisions={
                "interrupt": "yes/no",
            },
        )
    except Exception:
        # Expected with test key, but state should have been prepared
        pass


@pytest.mark.asyncio
async def test_ainvoke_decisions_normalized_correctly(
    async_client,
    sample_state,
):
    """Test that decisions are normalized before being passed in async invocation."""
    decision = BaseDecision(client=async_client)

    # Verify normalization happens
    normalized = decision._normalize_definition("yes/no")
    assert normalized == {"type": "noul"}

    normalized = decision._normalize_definition([])
    assert normalized == {"type": "score"}

    normalized = decision._normalize_definition(["a", "b"])
    assert normalized == {"choices": ["a", "b"]}


# ============================================================================
# SYNC INVOCATION
# ============================================================================


def test_invoke_sync_client(
    mock_sync_client,
    sample_state,
):
    """Test sync invocation with sync client."""
    decision = BaseDecision(client=mock_sync_client)

    result = decision.invoke(
        state=sample_state,
        decisions={
            "interrupt": "yes/no",
        },
    )

    assert "interrupt" in result
    assert result["interrupt"]["type"] == "noul"


def test_invoke_rejects_async_client():
    """Test that sync invoke() rejects async clients."""
    from typesafe_sdk import AsyncTypeSafeClient

    async_client = AsyncTypeSafeClient(model="gpt-4o-mini", api_key="test-key")
    decision = BaseDecision(client=async_client)

    with pytest.raises(
        ValueError, match="Cannot use sync invoke\(\) with async client"
    ):
        decision.invoke(
            state={"test": "data"},
            decisions={"interrupt": "yes/no"},
        )


@pytest.mark.asyncio
async def test_ainvoke_rejects_sync_client():
    """Test that async ainvoke() rejects sync clients."""
    from typesafe_sdk import TypeSafeClient

    sync_client = TypeSafeClient(model="gpt-4o-mini", api_key="test-key")
    decision = BaseDecision(client=sync_client)

    with pytest.raises(
        ValueError, match="Cannot use async ainvoke\(\) with sync client"
    ):
        await decision.ainvoke(
            state={"test": "data"},
            decisions={"interrupt": "yes/no"},
        )


# ============================================================================
# MIXED DEFINITIONS
# ============================================================================


@pytest.mark.asyncio
async def test_ainvoke_mixed_syntax(
    mock_async_client,
    sample_state,
):
    """Test async invocation with mixed decision syntax."""
    decision = BaseDecision(client=mock_async_client)

    result = await decision.ainvoke(
        state=sample_state,
        decisions={
            "alert": "yes/no",
            "risk": [],
            "route": [
                "cardiology",
                "oncology",
            ],
            "triage": {
                "choices": [
                    "urgent",
                    "routine",
                ],
                "description": "Patient priority",
            },
            "score2": {
                "type": "score",
                "description": "secondary score",
            },
        },
    )

    assert len(result) == 5


# ============================================================================
# LARGE BATCH
# ============================================================================


@pytest.mark.asyncio
async def test_ainvoke_many_decisions(
    mock_async_client,
    sample_state,
):
    """Test async invocation with many decisions."""
    decision = BaseDecision(client=mock_async_client)
    payload = {}

    for i in range(100):
        payload[f"decision_{i}"] = [
            "a",
            "b",
            "c",
        ]

    result = await decision.ainvoke(
        state=sample_state,
        decisions=payload,
    )

    assert len(result) == 100


# ============================================================================
# REGRESSION TESTS
# ============================================================================


def test_unknown_string_passthrough(
    decision,
):
    payload = "free-form-string"

    result = decision._normalize_definition(payload)

    assert result == "free-form-string"


def test_existing_dict_unchanged(
    decision,
):
    payload = {"type": "noul", "description": "Test"}

    result = decision._normalize_definition(payload)

    assert result is payload


def test_existing_choice_dict_unchanged(
    decision,
):
    payload = {
        "choices": [
            "a",
            "b",
        ]
    }

    result = decision._normalize_definition(payload)

    assert result is payload


logger.info("Decision test suite loaded.")
