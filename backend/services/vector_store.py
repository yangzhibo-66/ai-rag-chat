from config import settings


def _load_store(name: str):
    if name == "chroma":
        from services.chroma_vector_store import chroma_vector_store

        return chroma_vector_store
    if name == "simple":
        from services.simple_vector_store import simple_vector_store

        return simple_vector_store
    if name == "faiss":
        from services.faiss_vector_store import faiss_vector_store

        return faiss_vector_store
    from services.mock_vector_store import mock_vector_store

    return mock_vector_store


backend = (settings.VECTOR_STORE_BACKEND or "chroma").lower()
fallback = (settings.VECTOR_STORE_FALLBACK or "mock").lower()

try:
    vector_store = _load_store(backend)
    print(f"vector_store backend={backend}")
except Exception as e:
    vector_store = _load_store(fallback)
    print(f"vector_store backend={backend} 初始化失败，已回退到 {fallback}: {e}。请检查 chromadb/numpy 依赖是否完整")


class UserConfiguredVectorStore:
    """Resolve account settings for every operation; keep embedding spaces separate."""

    def __init__(self, default_store):
        from threading import RLock
        self.default_store = default_store
        self._stores = {}
        self._lock = RLock()

    def _resolve(self, user_id):
        import copy
        import hashlib
        import json
        from database import SessionLocal
        from models import UserAIConfig
        from services.aliyun_embedding import AliyunEmbeddingFunction

        from services.model_config import require_embedding
        config = require_embedding(user_id)
        model, url, key, dimension = (config[name] for name in ("model", "base_url", "api_key", "dimension"))
        embedding = AliyunEmbeddingFunction(model=model, base_url=url, api_key=key, dimension=dimension)
        original = self.default_store
        # Identical model spaces can reuse existing vectors even when the API key changes.
        same_space = (model == settings.EMBEDDING_MODEL
                      and url == (settings.EMBEDDING_BASE_URL or "").rstrip("/")
                      and dimension == (settings.EMBEDDING_DIMENSION or 1024) and original.embedding_func is not None) if hasattr(original, "embedding_func") else False
        if same_space:
            scoped = copy.copy(original)
            scoped.embedding_func = embedding
            return scoped
        identity = hashlib.sha256(json.dumps([model, url, dimension]).encode()).hexdigest()[:24]
        cache_key = (user_id, identity)
        if cache_key not in self._stores:
            scoped = copy.copy(original)
            if hasattr(scoped, "collection"):
                scoped.collection = scoped.client.get_or_create_collection(
                    name=f"{settings.CHROMA_COLLECTION}_u{user_id}_{identity}",
                    metadata={"hnsw:space": "cosine"},
                )
            elif hasattr(scoped, "storage_dir") and hasattr(scoped, "embedding_func"):
                scoped.storage_dir = original.storage_dir / f"embedding_{identity}"
                scoped.storage_dir.mkdir(parents=True, exist_ok=True)
                if hasattr(scoped, "index_map"):
                    scoped.index_map, scoped.data_map = {}, {}
                    scoped._load_user_index(user_id)
                else:
                    scoped.user_data = {}
                    scoped._load_user_data(user_id)
            else:
                raise RuntimeError("当前为 mock 向量后端，无法使用自定义嵌入配置，请启用 Chroma/FAISS/simple")
            self._stores[cache_key] = scoped
        scoped = self._stores[cache_key]
        scoped.embedding_func = embedding
        scoped.dimension = dimension
        return scoped

    def add_chunks(self, user_id, document_id, chunks, filename):
        with self._lock:
            return self._resolve(user_id).add_chunks(user_id, document_id, chunks, filename)

    def search(self, user_id, query, n_results=5, document_ids=None):
        with self._lock:
            return self._resolve(user_id).search(user_id, query, n_results=n_results, document_ids=document_ids)

    def delete_document(self, user_id, document_id):
        with self._lock:
            original = self.default_store
            original.delete_document(user_id, document_id)
            if hasattr(original, "collection"):
                # Delete from inactive embedding spaces too, so switching back cannot restore deleted chunks.
                for item in original.client.list_collections():
                    name = item if isinstance(item, str) else item.name
                    if name.startswith(f"{settings.CHROMA_COLLECTION}_u{user_id}_"):
                        original.client.get_collection(name).delete(where={"$and": [
                            {"user_id": user_id}, {"document_id": str(document_id)}]})
            elif hasattr(original, "storage_dir") and hasattr(original, "embedding_func"):
                import copy
                for directory in original.storage_dir.glob("embedding_*"):
                    scoped = copy.copy(original)
                    scoped.storage_dir = directory
                    if hasattr(scoped, "index_map"):
                        scoped.index_map, scoped.data_map = {}, {}
                        scoped._load_user_index(user_id)
                        if user_id in scoped.index_map:
                            scoped.dimension = scoped.index_map[user_id].d
                    else:
                        scoped.user_data = {}
                        scoped._load_user_data(user_id)
                    scoped.delete_document(user_id, document_id)
                self._stores.clear()


vector_store = UserConfiguredVectorStore(vector_store)
