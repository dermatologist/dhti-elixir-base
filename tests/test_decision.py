import logging

import pytest

from src.dhti_elixir_base.decision import (
    BaseDecision,
    BaseDecisionModel,
    TypeSafeDecisionModel,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# TEST MODELS
# ============================================================================


class FakeDecisionModel(BaseDecisionModel):
    """
    Simple model for unit testing BaseDecision without
    requiring the TypeSafe SDK.
    """

    def __init__(self):
        self.last_state = None
        self.last_decisions = None

    async def evaluate(
        self,
        *,
        state,
        decisions,
    ):
        self.last_state = state
        self.last_decisions = decisions

        return {
            name: {
                "value": "ok",
                "type": definition.get("type", "choice"),
            }
            for name, definition in decisions.items()
        }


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
def fake_model():
    return FakeDecisionModel()


@pytest.fixture(scope="session")
def decision(fake_model):
    return BaseDecision(model=fake_model)


# ============================================================================
# CONSTRUCTION
# ============================================================================


def test_construction_with_model(
    fake_model,
):
    engine = BaseDecision(model=fake_model)

    assert engine.model is fake_model


def test_requires_model_when_no_di():
    from kink import di

    # Temporarily remove decision_model from DI
    original_model = di["decision_model"] if "decision_model" in di else None
    original_client = di["decision_client"] if "decision_client" in di else None

    try:
        # Clear DI entries
        if "decision_model" in di:
            del di["decision_model"]
        if "decision_client" in di:
            del di["decision_client"]

        with pytest.raises(ValueError):
            BaseDecision(model=None)
    finally:
        # Restore DI entries
        if original_model is not None:
            di["decision_model"] = original_model
        if original_client is not None:
            di["decision_client"] = original_client


def test_typesafe_model_is_valid():

    assert issubclass(
        TypeSafeDecisionModel,
        BaseDecisionModel,
    )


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
    assert decision._legacy_model is None


def test_construction_with_sync_client():
    """Test construction with TypeSafeClient (sync)."""
    from typesafe_sdk import TypeSafeClient

    client = TypeSafeClient(model="gpt-4o-mini", api_key="test-key")
    decision = BaseDecision(client=client)

    assert decision.client is client
    assert decision._is_async is False
    assert decision._legacy_model is None


def test_construction_with_client_and_model():
    """Test construction with client and model name."""
    from typesafe_sdk import AsyncTypeSafeClient

    client = AsyncTypeSafeClient(api_key="test-key")
    decision = BaseDecision(client=client, model="gpt-4o")

    assert decision.client is client
    assert decision.model_name == "gpt-4o"
    assert decision._is_async is True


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


def test_construction_from_di_model_name():
    """Test construction with model name from DI."""
    from kink import di

    di["decision_model"] = "gpt-4o-mini"

    try:
        # Should use legacy model path when only model name is in DI
        decision = BaseDecision()
        assert decision._legacy_model == "gpt-4o-mini"
    finally:
        if "decision_model" in di:
            del di["decision_model"]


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
async def test_invoke_simple(
    decision,
    sample_state,
):

    result = await decision.invoke(
        state=sample_state,
        decisions={
            "interrupt": "yes/no",
        },
    )

    assert "interrupt" in result

    assert result["interrupt"]["value"] == "ok"


@pytest.mark.asyncio
async def test_invoke_multiple(
    decision,
    sample_state,
):

    result = await decision.invoke(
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
async def test_state_passed_to_model(
    fake_model,
    sample_state,
):

    decision = BaseDecision(model=fake_model)

    await decision.invoke(
        state=sample_state,
        decisions={
            "interrupt": "yes/no",
        },
    )

    assert fake_model.last_state == sample_state


@pytest.mark.asyncio
async def test_decisions_passed_to_model(
    fake_model,
    sample_state,
):

    decision = BaseDecision(model=fake_model)

    await decision.invoke(
        state=sample_state,
        decisions={
            "interrupt": "yes/no",
            "risk": [],
        },
    )

    assert fake_model.last_decisions == {
        "interrupt": {"type": "noul"},
        "risk": {"type": "score"},
    }


# ============================================================================
# ASYNC ALIAS
# ============================================================================


@pytest.mark.asyncio
async def test_ainvoke(
    decision,
    sample_state,
):

    result = await decision.ainvoke(
        state=sample_state,
        decisions={"interrupt": "yes/no"},
    )

    assert "interrupt" in result


# ============================================================================
# MIXED DEFINITIONS
# ============================================================================


@pytest.mark.asyncio
async def test_mixed_syntax(
    decision,
    sample_state,
):

    result = await decision.invoke(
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
async def test_many_decisions(
    decision,
    sample_state,
):
    payload = {}

    for i in range(100):

        payload[f"decision_{i}"] = [
            "a",
            "b",
            "c",
        ]

    result = await decision.invoke(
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
