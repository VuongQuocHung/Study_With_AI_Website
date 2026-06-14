"""Factory for instantiating the correct vector database backend.

Reads ``config.vectordb.provider`` and returns the matching singleton
:class:`AbstractVectorDB` implementation.
"""

from __future__ import annotations

from content.core.config import Config
from content.vectordb.base import AbstractVectorDB


class VectorDBFactory:
    """Creates and returns the vector DB backend specified in configuration.

    Supported provider values:
        - ``"qdrant_cloud"`` → :class:`QdrantCloudDB`
        - ``"qdrant_docker"`` → :class:`QdrantDockerDB`
        - ``"chroma"`` → :class:`ChromaDB`
        - ``"weaviate"`` → :class:`WeaviateDB`

    Usage::

        db = VectorDBFactory.create(config)
        db.upsert(chunks, embeddings)
    """

    @staticmethod
    def create(config: Config) -> AbstractVectorDB:
        """Instantiate the vector DB backend from configuration.

        Reads ``config.vectordb.provider`` and returns the corresponding
        singleton client.

        Args:
            config: The application configuration singleton.

        Returns:
            An :class:`AbstractVectorDB` implementation.

        Raises:
            UnsupportedVectorDBError: If the provider value is not
                recognised.
        """
        ...
