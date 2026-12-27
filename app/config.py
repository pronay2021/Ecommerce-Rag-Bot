import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# --- API ---
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
CHAT_MODEL = "gpt-4o-mini"
EMBEDDING_MODEL = "text-embedding-3-small"

# --- Paths ---
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
PRODUCTS_FILE = DATA_DIR / "products.xlsx"
KNOWLEDGE_PDF = DATA_DIR / "knowledge.pdf"
SESSIONS_DB = DATA_DIR / "sessions.db"

VECTORSTORE_DIR = BASE_DIR / "vectorstore" / "faiss_index"

# --- RAG settings ---
CHUNK_SIZE = 500
CHUNK_OVERLAP = 80
TOP_K_RESULTS = 3

# --- Product search ---
MAX_PRODUCT_RESULTS = 5

# --- Conversation settings ---
MAX_HISTORY_MESSAGES = 12
MAX_TOOL_ROUNDS = 4
