from collections.abc import Sequence
from functools import cached_property
from uuid import UUID

from pinecone import Pinecone
from pinecone.exceptions import NotFoundException

from app.core.config import settings
from app.core.upstream import ProviderNotConfiguredError


class PineconeStore:
    @cached_property
    def index(self):
        if not settings.pinecone_api_key or not settings.pinecone_index_host:
            raise ProviderNotConfiguredError(
                "PINECONE_API_KEY và PINECONE_INDEX_HOST chưa được cấu hình."
            )
        client = Pinecone(api_key=settings.pinecone_api_key)
        return client.Index(host=settings.pinecone_index_host)

    @staticmethod
    def namespace(user_id: UUID | str) -> str:
        return f"user-{user_id}"

    def upsert(
        self,
        *,
        user_id: UUID,
        vectors: Sequence[dict],
        batch_size: int = 100,
    ) -> int:
        count = 0
        for start in range(0, len(vectors), batch_size):
            batch = list(vectors[start : start + batch_size])
            self.index.upsert(
                namespace=self.namespace(user_id),
                vectors=batch,
            )
            count += len(batch)
        return count

    def query(
        self,
        *,
        user_id: UUID,
        vector: list[float],
        top_k: int,
        document_ids: list[UUID] | None = None,
    ) -> list[dict]:
        metadata_filter = None
        if document_ids:
            metadata_filter = {
                "document_id": {"$in": [str(document_id) for document_id in document_ids]}
            }
        result = self.index.query(
            namespace=self.namespace(user_id),
            vector=vector,
            top_k=top_k,
            include_metadata=True,
            include_values=False,
            filter=metadata_filter,
        )
        return [
            {
                "id": match.id,
                "score": float(match.score),
                "metadata": dict(match.metadata or {}),
            }
            for match in result.matches
        ]

    def delete_document(self, *, user_id: UUID, document_id: UUID) -> None:
        try:
            self.index.delete(
                namespace=self.namespace(user_id),
                filter={"document_id": {"$eq": str(document_id)}},
            )
        except NotFoundException:
            # The namespace does not exist yet (nothing was ever indexed): nothing to delete.
            return


pinecone_store = PineconeStore()
