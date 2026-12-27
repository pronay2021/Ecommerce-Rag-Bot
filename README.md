# E-commerce RAG Chatbot

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?logo=langchain&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

A customer support chatbot for an online store. It answers questions about products and store policies in one conversation, using OpenAI function calling to choose between a structured product search and a semantic FAQ search.

<p align="center">
  <img src="docs/screenshot.png" width="400" alt="Chat window answering questions about shoes and payment methods">
</p>

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Getting Started](#getting-started)
- [Example Questions](#example-questions)
- [API Reference](#api-reference)
- [Configuration](#configuration)
- [Project Structure](#project-structure)
- [Limitations](#limitations)
- [Author](#author)

## Features

- **Product search** by keyword, category, brand, color, size, price and stock, with sorting by price
- **FAQ search** over a PDF of store policies, using embeddings and FAISS
- **Multiple tools per message**, so one question can cover a product and a policy
- **Multi-step tool calling**: the model can search again if the first search finds nothing
- **Conversation memory** for follow-up questions, stored in SQLite
- **Web chat interface** with formatted replies

## Tech Stack

| Layer | Technology |
|:---:|:---:|
| Backend | Python, FastAPI, Pydantic |
| LLM | OpenAI `gpt-4o-mini` with function calling |
| Embeddings | OpenAI `text-embedding-3-small` |
| Vector search | FAISS, LangChain |
| Product search | Pandas |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript |
| Deployment | Docker |

## Architecture

```mermaid
flowchart LR
    U[Customer] <--> API[FastAPI]
    API <--> DB[(SQLite<br>chat history)]
    API <--> LLM[gpt-4o-mini]
    LLM <-->|search_products| P[Product catalog<br>Pandas filters]
    LLM <-->|search_faq| F[Store FAQ<br>FAISS vector search]
```

1. The customer's message is sent to the model together with the recent chat history.
2. The model decides which tools it needs: product search, FAQ search, both or neither.
3. The backend runs the tools and returns the results to the model.
4. The model answers, or searches again if it needs more information (up to 4 rounds).

**Why two kinds of search?** Product questions contain exact conditions such as "under 3000 BDT" or "size 42", so they use filters. Policy questions can be worded in many ways, so they use semantic search.

## Getting Started

### Prerequisites

- An [OpenAI API key](https://platform.openai.com/api-keys)
- Docker, or Python 3.12

### Installation

```bash
git clone https://github.com/pronay2021/Ecommerce-Rag-Bot.git
cd Ecommerce-Rag-Bot
cp .env.example .env
```

Open `.env` and add your OpenAI API key.

### Run with Docker

```bash
docker build -t ecommerce-rag-bot .
docker run --rm --env-file .env -p 8000:8000 ecommerce-rag-bot
```

### Run with Python

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Then open http://localhost:8000.

## Example Questions

| Question | Tools used |
|---|---|
| What is the cheapest pair of Nike shoes? | Product search |
| Are you open on Friday? | FAQ search |
| How much is the Puma Smash V2, and does it have a warranty? | Both |

## API Reference

Interactive documentation is available at http://localhost:8000/docs while the app is running.

### `POST /start-session`

Creates a chat session.

```json
{ "email": "customer@example.com" }
```

Response:

```json
{ "session_id": "07af6c8f-0b5b-454d-8149-dd89f6a24ff0" }
```

### `POST /chat`

Sends a message and returns the reply.

```json
{ "session_id": "07af6c8f-0b5b-454d-8149-dd89f6a24ff0", "message": "Are you open on Friday?" }
```

Response:

```json
{ "reply": "We're closed on Fridays. Our store hours are 10:00 AM to 9:00 PM, Saturday to Thursday." }
```

| Status | Meaning |
|---|---|
| `404` | The session does not exist |
| `422` | Invalid email, or a message that is empty or over 1000 characters |
| `503` | The OpenAI API is unavailable |

## Configuration

The API key is read from `.env`. Other settings are in `app/config.py`:

| Setting | Default | Description |
|---|---|---|
| `CHAT_MODEL` | `gpt-4o-mini` | Model that answers and chooses tools |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Model used for FAQ embeddings |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | 500 / 80 | How the FAQ is split, in characters |
| `TOP_K_RESULTS` | 3 | FAQ chunks returned per search |
| `MAX_PRODUCT_RESULTS` | 5 | Products returned per search |
| `MAX_HISTORY_MESSAGES` | 12 | Previous messages sent to the model |
| `MAX_TOOL_ROUNDS` | 4 | Maximum rounds of tool calls per message |

To use your own data, replace `data/products.xlsx` (keep the same columns) and `data/knowledge.pdf`, then delete the `vectorstore/` folder so the FAQ index is rebuilt.

## Project Structure

```
├── main.py                  # API endpoints
├── app/
│   ├── config.py            # Settings
│   ├── prompts.py           # System prompt
│   ├── retrieval.py         # Product search and FAQ search
│   ├── session_manager.py   # Chat history in SQLite
│   └── tools.py             # Tool definitions and tool-calling loop
├── data/                    # Sample product catalog and store FAQ
├── docs/                    # README images
├── static/index.html        # Chat interface
├── Dockerfile
└── requirements.txt
```

## Limitations

- The catalog is a sample spreadsheet loaded at startup. A real store would query its own database.
- The email address is not verified, and there is no login or rate limiting.
- With Docker, chat history is lost when the container is removed.

