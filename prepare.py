import truststore
truststore.inject_into_ssl()

import os
from pathlib import Path

from dotenv import load_dotenv
from llama_index.core import SimpleDirectoryReader, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import MarkdownNodeParser, SentenceSplitter
from llama_index.embeddings.cohere import CohereEmbedding
from llama_index.vector_stores.pinecone import PineconeVectorStore
from pinecone import Pinecone

load_dotenv()

DATA_DIR = Path("data")
INDEX_NAME = "first"
NAMESPACE = "md-docs"

# metadata that is useful to keep, but should not affect the embedding
EXCLUDED_FROM_EMBED = ["file_path", "file_type", "file_size", "creation_date", "last_modified_date"]


# ---------- Loading ----------
def load_documents():
    documents = []
    for tool_dir in DATA_DIR.iterdir():
        if not tool_dir.is_dir():
            continue
        if not list(tool_dir.rglob("*.md")):
            print(f"skip {tool_dir.name}: no md files")
            continue

        reader = SimpleDirectoryReader(
            input_dir=str(tool_dir),
            recursive=True,
            required_exts=[".md"],
        )
        docs = reader.load_data()

        for doc in docs:
            doc.metadata["tool"] = tool_dir.name
            doc.excluded_embed_metadata_keys = EXCLUDED_FROM_EMBED

        print(f"{tool_dir.name}: {len(docs)} documents")
        documents.extend(docs)
    return documents


# ---------- Chunking ----------
def chunk_documents(documents):
    # 1. split by markdown headings -> adds "header_path" metadata (the section title)
    md_parser = MarkdownNodeParser()
    nodes = md_parser.get_nodes_from_documents(documents, show_progress=True)

    # 2. sections that are still too long are split again by size
    splitter = SentenceSplitter(chunk_size=500, chunk_overlap=50)
    nodes = splitter(nodes)
    return nodes


# ---------- Embedding + Indexing (Pinecone) ----------
def build_index(nodes):
    embed_model = CohereEmbedding(
        api_key=os.environ["COHERE_API_KEY"],
        model_name="embed-multilingual-v3.0",
        input_type="search_document",
    )

    pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
    pinecone_index = pc.Index(INDEX_NAME)

    # clear old vectors so re-running does not create duplicates
    try:
        pinecone_index.delete(delete_all=True, namespace=NAMESPACE)
    except Exception:
        pass  # namespace does not exist yet (first run)

    vector_store = PineconeVectorStore(pinecone_index=pinecone_index, namespace=NAMESPACE)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    index = VectorStoreIndex(
        nodes,
        storage_context=storage_context,
        embed_model=embed_model,
        show_progress=True,
    )
    return index


if __name__ == "__main__":
    documents = load_documents()
    nodes = chunk_documents(documents)
    print(f"total nodes: {len(nodes)}")

    if nodes:
        print(nodes[0].metadata)
        print(nodes[0].text[:300])

    if not os.getenv("COHERE_API_KEY"):
        print("\nCOHERE_API_KEY is missing in .env - stopping before embedding.")
    else:
        build_index(nodes)
        print(f"\nsaved {len(nodes)} nodes to Pinecone index '{INDEX_NAME}', namespace '{NAMESPACE}'")