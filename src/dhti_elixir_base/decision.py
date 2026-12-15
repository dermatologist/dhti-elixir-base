"""
decision.py

DHTI Decision Framework

Built on the official TypeSafe SDK.

Install with: pip install "dhti-elixir-base[decision]"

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

    # Option 1: Async client with ainvoke() (recommended)
    from typesafe_sdk import AsyncTypeSafeClient
    from dhti_elixir_base.decision import BaseDecision
    import asyncio

    async def main():
        client = AsyncTypeSafeClient(model="gpt-4o", api_key="...")
        decision = BaseDecision(client=client)

        result = await decision.ainvoke(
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

    asyncio.run(main())

    # Option 2: Sync client with invoke()
    from typesafe_sdk import TypeSafeClient
    from dhti_elixir_base.decision import BaseDecision

    client = TypeSafeClient(model="gpt-4o", api_key="...")
    decision = BaseDecision(client=client)

    result = decision.invoke(
        state=state,
        decisions={
            "interrupt": "yes/no",
            "risk": [],
            "specialty": ["cardiology", "oncology"]
        }
    )

    # Option 3: Dependency injection
    from kink import di

    di["decision_client"] = AsyncTypeSafeClient(model="gpt-4o", api_key="...")
    decision = BaseDecision()  # Client comes from DI
    # Use await decision.ainvoke(...) for async client
    # Use decision.invoke(...) for sync client
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, Optional, Union

try:
    from typesafe_sdk import AsyncTypeSafeClient, Choice, Noul, Score, TypeSafeClient
except ModuleNotFoundError:
    # Provide a clear error when the decision extra is not installed
    raise ModuleNotFoundError(
        "The decision module requires the 'decision' extra. "
        "Install it with: pip install 'dhti-elixir-base[decision]'"
    ) from None

# Type alias for client flexibility
ClientType = Union[TypeSafeClient, AsyncTypeSafeClient]

try:
    from .chain import BaseChain
except Exception:

    class BaseChain:
        async def invoke(self, *args, **kwargs):
            raise NotImplementedError()


try:
    from .mydi import get_di
except Exception:

    def get_di(mydi=None, default=None):
        return default


class DecisionType(str, Enum):
    NOUL = "noul"
    CHOICE = "choice"
    SCORE = "score"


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
    ):
        """
        Initialize BaseDecision.

        Args:
            client: TypeSafeClient or AsyncTypeSafeClient instance.
                   If not provided, will use get_di("decision_client").
        """
        super().__init__()

        # Get client from parameter or DI
        self.client = client or get_di("decision_client")
        self._is_async = isinstance(self.client, AsyncTypeSafeClient)

        # Validate
        if self.client is None:
            raise ValueError(
                "No decision client provided. "
                "Provide client=AsyncTypeSafeClient(...) or configure DI with decision_client."
            )

    def invoke(
        self,
        state: Dict[str, Any],
        decisions: Dict[str, Any],
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Synchronously invoke the decision engine.

        Requires a sync TypeSafeClient. For async clients, use ainvoke().

        Args:
            state: Context/state information for the decision.
            decisions: Dictionary of decision definitions.
            **kwargs: Additional arguments passed to system_one().

        Returns:
            Dictionary of decision results.

        Raises:
            ValueError: If an async client is provided.
        """
        if self._is_async:
            raise ValueError(
                "Cannot use sync invoke() with async client. "
                "Use ainvoke() with async clients or provide a sync TypeSafeClient."
            )

        # Normalize decisions
        normalized = {
            name: self._normalize_definition(definition)
            for name, definition in decisions.items()
        }

        # Build questions
        questions = {
            name: self._build_question(definition)
            for name, definition in normalized.items()
        }

        # Call sync client directly
        response = self.client.system_one(
            state=state,
            questions=questions,
            **kwargs,
        )

        return self._normalize_response(response)

    async def ainvoke(
        self,
        state: Dict[str, Any],
        decisions: Dict[str, Any],
        **kwargs,
    ) -> Dict[str, Any]:
        """
        Asynchronously invoke the decision engine.

        Requires an async AsyncTypeSafeClient. For sync clients, use invoke().

        Args:
            state: Context/state information for the decision.
            decisions: Dictionary of decision definitions.
            **kwargs: Additional arguments passed to system_one().

        Returns:
            Dictionary of decision results.

        Raises:
            ValueError: If a sync client is provided.
        """
        if not self._is_async:
            raise ValueError(
                "Cannot use async ainvoke() with sync client. "
                "Use invoke() with sync clients or provide an async AsyncTypeSafeClient."
            )

        # Normalize decisions
        normalized = {
            name: self._normalize_definition(definition)
            for name, definition in decisions.items()
        }

        # Build questions
        questions = {
            name: self._build_question(definition)
            for name, definition in normalized.items()
        }

        # Call async client
        response = await self.client.system_one(
            state=state,
            questions=questions,
            **kwargs,
        )

        return self._normalize_response(response)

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
                # Use a default criterion if none provided
                criteria = definition.get("criteria", ["default"])
                return Score(
                    instructions=description,
                    criteria=criteria,
                )

            if explicit_type == "noul":
                # Provide default instructions if none given
                return Noul(instructions=description or "Answer yes or no")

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
