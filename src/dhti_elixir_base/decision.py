"""
decision.py

DHTI Decision Framework

Features
--------
✓ Inherits from BaseChain when available
✓ Multiple decisions per invocation
✓ Automatic type inference
✓ Dependency Injection support
✓ Jev/OpenJev compatible abstraction
✓ Rich and shorthand decision declarations
✓ Chain-like API

Inference Rules
---------------

Shorthand:

    "yes/no"      -> Noul
    []            -> Score
    ["a","b"]     -> Choice

Rich:

    {
        "type": "noul",
        "description": "..."
    }

    {
        "choices": [...]
    }

    {
        "type": "score",
        "description": "..."
    }

Examples
--------

decision = BaseDecision()

result = await decision.invoke(
    state=patient_state,
    decisions={
        "interrupt": "yes/no",

        "specialty": [
            "cardiology",
            "oncology",
            "primary_care"
        ],

        "risk": []
    }
)

Advanced:

result = await decision.invoke(
    state=patient_state,
    decisions={

        "interrupt": {
            "type": "noul",
            "description":
                "Should a CDS alert interrupt workflow?"
        },

        "specialty": {
            "choices": [
                "cardiology",
                "oncology",
                "primary_care"
            ],
            "description":
                "Best specialty based on patient state."
        },

        "risk": {
            "type": "score",
            "description":
                "Readmission risk score."
        }
    }
)
"""

from __future__ import annotations

from abc import ABC
from abc import abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any
from typing import Dict
from typing import List
from typing import Optional


# ============================================================================
# OPTIONAL DHTI IMPORTS
# ============================================================================

try:
    from dhti_elixir_base.chain import BaseChain
except Exception:

    class BaseChain:
        """
        Standalone fallback.
        """

        async def invoke(self, *args, **kwargs):
            raise NotImplementedError()


try:
    from dhti_elixir_base.mydi import get_di
except Exception:

    def get_di():
        """
        Standalone fallback.
        """
        return None


# ============================================================================
# DECISION TYPES
# ============================================================================

class DecisionType(str, Enum):
    NOUL = "noul"
    CHOICE = "choice"
    SCORE = "score"


# ============================================================================
# QUESTIONS
# ============================================================================

@dataclass
class DecisionQuestion:
    name: str
    decision_type: DecisionType
    description: Optional[str] = None


@dataclass
class NoulQuestion(DecisionQuestion):
    pass


@dataclass
class ScoreQuestion(DecisionQuestion):
    pass


@dataclass
class ChoiceQuestion(DecisionQuestion):
    choices: Optional[List[str]] = None


# ============================================================================
# RESULTS
# ============================================================================

@dataclass
class DecisionResult:
    name: str
    value: Any = None
    confidence: Optional[float] = None
    reasoning: Optional[str] = None
    raw_response: Optional[Any] = None


# ============================================================================
# MODEL CONTRACT
# ============================================================================

class BaseDecisionModel(ABC):
    """
    Provider abstraction.

    Implementations:

        JevDecisionModel
        OpenJevDecisionModel
        LocalDecisionModel
        MockDecisionModel
    """

    @abstractmethod
    async def evaluate(
        self,
        *,
        state: Dict[str, Any],
        questions: List[DecisionQuestion]
    ) -> Dict[str, DecisionResult]:
        pass


# ============================================================================
# BASE DECISION
# ============================================================================

class BaseDecision(BaseChain):
    """
    Chain-compatible decision runtime.

    Shorthand:

        {
            "interrupt": "yes/no",
            "risk": [],
            "route": [
                "cardiology",
                "oncology"
            ]
        }

    Rich:

        {
            "interrupt": {
                "type": "noul",
                "description": "..."
            },

            "risk": {
                "type": "score",
                "description": "..."
            },

            "route": {
                "choices": [
                    "cardiology",
                    "oncology"
                ],
                "description": "..."
            }
        }
    """

    BOOLEAN_MARKERS = {
        "yes/no",
        "yesno",
        "bool",
        "boolean",
        "binary",
        "true/false",
        "truefalse",
    }

    def __init__(
        self,
        model: Optional[BaseDecisionModel] = None,
        name: str = "decision",
        description: Optional[str] = None,
    ):
        super().__init__()

        self.name = name
        self.description = (
            description
            or "DHTI Decision Engine"
        )

        self.model = (
            model
            or self._resolve_model()
        )

        if self.model is None:
            raise ValueError(
                "No decision model supplied and "
                "no decision model found in DI."
            )

    # =====================================================================
    # DEPENDENCY INJECTION
    # =====================================================================

    def _resolve_model(
        self
    ) -> Optional[BaseDecisionModel]:

        di = get_di()

        if di is None:
            return None

        if hasattr(di, "decision_model"):

            try:
                model = di.decision_model()

                if model is not None:
                    return model

            except Exception:
                pass

        if hasattr(di, "get"):

            try:
                model = di.get(
                    "decision_model"
                )

                if model is not None:
                    return model

            except Exception:
                pass

        try:
            return di["decision_model"]

        except Exception:
            pass

        return None

    # =====================================================================
    # PUBLIC API
    # =====================================================================

    async def invoke(
        self,
        state: Dict[str, Any],
        decisions: Dict[str, Any],
        **kwargs,
    ) -> Dict[str, Dict[str, Any]]:

        questions = self._build_questions(
            decisions
        )

        results = await self.model.evaluate(
            state=state,
            questions=questions,
        )

        return self._normalize_results(
            results
        )

    async def ainvoke(
        self,
        state: Dict[str, Any],
        decisions: Dict[str, Any],
        **kwargs,
    ):
        return await self.invoke(
            state=state,
            decisions=decisions,
            **kwargs,
        )

    # =====================================================================
    # QUESTION BUILDING
    # =====================================================================

    def _build_questions(
        self,
        decisions: Dict[str, Any]
    ) -> List[DecisionQuestion]:

        questions = []

        for name, definition in decisions.items():

            questions.append(
                self._build_question(
                    name=name,
                    definition=definition,
                )
            )

        return questions

    def _build_question(
        self,
        *,
        name: str,
        definition: Any,
    ) -> DecisionQuestion:

        question_type = self._infer_type(
            definition
        )

        description = self._extract_description(
            definition
        )

        if question_type == DecisionType.NOUL:

            return NoulQuestion(
                name=name,
                decision_type=question_type,
                description=description,
            )

        if question_type == DecisionType.SCORE:

            return ScoreQuestion(
                name=name,
                decision_type=question_type,
                description=description,
            )

        if question_type == DecisionType.CHOICE:

            return ChoiceQuestion(
                name=name,
                decision_type=question_type,
                description=description,
                choices=(
                    self._extract_choices(
                        definition
                    )
                ),
            )

        raise ValueError(
            f"Unsupported decision type: "
            f"{question_type}"
        )

    # =====================================================================
    # INFERENCE
    # =====================================================================

    def _infer_type(
        self,
        definition: Any,
    ) -> DecisionType:

        #
        # SHORTHAND BOOLEAN
        #

        if isinstance(definition, str):

            if (
                definition.lower().strip()
                in self.BOOLEAN_MARKERS
            ):
                return DecisionType.NOUL

        #
        # SHORTHAND LIST
        #

        if isinstance(definition, list):

            if len(definition) == 0:
                return DecisionType.SCORE

            return DecisionType.CHOICE

        #
        # RICH OBJECT
        #

        if isinstance(definition, dict):

            explicit_type = definition.get(
                "type"
            )

            if explicit_type:

                explicit_type = (
                    explicit_type
                    .lower()
                    .strip()
                )

                if explicit_type == "noul":
                    return DecisionType.NOUL

                if explicit_type == "score":
                    return DecisionType.SCORE

                if explicit_type == "choice":
                    return DecisionType.CHOICE

            choices = definition.get(
                "choices"
            )

            if choices is not None:
                return DecisionType.CHOICE

        raise ValueError(
            f"Unable to infer decision type "
            f"from {repr(definition)}"
        )

    # =====================================================================
    # EXTRACTION HELPERS
    # =====================================================================

    def _extract_description(
        self,
        definition: Any
    ) -> Optional[str]:

        if not isinstance(
            definition,
            dict
        ):
            return None

        return definition.get(
            "description"
        )

    def _extract_choices(
        self,
        definition: Any
    ) -> List[str]:

        if isinstance(
            definition,
            list
        ):
            return list(definition)

        if isinstance(
            definition,
            dict
        ):
            return list(
                definition.get(
                    "choices",
                    []
                )
            )

        return []

    # =====================================================================
    # OUTPUT NORMALIZATION
    # =====================================================================

    def _normalize_results(
        self,
        results: Dict[str, DecisionResult]
    ) -> Dict[str, Dict[str, Any]]:

        output = {}

        for (
            name,
            result
        ) in results.items():

            output[name] = {
                "value": result.value,
                "confidence": result.confidence,
                "reasoning": result.reasoning,
            }

        return output


# ============================================================================
# JEV DECISION MODEL
# ============================================================================

class JevDecisionModel(BaseDecisionModel):
    """
    Jev SDK adapter.

    Replace evaluate()
    with actual SDK implementation.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
    ):
        self.api_key = api_key

    async def evaluate(
        self,
        *,
        state: Dict[str, Any],
        questions: List[DecisionQuestion],
    ) -> Dict[str, DecisionResult]:

        sdk_questions = [
            self._to_sdk(q)
            for q in questions
        ]

        #
        # Example:
        #
        # response = await client.evaluate(
        #     state=state,
        #     questions=sdk_questions
        # )
        #

        response = {}

        return self._from_sdk(
            response
        )

    def _to_sdk(
        self,
        question: DecisionQuestion
    ) -> Dict[str, Any]:

        payload = {
            "name": question.name,
            "description":
                question.description,
        }

        if isinstance(
            question,
            NoulQuestion
        ):
            payload["type"] = "noul"

        elif isinstance(
            question,
            ScoreQuestion
        ):
            payload["type"] = "score"

        elif isinstance(
            question,
            ChoiceQuestion
        ):
            payload["type"] = "choice"
            payload["choices"] = (
                question.choices
            )

        else:
            raise TypeError(
                f"Unsupported question "
                f"{type(question)}"
            )

        return payload

    def _from_sdk(
        self,
        response: Dict[str, Any]
    ) -> Dict[str, DecisionResult]:

        results = {}

        for (
            name,
            payload
        ) in response.items():

            results[name] = (
                DecisionResult(
                    name=name,
                    value=payload.get(
                        "value"
                    ),
                    confidence=payload.get(
                        "confidence"
                    ),
                    reasoning=payload.get(
                        "reasoning"
                    ),
                    raw_response=payload,
                )
            )

        return results


# ============================================================================
# MOCK MODEL
# ============================================================================

class MockDecisionModel(
    BaseDecisionModel
):
    async def evaluate(
        self,
        *,
        state: Dict[str, Any],
        questions: List[DecisionQuestion],
    ) -> Dict[str, DecisionResult]:

        results = {}

        for question in questions:

            if (
                question.decision_type
                == DecisionType.NOUL
            ):

                results[
                    question.name
                ] = DecisionResult(
                    name=question.name,
                    value=True,
                    confidence=0.99,
                    reasoning="Mock boolean"
                )

            elif (
                question.decision_type
                == DecisionType.SCORE
            ):

                results[
                    question.name
                ] = DecisionResult(
                    name=question.name,
                    value=8.5,
                    confidence=0.95,
                    reasoning="Mock score"
                )

            elif (
                question.decision_type
                == DecisionType.CHOICE
            ):
ult(
                    name=question.name,
                    value=question.choices[0],
                    confidence=0.93,
                    reasoning="Mock choice"
                )

        return results


# ============================================================================
# EXAMPLE
# ============================================================================

if __name__ == "__main__":

    import asyncio

    async def demo():

        decision = BaseDecision(
            model=MockDecisionModel()
        )

        result = await decision.invoke(
            state={
                "age": 72,
                "chief_complaint":
                    "Chest pain",
            },
            decisions={

                "interrupt": {
                    "type": "noul",
                    "description":
                        "Should workflow be interrupted?"
                },

                "specialty": {
                    "choices": [
                        "cardiology",
                        "oncology",
                        "primary_care"
                    ],
                    "description":
                        "Best specialty for consult."
                },

                "risk": {
                    "type": "score",
                    "description":
                        "Risk severity score."
                },

                "legacy_route": [
                    "cardiology",
                    "oncology"
                ],

                "legacy_alert":
                    "yes/no",

                "legacy_score":
                    []
            }
        )

        print(result)

    asyncio.run(demo())