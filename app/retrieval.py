import pandas as pd
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings

from app.config import (
    PRODUCTS_FILE, KNOWLEDGE_PDF, VECTORSTORE_DIR,
    CHUNK_SIZE, CHUNK_OVERLAP, TOP_K_RESULTS,
    EMBEDDING_MODEL, OPENAI_API_KEY,
)


class ProductRetriever:
    """
    Structured search over the product catalog.
    Backed by pandas for this demo; in production this would be replaced with
    a MongoDB/PostgreSQL query behind the same `search()` method signature.
    """

    def __init__(self):             # Normalizing text columns for case-insensitive matching.
        self.df = pd.read_excel(PRODUCTS_FILE)
        for col in ["category", "brand", "color", "size", "is_available"]:
            self.df[col] = self.df[col].astype(str)

    def search(
        self,
        keyword: str | None = None,
        category: str | None = None,
        brand: str | None = None,
        color: str | None = None,
        size: str | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        in_stock_only: bool = False,
    ) -> list[dict]:
        
        result = self.df.copy()

        if keyword:
            keyword_lower = keyword.lower()
            mask = (
                result["product_name"].str.lower().str.contains(keyword_lower)
                | result["description"].str.lower().str.contains(keyword_lower)
            )
            result = result[mask]

        if category:
            result = result[result["category"].str.lower() == category.lower()]

        if brand:
            result = result[result["brand"].str.lower() == brand.lower()]

        if color:
            result = result[result["color"].str.lower() == color.lower()]

        if size:
            result = result[result["size"].str.lower() == size.lower()]

        if min_price is not None:
            result = result[result["price"] >= min_price]

        if max_price is not None:
            result = result[result["price"] <= max_price]

        if in_stock_only:
            result = result[result["is_available"].str.lower() == "yes"]

        return result.to_dict(orient="records")


class FAQRetriever:

    def __init__(self):
        self.embeddings = OpenAIEmbeddings(
            model=EMBEDDING_MODEL, api_key=OPENAI_API_KEY
        )
        self.vectorstore = self._load_or_build_index()

    def _load_or_build_index(self) -> FAISS:
        index_file = VECTORSTORE_DIR / "index.faiss"

        if index_file.exists():
            return FAISS.load_local(
                str(VECTORSTORE_DIR),
                self.embeddings,
                allow_dangerous_deserialization=True,
            )

        loader = PyPDFLoader(str(KNOWLEDGE_PDF))
        documents = loader.load()

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
        )
        chunks = splitter.split_documents(documents)

        vectorstore = FAISS.from_documents(chunks, self.embeddings)
        VECTORSTORE_DIR.parent.mkdir(parents=True, exist_ok=True)
        vectorstore.save_local(str(VECTORSTORE_DIR))
        return vectorstore

    def search(self, query: str, k: int = TOP_K_RESULTS) -> list[str]:
        """Returns the top-k most relevant chunks of text for the query."""
        results = self.vectorstore.similarity_search(query, k=k)
        return [doc.page_content for doc in results]
