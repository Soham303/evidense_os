"""Configurable Embedding and LLM provider abstractions.

Supports zero-API-key local operation out of the box, plus Ollama and optional
Sentence Transformers for neural embeddings.
"""

import hashlib
import math
import re
from abc import ABC, abstractmethod
from collections import Counter
from typing import AsyncGenerator, Optional

import httpx

from app.core.config import settings

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "has", "have", "he", "in", "is", "it", "its", "of", "on", "or", "she",
    "that", "the", "this", "to", "was", "were", "will", "with", "we", "you",
    "your", "our", "they", "their", "them", "been", "being", "can", "could",
    "do", "does", "did", "had", "if", "into", "more", "most", "no", "not",
    "only", "other", "over", "same", "so", "some", "such", "than", "then",
    "there", "these", "those", "very", "what", "when", "where", "which",
    "who", "why", "would", "about", "after", "all", "also", "any", "because",
    "before", "between", "both", "during", "each", "even", "however", "may",
    "should", "through", "under", "up", "use", "used", "using", "while",
}


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokenization with stop-word removal."""
    tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in STOP_WORDS]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-length float vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class EmbeddingProvider(ABC):
    name: str
    dimension: int

    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts into float vectors."""

    async def embed_query(self, query: str) -> list[float]:
        vectors = await self.embed_texts([query])
        return vectors[0] if vectors else [0.0] * self.dimension


class LocalHashEmbeddingProvider(EmbeddingProvider):
    """Deterministic local feature-hashing embedding provider (no API key or GPU required)."""

    def __init__(self, dimension: int = 384):
        self.name = f"local-hash-{dimension}"
        self.dimension = dimension

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dimension
        tokens = tokenize(text)
        if not tokens:
            return vec

        counts = Counter(tokens)
        # Include character trigrams for light morphological matching
        features: list[tuple[str, float]] = [(tok, 1.0 + math.log(cnt)) for tok, cnt in counts.items()]
        for tok in list(counts.keys())[:60]:
            if len(tok) >= 4:
                for i in range(len(tok) - 2):
                    features.append((f"tri:{tok[i:i+3]}", 0.25))

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self.dimension
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [round(v / norm, 6) for v in vec]
        return vec

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]


class OllamaEmbeddingProvider(EmbeddingProvider):
    """Embedding provider backed by a local Ollama instance."""

    def __init__(self, base_url: str, model: str, dimension: int = 384):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.name = f"ollama:{model}"
        self.dimension = dimension

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        async with httpx.AsyncClient(timeout=60.0) as client:
            for text in texts:
                resp = await client.post(
                    f"{self.base_url}/api/embeddings",
                    json={"model": self.model, "prompt": text},
                )
                resp.raise_for_status()
                vectors.append(resp.json()["embedding"])
        return vectors


class LLMProvider(ABC):
    name: str

    @abstractmethod
    async def generate_grounded_answer(
        self,
        question: str,
        evidence_chunks: list[dict],
        conversation_history: Optional[list[dict]] = None,
    ) -> dict:
        """Return {'answer': str, 'insufficient_evidence': bool, 'model': str}."""

    async def stream_grounded_answer(
        self,
        question: str,
        evidence_chunks: list[dict],
        conversation_history: Optional[list[dict]] = None,
    ) -> AsyncGenerator[str, None]:
        result = await self.generate_grounded_answer(question, evidence_chunks, conversation_history)
        text = result["answer"]
        chunk_size = 24
        for i in range(0, len(text), chunk_size):
            yield text[i:i + chunk_size]


class LocalExtractiveLLMProvider(LLMProvider):
    """Source-grounded extractive answer synthesizer requiring zero external APIs.

    Never fabricates citations; every statement references an actual retrieved
    chunk index [1], [2], ... and explicitly reports insufficient evidence when
    no strong match exists.
    """

    def __init__(self):
        self.name = "local-extractive"

    async def generate_grounded_answer(
        self,
        question: str,
        evidence_chunks: list[dict],
        conversation_history: Optional[list[dict]] = None,
    ) -> dict:
        if not evidence_chunks:
            return {
                "answer": (
                    "I do not have enough evidence in the indexed documents to answer this question. "
                    "Try uploading relevant documents or broadening your search scope."
                ),
                "insufficient_evidence": True,
                "model": self.name,
            }

        q_tokens = set(tokenize(question))
        scored_sentences: list[tuple[float, int, int, str, str]] = []

        for idx, chunk in enumerate(evidence_chunks, start=1):
            content = chunk.get("content", "").strip()
            doc_title = chunk.get("document_title", "Untitled")
            sentences = re.split(r"(?<=[.!?])\s+", content)
            for sent in sentences:
                sent = sent.strip()
                if len(sent) < 25:
                    continue
                s_tokens = set(tokenize(sent))
                overlap = len(q_tokens & s_tokens)
                score = (overlap / max(len(q_tokens), 1)) * 0.7 + float(chunk.get("score", 0.0)) * 0.3
                scored_sentences.append((score, overlap, idx, doc_title, sent))

        if not scored_sentences:
            return {
                "answer": (
                    "The retrieved documents do not contain clear sentences matching your question. "
                    "Please rephrase or verify that the relevant source has finished processing."
                ),
                "insufficient_evidence": True,
                "model": self.name,
            }

        scored_sentences.sort(key=lambda item: (item[1] > 0, item[0]), reverse=True)
        top_score, top_overlap = scored_sentences[0][0], scored_sentences[0][1]

        if q_tokens and (top_overlap == 0 or top_score < 0.08):
            return {
                "answer": (
                    "I could not find sufficient supporting evidence in the current workspace documents "
                    "to confidently answer this question. Below are the closest retrieved sources for review."
                ),
                "insufficient_evidence": True,
                "model": self.name,
            }

        selected: list[tuple[int, str, str]] = []
        seen_text: set[str] = set()
        for _score, _overlap, idx, doc_title, sent in scored_sentences:
            norm = sent.lower()[:80]
            if norm in seen_text:
                continue
            seen_text.add(norm)
            selected.append((idx, doc_title, sent))
            if len(selected) >= 4:
                break

        lines = ["Based on the retrieved workspace evidence:\n"]
        for idx, _doc_title, sent in selected:
            lines.append(f"- {sent} [{idx}]")

        cited_indices = sorted({idx for idx, _, _ in selected})
        sources_summary = ", ".join(
            f"[{i}] {evidence_chunks[i - 1].get('document_title', 'Document')}"
            for i in cited_indices
            if i - 1 < len(evidence_chunks)
        )
        lines.append(f"\n**Sources referenced:** {sources_summary}")

        return {
            "answer": "\n".join(lines),
            "insufficient_evidence": False,
            "model": self.name,
        }


class OllamaLLMProvider(LLMProvider):
    """LLM provider backed by a local Ollama server with strict citation prompting."""

    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.name = f"ollama:{model}"

    def _build_prompt(self, question: str, evidence_chunks: list[dict]) -> str:
        context_blocks = []
        for i, chunk in enumerate(evidence_chunks, start=1):
            pages = chunk.get("page_numbers") or []
            page_str = f" (pages {', '.join(map(str, pages))})" if pages else ""
            context_blocks.append(f"[{i}] {chunk.get('document_title', 'Document')}{page_str}:\n{chunk.get('content', '')}")
        context = "\n\n".join(context_blocks)
        return (
            "You are EvidenceOS, a rigorous research assistant. Answer ONLY using the provided sources. "
            "Cite every factual claim with its source number like [1] or [2]. Never fabricate citations. "
            "If the sources are insufficient to answer the question, explicitly say so.\n\n"
            f"SOURCES:\n{context}\n\n"
            f"QUESTION: {question}\n\nANSWER:"
        )

    async def generate_grounded_answer(
        self,
        question: str,
        evidence_chunks: list[dict],
        conversation_history: Optional[list[dict]] = None,
    ) -> dict:
        if not evidence_chunks:
            return await LocalExtractiveLLMProvider().generate_grounded_answer(question, evidence_chunks)

        prompt = self._build_prompt(question, evidence_chunks)
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    f"{self.base_url}/api/generate",
                    json={"model": self.model, "prompt": prompt, "stream": False},
                )
                resp.raise_for_status()
                answer = resp.json().get("response", "").strip()
                return {
                    "answer": answer or "No response generated.",
                    "insufficient_evidence": "insufficient" in answer.lower() or "do not have enough" in answer.lower(),
                    "model": self.name,
                }
        except Exception:
            # Graceful fallback to deterministic extractive synthesizer if Ollama isn't running
            return await LocalExtractiveLLMProvider().generate_grounded_answer(question, evidence_chunks)


def get_embedding_provider(provider: Optional[str] = None) -> EmbeddingProvider:
    choice = (provider or settings.EMBEDDING_PROVIDER).lower()
    if choice == "ollama":
        return OllamaEmbeddingProvider(
            base_url=settings.OLLAMA_BASE_URL,
            model=settings.EMBEDDING_MODEL,
            dimension=settings.EMBEDDING_DIMENSION,
        )
    return LocalHashEmbeddingProvider(dimension=settings.EMBEDDING_DIMENSION)


def get_llm_provider(provider: Optional[str] = None) -> LLMProvider:
    choice = (provider or settings.LLM_PROVIDER).lower()
    if choice == "ollama":
        return OllamaLLMProvider(base_url=settings.OLLAMA_BASE_URL, model=settings.DEFAULT_LLM_MODEL)
    return LocalExtractiveLLMProvider()
