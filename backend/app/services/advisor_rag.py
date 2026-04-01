"""
RAG-powered AI Financial Advisor.

Uses LangChain + ChromaDB + Ollama to answer financial questions
grounded in the user's actual transaction data, predictions, and alerts.
"""

import os
import logging
from datetime import date
from typing import Optional

from ..core.config import settings
from ..core.schemas import (
    AdvisorResponse,
    AdvisorSource,
    Alert,
    Forecast,
    RiskScore,
    Transaction,
    TransactionType,
)

logger = logging.getLogger(__name__)

CHROMA_DIR = os.path.join(os.path.dirname(__file__), "../../chroma_db")
COLLECTION_NAME = "financial_data"

SYSTEM_PROMPT = """You are a helpful and empathetic AI financial advisor. You analyze the user's ACTUAL financial data to provide specific, actionable advice.

RULES:
1. ONLY reference data that appears in the provided context. Never fabricate transactions or amounts.
2. NEVER give investment advice (stocks, crypto, specific funds, trading strategies).
3. ALWAYS cite specific transactions, amounts, or dates when making a point.
4. If you don't have enough data to answer, say so honestly.
5. Keep responses under 250 words. Be concise and actionable.
6. Be empathetic — financial stress is real. Don't be preachy.
7. Provide numbered action items when giving recommendations.

CONTEXT FROM USER'S FINANCIAL DATA:
{context}

CURRENT FINANCIAL STATUS:
{status}
"""


def _build_documents(
    transactions: list[Transaction],
    forecasts: Optional[list[Forecast]] = None,
    alerts: Optional[list[Alert]] = None,
    risk_score: Optional[RiskScore] = None,
) -> list[dict]:
    """Convert financial data into text documents for embedding."""
    docs = []

    # Transaction documents (group by month for efficiency)
    monthly: dict[str, list[Transaction]] = {}
    for t in transactions:
        month_key = t.date[:7] if isinstance(t.date, str) else t.date.strftime("%Y-%m")
        monthly.setdefault(month_key, []).append(t)

    for month, txns in monthly.items():
        income = sum(t.amount for t in txns if t.transaction_type == TransactionType.INCOME)
        expenses = sum(abs(t.amount) for t in txns if t.transaction_type == TransactionType.EXPENSE)
        net = income - expenses

        # Monthly summary
        docs.append({
            "text": (
                f"Monthly summary for {month}: "
                f"Total income: ${income:,.0f}. Total expenses: ${expenses:,.0f}. "
                f"Net savings: ${net:,.0f}. Transaction count: {len(txns)}."
            ),
            "metadata": {"type": "monthly_summary", "month": month},
        })

        # Category breakdown for this month
        categories: dict[str, float] = {}
        for t in txns:
            if t.transaction_type == TransactionType.EXPENSE:
                cat = t.category.value if hasattr(t.category, 'value') else str(t.category)
                categories[cat] = categories.get(cat, 0) + abs(t.amount)

        if categories:
            top_cats = sorted(categories.items(), key=lambda x: x[1], reverse=True)[:5]
            cat_text = ", ".join(f"{c}: ${a:,.0f}" for c, a in top_cats)
            docs.append({
                "text": f"Spending categories for {month}: {cat_text}.",
                "metadata": {"type": "category_breakdown", "month": month},
            })

    # Large individual transactions (> $200)
    for t in transactions:
        if abs(t.amount) > 200:
            t_date = t.date if isinstance(t.date, str) else t.date.isoformat()
            t_type = "received" if t.amount > 0 else "spent"
            cat = t.category.value if hasattr(t.category, 'value') else str(t.category)
            docs.append({
                "text": (
                    f"On {t_date}, {t_type} ${abs(t.amount):,.2f} "
                    f"at {t.description} (Category: {cat})."
                ),
                "metadata": {"type": "transaction", "date": t_date, "category": cat},
            })

    # Forecasts
    if forecasts:
        for f in forecasts:
            docs.append({
                "text": (
                    f"Cash flow forecast ({f.horizon_days}-day): "
                    f"Projected balance: ${f.projected_balance:,.0f} "
                    f"(confidence: {f.confidence:.0%})."
                ),
                "metadata": {"type": "forecast", "horizon": str(f.horizon_days)},
            })

    # Alerts
    if alerts:
        for a in alerts:
            docs.append({
                "text": (
                    f"ALERT [{a.severity.value.upper()}]: {a.message}. "
                    f"Details: {a.details}. "
                    f"Recommended: {'; '.join(a.recommended_actions)}."
                ),
                "metadata": {"type": "alert", "severity": a.severity.value},
            })

    # Risk score
    if risk_score:
        docs.append({
            "text": (
                f"Financial risk score: {risk_score.score}/100 ({risk_score.level.value}). "
                f"Key factors: {'; '.join(risk_score.factors)}."
            ),
            "metadata": {"type": "risk_score"},
        })

    return docs


class FinancialAdvisor:
    """RAG-powered financial advisor using LangChain + ChromaDB + Ollama."""

    def __init__(self):
        self._collection = None
        self._indexed_count = 0

    def _get_collection(self):
        """Get or create ChromaDB collection with default embeddings."""
        if self._collection is None:
            import chromadb
            os.makedirs(CHROMA_DIR, exist_ok=True)
            client = chromadb.PersistentClient(path=CHROMA_DIR)
            # Use ChromaDB's built-in default embedding (no sentence-transformers needed)
            self._collection = client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
        return self._collection

    def index(
        self,
        transactions: list[Transaction],
        forecasts: Optional[list[Forecast]] = None,
        alerts: Optional[list[Alert]] = None,
        risk_score: Optional[RiskScore] = None,
    ) -> int:
        """
        Index financial data into ChromaDB.

        Returns the number of documents indexed.
        """
        docs = _build_documents(transactions, forecasts, alerts, risk_score)

        if not docs:
            return 0

        collection = self._get_collection()

        # Clear existing data
        try:
            existing = collection.count()
            if existing > 0:
                all_ids = collection.get()["ids"]
                if all_ids:
                    collection.delete(ids=all_ids)
        except Exception:
            pass

        # Add documents
        ids = [f"doc_{i}" for i in range(len(docs))]
        texts = [d["text"] for d in docs]
        metadatas = [d["metadata"] for d in docs]

        collection.add(
            ids=ids,
            documents=texts,
            metadatas=metadatas,
        )

        self._indexed_count = len(docs)
        return len(docs)

    def query(
        self,
        question: str,
        risk_score: Optional[RiskScore] = None,
        alerts: Optional[list[Alert]] = None,
        top_k: int = 5,
    ) -> AdvisorResponse:
        """
        Answer a financial question using RAG.

        Args:
            question: The user's question.
            risk_score: Current risk score for context.
            alerts: Active alerts for context.
            top_k: Number of documents to retrieve.

        Returns:
            AdvisorResponse with answer, sources, and confidence.
        """
        collection = self._get_collection()

        if collection.count() == 0:
            return AdvisorResponse(
                answer=(
                    "I don't have any financial data to analyze yet. "
                    "Please upload your transactions first, then come back and ask me anything."
                ),
                sources=[],
                confidence=0.0,
            )

        # Retrieve relevant documents
        results = collection.query(
            query_texts=[question],
            n_results=min(top_k, collection.count()),
        )

        retrieved_texts = results["documents"][0] if results["documents"] else []
        distances = results["distances"][0] if results["distances"] else []

        if not retrieved_texts:
            return AdvisorResponse(
                answer="I couldn't find relevant data to answer your question. Try asking about your spending, income, or financial health.",
                sources=[],
                confidence=0.0,
            )

        # Build context
        context = "\n".join(f"- {text}" for text in retrieved_texts)

        # Build status
        status_parts = []
        if risk_score:
            status_parts.append(
                f"Risk Score: {risk_score.score}/100 ({risk_score.level.value})"
            )
        if alerts:
            for a in alerts[:3]:
                status_parts.append(f"Active Alert: {a.message}")
        status = "\n".join(status_parts) if status_parts else "No current alerts."

        # Build prompt
        prompt = SYSTEM_PROMPT.format(context=context, status=status)

        # Call LLM
        answer = self._call_llm(prompt, question)

        # Build sources
        sources = []
        for text, dist in zip(retrieved_texts, distances):
            relevance = max(0.0, 1.0 - dist) if dist else 0.5
            sources.append(AdvisorSource(
                text=text[:200],
                relevance_score=round(relevance, 3),
            ))

        # Compute confidence (average relevance of top sources)
        confidence = sum(s.relevance_score for s in sources) / len(sources) if sources else 0.0

        # Append disclaimer
        answer += "\n\n_This is AI-generated guidance, not professional financial advice._"

        return AdvisorResponse(
            answer=answer,
            sources=sources,
            confidence=round(confidence, 2),
        )

    def _call_llm(self, system_prompt: str, question: str) -> str:
        """Call LLM with fallback chain: Ollama → Groq → Error message."""

        # Try 1: Ollama (local, free)
        try:
            return self._call_ollama(system_prompt, question)
        except Exception as e:
            logger.warning(f"Ollama unavailable: {e}")

        # Try 2: Groq (cloud, free tier)
        groq_key = os.environ.get("GROQ_API_KEY")
        if groq_key:
            try:
                return self._call_groq(system_prompt, question, groq_key)
            except Exception as e:
                logger.warning(f"Groq unavailable: {e}")

        # Try 3: Helpful error
        return (
            "I'm unable to generate a response right now. "
            "Please ensure Ollama is running locally:\n\n"
            "```\nollama serve\nollama pull llama3.1:8b\n```\n\n"
            "Alternatively, set GROQ_API_KEY in your .env for cloud-based responses."
        )

    def _call_ollama(self, system_prompt: str, question: str) -> str:
        """Call Ollama locally via HTTP API (no LangChain — more reliable in uvicorn)."""
        import requests

        base_url = settings.LLM_BASE_URL.replace("/v1", "")
        url = f"{base_url}/api/chat"

        payload = {
            "model": settings.LLM_MODEL_NAME,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question},
            ],
            "stream": False,
            "options": {
                "temperature": 0.3,
                "num_predict": 500,
            },
        }

        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        return response.json()["message"]["content"]

    def _call_groq(self, system_prompt: str, question: str, api_key: str) -> str:
        """Call Groq API as fallback."""
        from openai import OpenAI

        client = OpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
        )

        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question},
            ],
            temperature=0.3,
            max_tokens=500,
        )

        return response.choices[0].message.content

    @property
    def indexed_count(self) -> int:
        return self._indexed_count

    def get_status(self) -> dict:
        """Return current advisor status."""
        try:
            collection = self._get_collection()
            count = collection.count()
        except Exception:
            count = 0

        return {
            "status": "ready" if count > 0 else "no_data",
            "indexed_documents": count,
            "llm_model": settings.LLM_MODEL_NAME,
            "embedding_model": "all-MiniLM-L6-v2",
        }


# Singleton
_advisor: Optional[FinancialAdvisor] = None


def get_advisor() -> FinancialAdvisor:
    global _advisor
    if _advisor is None:
        _advisor = FinancialAdvisor()
    return _advisor
