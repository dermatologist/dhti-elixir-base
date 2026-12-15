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

    # Option 1: Direct client injection (recommended)
    from typesafe_sdk import AsyncTypeSafeClient

    client = AsyncTypeSafeClient(model="gpt-4o", api_key="...")
    decision = BaseDecision(client=client)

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

    # Option 2: Dependency injection
    from kink import di

    di["decision_client"] = AsyncTypeSafeClient(model="gpt-4o", api_key="...")
    decision = BaseDecision()  # Client comes from DI

    # Option 3: Legacy BaseDecisionModel (deprecated)
    decision = BaseDecision(model=my_model)  # Will show deprecation warning
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, Optional, Union

from typesafe_sdk import AsyncTypeSafeClient, Choice, Noul, Score, TypeSafeClient

# Type alias for client flexibility
ClientType = Union[TypeSafeClient, AsyncTypeSafeClient]

try:
    from dhti_elixir_base.chain import BaseChain
except Exception:

    class BaseChain:
        async def invoke(self, *args, **kwargs):
            raise NotImplementedError()


try:
    from dhti_elixir_base.mydi import get_di
except Exception:

    def get_di(mydi=None, default=None):
        return default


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
        client: Optional[ClientType] = None,
        model: Optional[Union[BaseDecisionModel, str]] = None,
    ):
        """
        Initialize BaseDecision.

        Args:
            client: TypeSafeClient or AsyncTypeSafeClient instance.
                   If not provided, will use get_di("decision_client").
            model: Either a BaseDecisionModel instance (deprecated) or model name string.
                   If client is provided, this is passed to system_one().
                   If not provided, will use get_di("decision_model").
        """
        super().__init__()

        # Priority 1: Direct client injection
        # Priority 2: DI client
        # Priority 3: Legacy BaseDecisionModel
        if client is not None:
            self.client = client
            self.model_name = model if isinstance(model, str) else None
            self._is_async = isinstance(self.client, AsyncTypeSafeClient)
            self._legacy_model = None
        elif isinstance(model, BaseDecisionModel):
            # Legacy support for BaseDecisionModel
            import warnings

            warnings.warn(
                "BaseDecisionModel is deprecated. Use client parameter instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            self._legacy_model = model
            self.client = None
            self.model_name = None
            self._is_async = True
        else:
            # Try DI
            self.client = get_di("decision_client")
            self.model_name = (
                model if isinstance(model, str) else get_di("decision_model")
            )
            self._legacy_model = None

            if self.client is not None:
                self._is_async = isinstance(self.client, AsyncTypeSafeClient)
            else:
                # Fallback to legacy model from DI
                self._legacy_model = get_di("decision_model")
                self._is_async = True

        # Validate
        if self.client is None and self._legacy_model is None:
            raise ValueError(
                "No decision client or model supplied and none available from DI. "
                "Provide either client=AsyncTypeSafeClient(...) or configure DI with "
                "decision_client or decision_model."
            )

    @property
    def model(self) -> Optional[BaseDecisionModel]:
        """Backward compatibility property for legacy BaseDecisionModel."""
        return self._legacy_model

    @model.setter
    def model(self, value: Optional[BaseDecisionModel]):
        """Backward compatibility setter for legacy BaseDecisionModel."""
        self._legacy_model = value

    async def invoke(
        self,
        state: Dict[str, Any],
        decisions: Dict[str, Any],
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Invoke the decision engine.

        Args:
            state: Context/state information for the decision.
            decisions: Dictionary of decision definitions.
            **kwargs: Additional arguments passed to system_one().

        Returns:
            Dictionary of decision results.
        """
        # Normalize decisions
        normalized = {
            name: self._normalize_definition(definition)
            for name, definition in decisions.items()
        }

        # Legacy model path
        if self._legacy_model is not None:
            return await self._legacy_model.evaluate(
                state=state,
                decisions=normalized,
            )

        # New direct client path
        questions = {
            name: self._build_question(definition)
            for name, definition in normalized.items()
        }

        # Call client based on type
        if self._is_async:
            response = await self.client.system_one(
                state=state,
                questions=questions,
                model=self.model_name,
                **kwargs,
            )
        else:
            # Sync client: run in executor
            import asyncio

            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.system_one(
                    state=state,
                    questions=questions,
                    model=self.model_name,
                    **kwargs,
                ),
            )

        return self._normalize_response(response)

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
        """Normalize a decision definition to standard format."""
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

    def _build_question(
        self,
        definition: Any,
    ):
        """
        Build a TypeSafe question from a normalized definition.

        Args:
            definition: Normalized decision definition.

        Returns:
            TypeSafe question object (Noul, Choice, or Score).
        """
        # Handle string (should be normalized to dict by now, but handle edge case)
        if isinstance(definition, str):
            return Noul(instructions="")

        # Handle dict
        if isinstance(definition, dict):
            description = definition.get("description", "")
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

        raise ValueError(f"Unsupported decision definition: {definition}")

    def _normalize_response(
        self,
        response,
    ) -> Dict[str, Any]:
        """
        Normalize TypeSafe response to standard format.

        Args:
            response: TypeSafe SystemOneResponse object.

        Returns:
            Dictionary of decision results with value, confidence, and type.
        """
        results = {}

        # NOULS
        for name, answer in getattr(response, "nouls", {}).items():
            results[name] = {
                "value": answer.noul,
                "confidence": getattr(answer, "confidence", None),
                "type": "noul",
            }

        # CHOICES
        for name, answer in getattr(response, "choices", {}).items():
            results[name] = {
                "value": answer.choice,
                "confidence": getattr(answer, "confidence", None),
                "type": "choice",
            }

        # SCORES
        for name, answer in getattr(response, "scores", {}).items():
            results[name] = {
                "value": answer.score,
                "confidence": getattr(answer, "confidence", None),
                "type": "score",
            }

        return results
