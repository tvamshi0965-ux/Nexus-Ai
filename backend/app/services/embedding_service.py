_embedding_function = None


def get_embedding_function():
    global _embedding_function
    if _embedding_function is None:
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        _embedding_function = DefaultEmbeddingFunction()
    return _embedding_function
