import logging

import pytest

from decision import (
    BaseDecision,
    BaseDecisionModel,
    ChoiceQuestion,
    DecisionResult,
    DecisionType,
    JevDecisionModel,
    MockDecisionModel,
    NoulQuestion,
    ScoreQuestion,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture(scope="session")
def sample_state():
    return {
        "patient": {
            "id": "123",
            "age": 72,
            "chief_complaint": "Chest pain",
        }
    }


@pytest.fixture(scope="session")
def mock_model():
    return MockDecisionModel()


@pytest.fixture(scope="session")
def decision(mock_model):
    return BaseDecision(model=mock_model)


# ============================================================================
# MODEL TESTS
# ============================================================================


def test_mock_model_inherits_base_model():
    assert issubclass(
        MockDecisionModel,
        BaseDecisionModel,
    )


def test_jev_model_inherits_base_model():
    assert issubclass(
        JevDecisionModel,
        BaseDecisionModel,
    )


# ============================================================================
# CONSTRUCTION TESTS
# ============================================================================


def test_decision_requires_model():

    with pytest.raises(ValueError):
        BaseDecision(model=None)


def test_decision_name_defaults(mock_model):

    decision = BaseDecision(model=mock_model)

    assert decision.name == "decision"


def test_decision_description_defaults(
    mock_model,
):
    decision = BaseDecision(model=mock_model)

    assert decision.description == "DHTI Decision Engine"


# ============================================================================
# TYPE INFERENCE - SHORTHAND
# ============================================================================


def test_infer_noul(decision):

    dtype = decision._infer_type("yes/no")

    assert dtype == DecisionType.NOUL


@pytest.mark.parametrize(
    "value",
    [
        "yes/no",
        "YES/NO",
        " bool ",
        "boolean",
        "binary",
        "true/false",
    ],
)
def test_boolean_variants(
    decision,
    value,
):
    dtype = decision._infer_type(value)

    assert dtype == DecisionType.NOUL


def test_infer_score(decision):

    dtype = decision._infer_type([])

    assert dtype == DecisionType.SCORE


def test_infer_choice(decision):

    dtype = decision._infer_type(
        [
            "cardiology",
            "oncology",
        ]
    )

    assert dtype == (DecisionType.CHOICE)


def test_infer_unknown_type(
    decision,
):
    with pytest.raises(ValueError):
        decision._infer_type(123)


# ============================================================================
# TYPE INFERENCE - RICH OBJECT
# ============================================================================


def test_rich_noul_type(
    decision,
):
    dtype = decision._infer_type({"type": "noul"})

    assert dtype == DecisionType.NOUL


def test_rich_score_type(
    decision,
):
    dtype = decision._infer_type({"type": "score"})

    assert dtype == DecisionType.SCORE


def test_rich_choice_type(
    decision,
):
    dtype = decision._infer_type({"type": "choice"})

    assert dtype == DecisionType.CHOICE


def test_choices_imply_choice(
    decision,
):
    dtype = decision._infer_type(
        {
            "choices": [
                "a",
                "b",
            ]
        }
    )

    assert dtype == DecisionType.CHOICE


# ============================================================================
# DESCRIPTION EXTRACTION
# ============================================================================


def test_extract_description_from_object(
    decision,
):
    description = decision._extract_description({"description": "Example"})

    assert description == "Example"


def test_extract_description_from_list(
    decision,
):
    description = decision._extract_description(["a", "b"])

    assert description is None


# ============================================================================
# CHOICE EXTRACTION
# ============================================================================


def test_extract_choices_from_list(
    decision,
):
    choices = decision._extract_choices(["a", "b"])

    assert choices == [
        "a",
        "b",
    ]


def test_extract_choices_from_object(
    decision,
):
    choices = decision._extract_choices(
        {
            "choices": [
                "x",
                "y",
            ]
        }
    )

    assert choices == [
        "x",
        "y",
    ]


def test_extract_choices_empty(
    decision,
):
    choices = decision._extract_choices({})

    assert choices == []


# ============================================================================
# QUESTION BUILDING
# ============================================================================


def test_build_noul_question(
    decision,
):
    question = decision._build_question(
        name="interrupt",
        definition="yes/no",
    )

    assert isinstance(
        question,
        NoulQuestion,
    )

    assert question.name == "interrupt"


def test_build_score_question(
    decision,
):
    question = decision._build_question(
        name="risk",
        definition=[],
    )

    assert isinstance(
        question,
        ScoreQuestion,
    )


def test_build_choice_question(
    decision,
):
    question = decision._build_question(
        name="route",
        definition=[
            "cardiology",
            "oncology",
        ],
    )

    assert isinstance(
        question,
        ChoiceQuestion,
    )

    assert question.choices == [
        "cardiology",
        "oncology",
    ]


def test_build_rich_choice_question(
    decision,
):
    question = decision._build_question(
        name="route",
        definition={
            "choices": [
                "a",
                "b",
            ],
            "description": "desc",
        },
    )

    assert isinstance(
        question,
        ChoiceQuestion,
    )

    assert question.description == "desc"

    assert question.choices == [
        "a",
        "b",
    ]


# ============================================================================
# QUESTION COLLECTION
# ============================================================================


def test_build_multiple_questions(
    decision,
):
    questions = decision._build_questions(
        {
            "interrupt": "yes/no",
            "risk": [],
            "route": [
                "a",
                "b",
            ],
        }
    )

    assert len(questions) == 3

    assert isinstance(
        questions[0],
        NoulQuestion,
    )
    assert isinstance(
        questions[1],
        ScoreQuestion,
    )
    assert isinstance(
        questions[2],
        ChoiceQuestion,
    )


# ============================================================================
# MOCK MODEL EXECUTION
# ============================================================================


@pytest.mark.asyncio
async def test_mock_model_noul(
    sample_state,
):
    model = MockDecisionModel()

    result = await model.evaluate(
        state=sample_state,
        questions=[
            NoulQuestion(
                name="interrupt",
                decision_type=DecisionType.NOUL,
            )
        ],
    )

    assert result["interrupt"].value is True


@pytest.mark.asyncio
async def test_mock_model_score(
    sample_state,
):
    model = MockDecisionModel()

    result = await model.evaluate(
        state=sample_state,
        questions=[
            ScoreQuestion(
                name="risk",
                decision_type=DecisionType.SCORE,
            )
        ],
    )

    assert result["risk"].value == 8.5


@pytest.mark.asyncio
async def test_mock_model_choice(
    sample_state,
):
    model = MockDecisionModel()

    result = await model.evaluate(
        state=sample_state,
        questions=[
            ChoiceQuestion(
                name="route",
                decision_type=DecisionType.CHOICE,
                choices=[
                    "cardiology",
                    "oncology",
                ],
            )
        ],
    )

    assert result["route"].value == "cardiology"


# ============================================================================
# END-TO-END SHORTHAND
# ============================================================================


@pytest.mark.asyncio
async def test_invoke_shorthand(
    decision,
    sample_state,
):
    result = await decision.invoke(
        state=sample_state,
        decisions={
            "interrupt": "yes/no",
            "risk": [],
            "route": [
                "cardiology",
                "oncology",
            ],
        },
    )

    assert result["interrupt"]["value"] is True

    assert result["risk"]["value"] == 8.5

    assert result["route"]["value"] == "cardiology"


# ============================================================================
# END-TO-END RICH DEFINITIONS
# ============================================================================


@pytest.mark.asyncio
async def test_invoke_rich(
    decision,
    sample_state,
):
    result = await decision.invoke(
        state=sample_state,
        decisions={
            "interrupt": {
                "type": "noul",
                "description": "alert",
            },
            "risk": {
                "type": "score",
                "description": "risk",
            },
            "route": {
                "choices": [
                    "cardiology",
                    "oncology",
                ],
                "description": "route",
            },
        },
    )

    assert result["interrupt"]["value"] is True

    assert result["risk"]["value"] == 8.5

    assert result["route"]["value"] == "cardiology"


# ============================================================================
# OUTPUT NORMALIZATION
# ============================================================================


def test_normalize_results(
    decision,
):
    normalized = decision._normalize_results(
        {
            "test": DecisionResult(
                name="test",
                value=True,
                confidence=0.99,
                reasoning="ok",
            )
        }
    )

    assert normalized == {
        "test": {
            "value": True,
            "confidence": 0.99,
            "reasoning": "ok",
        }
    }


# ============================================================================
# REGRESSION TESTS
# ============================================================================


@pytest.mark.asyncio
async def test_mixed_rich_and_shorthand(
    decision,
    sample_state,
):
    result = await decision.invoke(
        state=sample_state,
        decisions={
            "interrupt": "yes/no",
            "route": {
                "choices": [
                    "cardiology",
                    "oncology",
                ]
            },
            "risk": {"type": "score"},
        },
    )

    assert set(result.keys()) == {
        "interrupt",
        "route",
        "risk",
    }


@pytest.mark.asyncio
async def test_large_decision_set(
    decision,
    sample_state,
):
    decisions = {}

    for i in range(50):

        decisions[f"choice_{i}"] = [
            "a",
            "b",
            "c",
        ]

    result = await decision.invoke(
        state=sample_state,
        decisions=decisions,
    )

    assert len(result) == 50


def test_choice_question_preserves_order(
    decision,
):
    question = decision._build_question(
        name="route",
        definition=[
            "first",
            "second",
            "third",
        ],
    )

    assert question.choices == [
        "first",
        "second",
        "third",
    ]


def test_result_dataclass_defaults():
    result = DecisionResult(name="test")

    assert result.value is None
    assert result.confidence is None
    assert result.reasoning is None


logger.info("Decision framework test suite loaded.")
