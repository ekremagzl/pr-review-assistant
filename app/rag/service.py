"""Bot için RAG: bir PR'ın bağlamını uçtan uca hazırlar.

1. PR'ın base commit'i indeksli değilse repoyu GitHub'dan (tarball) indirip indeksler. İlk PR'da
   bir kez yapılır; aynı base'e açılan sonraki PR'lar hazır indeksi kullanır.
2. Değişen .py dosyalarının PR'daki (head) halini çeker: hangi fonksiyonun değiştiğini bulmak için.
3. retriever.retrieve ile bağlamı getirir.

Veritabanı ve embedding çağrıları senkron; olay döngüsünü kilitlememeleri için ayrı thread'de çalışır.
"""

import asyncio

import httpx

from app import config
from app.github_client import get_file_at, get_repo_tarball
from app.rag.embedder import OllamaEmbedder
from app.rag.indexer import index_files, python_files_from_tarball
from app.rag.retriever import RetrievedContext, added_line_texts, retrieve
from app.rag.store import PgStore


def new_store() -> PgStore:
    return PgStore(config.POSTGRES_HOST, config.POSTGRES_PORT, config.POSTGRES_USER,
                   config.POSTGRES_PASSWORD, config.POSTGRES_DB)


def new_embedder() -> OllamaEmbedder:
    return OllamaEmbedder(config.OLLAMA_BASE_URL, config.EMBED_MODEL)


async def build_pr_context(
    http: httpx.AsyncClient, token: str, repo: str, base_sha: str, head_sha: str, diff: str
) -> RetrievedContext:
    store, embedder = await asyncio.to_thread(new_store), new_embedder()
    try:
        if not await asyncio.to_thread(store.has_index, repo, base_sha):
            tarball = await get_repo_tarball(http, token, repo, base_sha)
            files = python_files_from_tarball(tarball)
            await asyncio.to_thread(index_files, store, embedder, repo, base_sha, files)

        head_files = {}
        for path in added_line_texts(diff):
            if path.endswith(".py"):
                source = await get_file_at(http, token, repo, path, head_sha)
                if source is not None:
                    head_files[path] = source

        return await asyncio.to_thread(
            retrieve, diff, head_files, store, embedder, repo, base_sha, config.RAG_TOKEN_BUDGET
        )
    finally:
        await asyncio.to_thread(store.close)
