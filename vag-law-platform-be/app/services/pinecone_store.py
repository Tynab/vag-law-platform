import logging
from collections.abc import Sequence
from functools import cached_property
from uuid import UUID

from pinecone import Pinecone
from pinecone.exceptions import NotFoundException, PineconeApiException

from app.core.config import settings
from app.core.upstream import ProviderNotConfiguredError

logger = logging.getLogger(__name__)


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
        """Delete every vector of a document.

        Vector ids start with "<document_id>:", so listing by prefix works on serverless
        indexes, which do not support deleting by metadata filter. Pod-based indexes, which
        do not support listing, fall back to a filtered delete.
        """
        namespace = self.namespace(user_id)
        try:
            for page in self.index.list(prefix=f"{document_id}:", namespace=namespace):
                ids = [vector.id for vector in page.vectors or []]
                if ids:
                    self.index.delete(ids=ids, namespace=namespace)
            return
        except NotFoundException:
            # The namespace does not exist yet (nothing was ever indexed): nothing to delete.
            return
        except PineconeApiException as exc:
            if exc.status_code not in {400, 405, 501}:
                raise
            logger.info("Index does not support listing ids; deleting by metadata filter")
        try:
            self.index.delete(
                namespace=namespace,
                filter={"document_id": {"$eq": str(document_id)}},
            )
        except NotFoundException:
            return


pinecone_store = PineconeStore()
