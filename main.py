import logging

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from openai import OpenAIError
from pydantic import BaseModel, EmailStr, Field

from app import session_manager
from app.tools import get_chat_response

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="E-commerce RAG Chatbot")


class StartSessionRequest(BaseModel):
    email: EmailStr


class StartSessionResponse(BaseModel):
    session_id: str


class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=1000)


class ChatResponse(BaseModel):
    reply: str


@app.post("/start-session", response_model=StartSessionResponse)
def start_session(payload: StartSessionRequest):
    session_id = session_manager.create_session(email=payload.email)
    return StartSessionResponse(session_id=session_id)


@app.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    if not session_manager.session_exists(payload.session_id):
        raise HTTPException(status_code=404, detail="Session not found. Start a new session first.")

    history = session_manager.get_history(payload.session_id)
    try:
        reply = get_chat_response(history=history, user_message=payload.message)
    except OpenAIError:
        logger.exception("OpenAI request failed")
        raise HTTPException(status_code=503, detail="The assistant is unavailable right now. Please try again.")

    session_manager.append_message(payload.session_id, "user", payload.message)
    session_manager.append_message(payload.session_id, "assistant", reply)

    return ChatResponse(reply=reply)


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def serve_frontend():
    return FileResponse("static/index.html")
