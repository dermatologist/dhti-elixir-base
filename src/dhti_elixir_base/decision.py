"""
decision.py

DHTI Decision Framework

Built on the official TypeSafe SDK.

Supported shorthand:

    "yes/no"      -> Noul
    []            -> Score
    ["a", "b"]    -> Choice

Supported rich definitions:

    {
        "type": "noul",
        "description": "..."
    }

    {
        "type": "score",
        "description": "..."
    }

    {
        "choices": [...],
        "description": "..."
    }

Usage:

    decision = BaseDecision()

    result = await decision.invoke(
        state=state,
        decisions={
            "interrupt": "yes/no",
            "risk": [],
            "specialty": [
                "cardiology",
                "oncology"
            ]
        }
    )
"""

from __future__ import annotations

from abc import ABC
from abc import abstractmethod
from enum import Enum
from typing import Any
from typing import Dict
from typing import Optional

from typesafe_sdk import AsyncTypeSafeClient
from typesafe_sdk import Choice
from typesafe_sdk import Noul
from typesafe_sdk import Score

try:
    from dhti_elixir_base.chain import BaseChain
except Exception:

    class BaseChain:
        async def invoke(self, *args, **kwargs):
            raise NotImplementedError()


try:
    from dhti_elixir_base.mydi import get_di
except Exception:

    def get_di():
        return None


class DecisionType(str, Enum):
    NOUL = "noul"
    CHOICE = "choice"
    SCORE = "score"


class BaseDecisionModel(ABC):

    @abstractmethod
    async def evaluate(
        self,
        *,
        state: Dict[str, Any],
        decisions: Dict[str, Any],
    ) -> Dict[str, Any]:
        pass


class TypeSafeDecisionModel(BaseDecisionModel):
    """
    Official TypeSafe SDK implementation.

    Uses AsyncTypeSafeClient and System One.
    """

    def __init__(
        self,
        client: Optional[AsyncTypeSafeClient] = None,
        model: Optional[str] = None,
    ):
        self.client = client
        self.model = model

    async def evaluate(
        self,
        *,
        state: Dict[str, Any],
        decisions: Dict[str, Any],
    ) -> Dict[str, Any]:

        questions = {}

        for (
            name,
            definition,
        ) in decisions.items():

            questions[name] = self._build_question(definition)

        if self.client:

            response = await self.client.system_one(
                state=state,
                questions=questions,
            )

        else:

            async with AsyncTypeSafeClient(model=self.model) as client:

                response = await client.system_one(
                    state=state,
                    questions=questions,
                )

        return self._normalize_response(response)

    def _build_question(
        self,
        definition: Any,
    ):

        #
        # yes/no
        #

        if isinstance(
            definition,
            str,
        ):
            return Noul(instructions="")

        #
        # []
        # ["a","b"]
        #

        if isinstance(
            definition,
            list,
        ):

            if len(definition) == 0:

                return Score(
                    instructions="",
                    criteria=[],
                )

            return Choice(
                instructions="",
                criteria={choice: None for choice in definition},
            )

        #
        # rich object
        #

        if isinstance(
            definition,
            dict,
        ):

            description = definition.get(
                "description",
                "",
            )

            choices = definition.get("choices")

            explicit_type = definition.get("type")

            if choices is not None:

                return Choice(
                    instructions=description,
                    criteria={c: None for c in choices},
                )

            if explicit_type == "score":

                return Score(
                    instructions=description,
                    criteria=[],
                )

            if explicit_type == "noul":

                return Noul(instructions=description)

            if explicit_type == "choice":

                return Choice(
                    instructions=description,
                    criteria={},
                )

        raise ValueError(f"Unsupported decision " f"definition: " f"{definition}")

    def _normalize_response(
        self,
        response,
    ) -> Dict[str, Any]:

        results = {}

        #
        # NOULS
        #

        for (
            name,
            answer,
        ) in getattr(
            response,
            "nouls",
            {},
        ).items():

            results[name] = {
                "value": answer.noul,
                "confidence": getattr(
                    answer,
                    "confidence",
                    None,
                ),
                "type": "noul",
            }

        #
        # CHOICES
        #

        for (
            name,
            answer,
        ) in getattr(
            response,
            "choices",
            {},
        ).items():

            results[name] = {
                "value": answer.choice,
                "confidence": getattr(
                    answer,
                    "confidence",
                    None,
                ),
                "type": "choice",
            }

        #
        # SCORES
        #

        for (
            name,
            answer,
        ) in getattr(
            response,
            "scores",
            {},
        ).items():

            results[name] = {
                "value": answer.score,
                "confidence": getattr(
                    answer,
                    "confidence",
                    None,
                ),
                "type": "score",
            }

        return results


class BaseDecision(BaseChain):
    """
    Decision runtime.

    Mirrors chain-style invocation.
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
    ):
        super().__init__()

        self.model = model or self._resolve_model()

        if self.model is None:

            raise ValueError(
                "No decision model " "supplied and none " "available from DI."
            )

    def _resolve_model(
        self,
    ) -> Optional[BaseDecisionModel]:

        di = get_di()

        if di is None:
            return None

        if hasattr(
            di,
            "decision_model",
        ):
            try:
                model = di.decision_model()
                if model:
                    return model
            except Exception:
                pass

        if hasattr(di, "get"):
            try:
                model = di.get("decision_model")
                if model:
                    return model
            except Exception:
                pass

        try:
            return di["decision_model"]
        except Exception:
            return None

    async def invoke(
        self,
        state: Dict[str, Any],
        decisions: Dict[str, Any],
        **kwargs,
    ) -> Dict[str, Any]:

        normalized = {}

        for (
            name,
            definition,
        ) in decisions.items():

            normalized[name] = self._normalize_definition(definition)

        return await self.model.evaluate(
            state=state,
            decisions=normalized,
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

    def _normalize_definition(
        self,
        definition: Any,
    ) -> Any:

        if (
            isinstance(
                definition,
                str,
            )
            and definition.lower().strip() in self.BOOLEAN_MARKERS
        ):
            return {"type": "noul"}

        if isinstance(
            definition,
            list,
        ):

            if len(definition) == 0:
                return {"type": "score"}

            return {"choices": definition}

        return definition
