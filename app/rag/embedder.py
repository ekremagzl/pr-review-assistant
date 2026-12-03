"""Metni vektöre çeviren yerel embedding modeli (Ollama, varsayılan nomic-embed-text, 768 boyut).

nomic-embed-text iki tür girdiyi ön ekle ayırt eder: saklanan parçalar "search_document: ",
arama sorgusu "search_query: " ile verilir. Ön ek olmadan benzerlik sonuçları belirgin biçimde kötüleşir.
"""

import httpx

DOC_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "
MAX_CHARS = 6000  # çok uzun fonksiyonlar kesilir (~1500-2000 token)
BATCH = 32


class OllamaEmbedder:
    def __init__(self, base_url: str, model: str, timeout_s: float = 300):
        self.base_url = base_url
        self.model = model
        self.timeout_s = timeout_s

    def _embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        with httpx.Client(base_url=self.base_url, timeout=self.timeout_s) as http:
            for i in range(0, len(texts), BATCH):
                batch = [t[:MAX_CHARS] for t in texts[i : i + BATCH]]
                r = http.post("/api/embed", json={"model": self.model, "input": batch, "keep_alive": "60m"})
                r.raise_for_status()
                vectors.extend(r.json()["embeddings"])
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed([DOC_PREFIX + t for t in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._embed([QUERY_PREFIX + text])[0]


def chunk_text(file: str, name: str, code: str) -> str:
    """Embedding'e giden metin: dosya yolu ve ad da eklenir, böylece "users.py get_user" gibi
    isim bilgisi de benzerliğe katkı verir."""
    return f"{file} {name}\n{code}"
