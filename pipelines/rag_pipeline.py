"""
RAG Pipeline — Retrieval-Augmented Generation.

Architecture:
  Documents → Chunk → Embed → Store (vector DB)
  Query → Embed → Search → Retrieve → LLM → Answer

Uses: LlamaIndex + Chroma (local) or Pinecone (cloud).
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


# ── Chroma (local dev) ────────────────────────────────────────────────────────
def build_chroma_index(docs_dir: str):
    """Index a directory of documents into a local Chroma vector store."""
    from llama_index.core import SimpleDirectoryReader, VectorStoreIndex
    from llama_index.vector_stores.chroma import ChromaVectorStore
    from llama_index.core import StorageContext
    import chromadb

    chroma_client = chromadb.PersistentClient(path="/tmp/chroma_rag")
    collection = chroma_client.get_or_create_collection("docs")
    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    documents = SimpleDirectoryReader(docs_dir).load_data()
    index = VectorStoreIndex.from_documents(documents, storage_context=storage_context)
    print(f"Indexed {len(documents)} documents.")
    return index


def query_chroma(index, question: str, top_k: int = 5) -> str:
    """Query the Chroma index and return an answer."""
    engine = index.as_query_engine(similarity_top_k=top_k)
    response = engine.query(question)
    return str(response)


# ── Pinecone (production cloud scale) ────────────────────────────────────────
def build_pinecone_index(docs_dir: str, index_name: str = "agent-docs"):
    """Index documents into Pinecone for production scale."""
    from llama_index.core import SimpleDirectoryReader, VectorStoreIndex
    from llama_index.vector_stores.pinecone import PineconeVectorStore
    from llama_index.core import StorageContext
    from pinecone import Pinecone, ServerlessSpec

    pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
    if index_name not in pc.list_indexes().names():
        pc.create_index(
            name=index_name,
            dimension=1536,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
    pinecone_index = pc.Index(index_name)
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    documents = SimpleDirectoryReader(docs_dir).load_data()
    index = VectorStoreIndex.from_documents(documents, storage_context=storage_context)
    return index


# ── Advanced RAG: Hybrid search + reranking ───────────────────────────────────
def build_hybrid_rag(docs_dir: str):
    """
    Hybrid RAG: combine dense (semantic) + sparse (BM25) retrieval,
    then rerank with Cohere for better precision.
    """
    from llama_index.core import SimpleDirectoryReader, VectorStoreIndex
    from llama_index.retrievers.bm25 import BM25Retriever
    from llama_index.core.retrievers import QueryFusionRetriever
    from llama_index.core.query_engine import RetrieverQueryEngine
    from llama_index.postprocessor.cohere_rerank import CohereRerank

    documents = SimpleDirectoryReader(docs_dir).load_data()
    index = VectorStoreIndex.from_documents(documents)

    vector_retriever = index.as_retriever(similarity_top_k=10)
    bm25_retriever = BM25Retriever.from_defaults(index=index, similarity_top_k=10)

    hybrid_retriever = QueryFusionRetriever(
        retrievers=[vector_retriever, bm25_retriever],
        similarity_top_k=5,
        num_queries=3,
        mode="reciprocal_rerank",
    )

    reranker = CohereRerank(api_key=os.environ.get("COHERE_API_KEY", ""), top_n=3)
    engine = RetrieverQueryEngine.from_args(hybrid_retriever, node_postprocessors=[reranker])
    return engine


# ── CLI demo ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    docs_path = sys.argv[1] if len(sys.argv) > 1 else "./docs"
    question = sys.argv[2] if len(sys.argv) > 2 else "What is this document about?"

    if not Path(docs_path).exists():
        Path(docs_path).mkdir(parents=True)
        (Path(docs_path) / "sample.txt").write_text(
            "This is a sample document about AI agents, RAG pipelines, and LLMs."
        )

    index = build_chroma_index(docs_path)
    answer = query_chroma(index, question)
    print(f"\nQ: {question}\nA: {answer}")
