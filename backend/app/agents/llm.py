import asyncio
from dataclasses import dataclass, field
import json
import logging
from typing import Any, Dict, List, Optional, Protocol

from pydantic import BaseModel, Field

from app.agents.prompts.system_prompts import (
    EXECUTIVE_ROUTER_SYSTEM_PROMPT,
    wrap_untrusted_block,
)
from app.config.settings import get_settings

logger = logging.getLogger(__name__)


@dataclass
class LLMCallUsage:
    provider: str
    model_name: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class LLMTextResult:
    text: str
    usage: LLMCallUsage
    used_fallback: bool = False
    error: Optional[str] = None


@dataclass
class LLMRouterResult:
    agents: List[str]
    reasoning: str
    usage: Optional[LLMCallUsage] = None
    used_fallback: bool = False
    error: Optional[str] = None


class RouterSchema(BaseModel):
    agents: List[str] = Field(default_factory=list)
    reasoning: str = ""


class LLMAdapter(Protocol):
    """Provider-agnostic interface for routing and synthesis."""

    def is_configured(self) -> bool: ...

    async def route_intent(
        self,
        *,
        user_message: str,
        permitted_agents: List[str],
        conversation_history: List[Dict[str, str]],
    ) -> LLMRouterResult: ...

    async def synthesize(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMTextResult: ...


def heuristic_route_agents(
    user_message: str, permitted_agents: List[str]
) -> List[str]:
    """Deterministic keyword router used when LLM is unavailable or unconfigured."""
    msg = user_message.lower()
    selected: List[str] = []

    # Workflow A: Low-stock purchasing / reorder PO
    if any(
        kw in msg
        for kw in ("reorder", "purchase order", "draft po", "replenish", "supplier")
    ):
        for candidate in ("inventory_agent", "sales_agent", "supplier_agent"):
            if candidate in permitted_agents:
                selected.append(candidate)

    # Workflow D: Profit decline analysis
    elif any(
        kw in msg
        for kw in ("profit drop", "profit decline", "why did my profit", "margin")
    ):
        for candidate in (
            "finance_agent",
            "sales_agent",
            "inventory_agent",
            "bi_agent",
        ):
            if candidate in permitted_agents:
                selected.append(candidate)

    # Workflow C: Customer retention
    elif any(
        kw in msg
        for kw in ("retention", "inactive customer", "win-back", "campaign", "offer")
    ):
        for candidate in ("customer_agent", "marketing_agent"):
            if candidate in permitted_agents:
                selected.append(candidate)

    # Workflow B: Daily financial report
    elif any(
        kw in msg
        for kw in ("daily report", "daily financial", "financial brief")
    ):
        for candidate in ("sales_agent", "finance_agent", "bi_agent"):
            if candidate in permitted_agents:
                selected.append(candidate)

    if selected:
        return list(dict.fromkeys(selected))

    if "inventory_agent" in permitted_agents and any(
        kw in msg
        for kw in (
            "stock",
            "inventory",
            "low",
            "sku",
            "product",
            "warehouse",
            "movement",
            "shortage",
            "expir",
            "discount",
            "clearance",
            "clear",
            "batch",
            "spoil",
            "shelf",
        )
    ):
        selected.append("inventory_agent")

    if "finance_agent" in permitted_agents and any(
        kw in msg
        for kw in (
            "finance",
            "profit",
            "loss",
            "p&l",
            "expense",
            "gst",
            "tax",
            "cgst",
            "sgst",
            "igst",
            "receivable",
            "unpaid",
            "overdue",
            "invoice",
            "ledger",
            "due",
        )
    ):
        selected.append("finance_agent")

    if "sales_agent" in permitted_agents and any(
        kw in msg
        for kw in (
            "sale",
            "sales",
            "selling",
            "top",
            "revenue",
            "pos",
            "today",
            "week",
            "month",
            "trend",
            "best",
        )
    ):
        selected.append("sales_agent")

    if "customer_agent" in permitted_agents and any(
        kw in msg for kw in ("customer", "inactive", "buyer")
    ):
        selected.append("customer_agent")

    if "bi_agent" in permitted_agents and any(
        kw in msg for kw in ("compare", "benchmark", "driver", "analysis")
    ):
        selected.append("bi_agent")

    if not selected:
        for candidate in ("sales_agent", "inventory_agent", "finance_agent"):
            if candidate in permitted_agents:
                selected.append(candidate)
                break

    return list(dict.fromkeys(selected))


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_FALLBACK_CHAIN = (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
)


def _normalize_gemini_model(model: Optional[str]) -> str:
    cleaned = (model or "").strip()
    if cleaned.lower().startswith("models/"):
        cleaned = cleaned[len("models/") :]
    return cleaned or DEFAULT_GEMINI_MODEL


def _should_fallback_gemini_model(exc: Exception) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in (404, 429, 503):
        return True
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "404",
            "not_found",
            "not found",
            "429",
            "resource_exhausted",
            "rate limit",
            "rate_limit",
            "quota",
            "503",
            "unavailable",
            "overloaded",
            "service unavailable",
        )
    )


class ProviderLLMAdapter:
    """Adapter supporting Gemini (default) and OpenAI with timeouts & retries."""

    def __init__(
        self,
        *,
        provider: Optional[str] = None,
        gemini_api_key: Optional[str] = None,
        gemini_model: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        timeout_seconds: float = 9.0,
        max_retries: int = 1,
    ) -> None:
        settings = get_settings()
        self.provider = (provider or settings.AI_PROVIDER or "gemini").lower().strip()
        self.gemini_api_key = (
            gemini_api_key if gemini_api_key is not None else settings.GEMINI_API_KEY
        )
        self.gemini_model = _normalize_gemini_model(
            gemini_model
            if gemini_model is not None
            else (settings.GEMINI_MODEL or DEFAULT_GEMINI_MODEL)
        )
        self.openai_api_key = (
            openai_api_key if openai_api_key is not None else settings.OPENAI_API_KEY
        )
        self.openai_model = "gpt-4o-mini"
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    def active_provider_info(self) -> tuple[str, str]:
        if self.provider == "openai" and self.openai_api_key:
            return "openai", self.openai_model
        if self.provider == "gemini" and self.gemini_api_key:
            return "gemini", self.gemini_model
        if self.gemini_api_key:
            return "gemini", self.gemini_model
        if self.openai_api_key:
            return "openai", self.openai_model
        return self.provider, (
            self.openai_model if self.provider == "openai" else self.gemini_model
        )

    def is_configured(self) -> bool:
        return bool(self.gemini_api_key or self.openai_api_key)

    async def route_intent(
        self,
        *,
        user_message: str,
        permitted_agents: List[str],
        conversation_history: List[Dict[str, str]],
    ) -> LLMRouterResult:
        if not self.is_configured():
            return LLMRouterResult(
                agents=heuristic_route_agents(user_message, permitted_agents),
                reasoning="Offline heuristic routing (no LLM API key configured).",
                used_fallback=True,
            )

        history_slice = conversation_history[-4:]
        user_prompt = (
            f"Permitted specialized agents: {json.dumps(permitted_agents)}\n"
            f"Recent conversation context:\n{wrap_untrusted_block('history', history_slice)}\n\n"
            f"User request:\n{wrap_untrusted_block('user_message', user_message)}\n\n"
            "Return JSON with keys 'agents' (subset of permitted agents) and 'reasoning'."
        )

        res = await self.synthesize(
            system_prompt=EXECUTIVE_ROUTER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )
        if res.used_fallback:
            return LLMRouterResult(
                agents=heuristic_route_agents(user_message, permitted_agents),
                reasoning="Fallback heuristic routing after LLM unavailability.",
                usage=res.usage,
                used_fallback=True,
                error=res.error,
            )

        try:
            raw = res.text.strip()
            if raw.startswith("```"):
                raw = raw.strip("`")
                if raw.startswith("json"):
                    raw = raw[4:].strip()
            parsed = RouterSchema.model_validate_json(raw)
            valid = [a for a in parsed.agents if a in permitted_agents]
            if not valid:
                valid = heuristic_route_agents(user_message, permitted_agents)
            return LLMRouterResult(
                agents=list(dict.fromkeys(valid)),
                reasoning=parsed.reasoning or "Routed by Executive Agent.",
                usage=res.usage,
                used_fallback=False,
            )
        except Exception as exc:
            logger.warning("Router JSON parse failed, using heuristic: %s", exc)
            return LLMRouterResult(
                agents=heuristic_route_agents(user_message, permitted_agents),
                reasoning="Heuristic fallback after router parse error.",
                usage=res.usage,
                used_fallback=False,
            )

    async def synthesize(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> LLMTextResult:
        provider, model_name = self.active_provider_info()
        if not self.is_configured():
            return LLMTextResult(
                text="",
                usage=LLMCallUsage(provider=provider, model_name=model_name),
                used_fallback=True,
                error="AI provider API key is not configured.",
            )

        last_error: Optional[str] = None
        deadline = asyncio.get_running_loop().time() + 14.0
        if provider == "openai":
            for attempt in range(self.max_retries + 1):
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0.5:
                    last_error = last_error or "TimeoutError: LLM budget exceeded"
                    break
                try:
                    return await asyncio.wait_for(
                        self._call_openai(model_name, system_prompt, user_prompt),
                        timeout=min(self.timeout_seconds, remaining),
                    )
                except Exception as exc:
                    last_error = f"{type(exc).__name__}: {exc}"
                    logger.warning(
                        "LLM call attempt %d failed (%s): %s",
                        attempt + 1,
                        provider,
                        last_error,
                    )
                    if attempt < self.max_retries:
                        await asyncio.sleep(0.3 * (attempt + 1))
        else:
            candidate_models = list(
                dict.fromkeys([model_name, *GEMINI_FALLBACK_CHAIN])
            )[:2]

            for idx, candidate_model in enumerate(candidate_models):
                has_fallback = idx + 1 < len(candidate_models)
                for attempt in range(self.max_retries + 1):
                    remaining = deadline - asyncio.get_running_loop().time()
                    if remaining <= 0.5:
                        last_error = last_error or "TimeoutError: LLM budget exceeded"
                        break
                    try:
                        return await asyncio.wait_for(
                            self._call_gemini(
                                candidate_model, system_prompt, user_prompt
                            ),
                            timeout=min(self.timeout_seconds, remaining),
                        )
                    except Exception as exc:
                        last_error = f"{type(exc).__name__}: {exc}"
                        logger.warning(
                            "LLM call attempt %d failed (gemini/%s): %s",
                            attempt + 1,
                            candidate_model,
                            last_error,
                        )
                        if has_fallback and _should_fallback_gemini_model(exc):
                            logger.info(
                                "Falling back from %s to %s due to model/rate error",
                                candidate_model,
                                candidate_models[idx + 1],
                            )
                            break
                        if attempt < self.max_retries:
                            await asyncio.sleep(0.3 * (attempt + 1))

        return LLMTextResult(
            text="",
            usage=LLMCallUsage(provider=provider, model_name=model_name),
            used_fallback=True,
            error=last_error,
        )

    async def _call_gemini(
        self, model_name: str, system_prompt: str, user_prompt: str
    ) -> LLMTextResult:
        from google import genai
        from google.genai import types

        # Uses google-genai default v1beta API version (never force api_version='v1')
        client = genai.Client(api_key=self.gemini_api_key)
        response = await client.aio.models.generate_content(
            model=model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
            ),
        )
        text = response.text or ""
        um = getattr(response, "usage_metadata", None)
        prompt_tokens = int(getattr(um, "prompt_token_count", 0) or 0)
        completion_tokens = int(getattr(um, "candidates_token_count", 0) or 0)
        total_tokens = int(
            getattr(um, "total_token_count", 0)
            or (prompt_tokens + completion_tokens)
        )
        return LLMTextResult(
            text=text,
            usage=LLMCallUsage(
                provider="gemini",
                model_name=model_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            ),
        )

    async def _call_openai(
        self, model_name: str, system_prompt: str, user_prompt: str
    ) -> LLMTextResult:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=self.openai_api_key)
        resp = await client.chat.completions.create(
            model=model_name,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        text = resp.choices[0].message.content or ""
        usage = resp.usage
        prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
        total_tokens = int(
            getattr(usage, "total_tokens", 0) or (prompt_tokens + completion_tokens)
        )
        return LLMTextResult(
            text=text,
            usage=LLMCallUsage(
                provider="openai",
                model_name=model_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            ),
        )
