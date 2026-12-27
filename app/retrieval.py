import pandas as pd
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings

from app.config import (
    PRODUCTS_FILE, KNOWLEDGE_PDF, VECTORSTORE_DIR,
    CHUNK_SIZE, CHUNK_OVERLAP, TOP_K_RESULTS, MAX_PRODUCT_RESULTS,
    EMBEDDING_MODEL, OPENAI_API_KEY,
)


class ProductRetriever:
    """
    Structured search over the product catalog.
    Backed by pandas for this demo; in production this would be replaced with
    a MongoDB/PostgreSQL query behind the same `search()` method signature.
    """

    def __init__(self):
        self.df = pd.read_excel(PRODUCTS_FILE)
        for col in ["category", "brand", "color", "size", "is_available"]:
            self.df[col] = self.df[col].astype(str)

        # All the text a keyword can match, in lowercase.
        self.search_text = (
            self.df["product_name"] + " " + self.df["category"] + " " + self.df["description"]
        ).str.lower()

    def values(self, column: str) -> list[str]:
        """Distinct values of a column, used to tell the model which filters are valid."""
        return sorted(self.df[column].unique())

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
        sort_by: str | None = None,
    ) -> dict:
        """
        Returns the total number of matches and the first few products.
        The list is capped so a broad query doesn't fill the model's context.
        """
        result = self.df

        if keyword:
            # Every word must appear, in any order. The trailing "s" is dropped
            # so that "jackets" also finds "jacket".
            for word in keyword.lower().split():
                matches = self.search_text.str.contains(word.rstrip("s"), regex=False)
                result = result[matches.loc[result.index]]

        for column, value in [("category", category), ("brand", brand), ("color", color), ("size", size)]:
            if value:
                result = result[result[column].str.lower() == value.lower()]

        if min_price is not None:
            result = result[result["price"] >= min_price]

        if max_price is not None:
            result = result[result["price"] <= max_price]

        if in_stock_only:
            result = result[result["is_available"].str.lower() == "yes"]

        # Sort before capping, otherwise "cheapest" could be cut off.
        if sort_by in ("price_asc", "price_desc"):
            result = result.sort_values("price", ascending=sort_by == "price_asc")

        return {
            "total_matches": len(result),
            "products": result.head(MAX_PRODUCT_RESULTS).to_dict(orient="records"),
        }


class FAQRetriever:
    """Semantic search over the store's FAQ document."""

    def __init__(self):
        self.vectorstore = None     # Loaded on the first search.

    def _load_or_build_index(self) -> FAISS:
        # The length check downloads a tokenizer file first. Our chunks are short, so skip it.
        embeddings = OpenAIEmbeddings(
            model=EMBEDDING_MODEL,
            api_key=OPENAI_API_KEY,
            check_embedding_ctx_length=False,
            timeout=30,
        )

        if (VECTORSTORE_DIR / "index.faiss").exists():
            # Safe here because we only ever load an index this app created.
            return FAISS.load_local(
                str(VECTORSTORE_DIR),
                embeddings,
                allow_dangerous_deserialization=True,
            )

        documents = PyPDFLoader(str(KNOWLEDGE_PDF)).load()
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
        )
        chunks = splitter.split_documents(documents)

        vectorstore = FAISS.from_documents(chunks, embeddings)
        vectorstore.save_local(str(VECTORSTORE_DIR))
        return vectorstore

    def search(self, query: str, k: int = TOP_K_RESULTS) -> list[str]:
        """Returns the top-k most relevant chunks of text for the query."""
        if self.vectorstore is None:
            self.vectorstore = self._load_or_build_index()

        results = self.vectorstore.similarity_search(query, k=k)
        return [doc.page_content for doc in results]
