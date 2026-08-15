from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr

from app import session_manager
from app.tools import get_chat_response

app = FastAPI(title="E-commerce RAG Chatbot")


class StartSessionRequest(BaseModel):
    email: EmailStr


class StartSessionResponse(BaseModel):
    session_id: str


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    reply: str


@app.post("/start-session", response_model=StartSessionResponse)
def start_session(payload: StartSessionRequest):
    session_id = session_manager.create_session(email=payload.email)
    return StartSessionResponse(session_id=session_id)


@app.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest):
    session = session_manager.get_session(payload.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found. Start a new session first.")

    history = session_manager.get_history(payload.session_id)
    reply = get_chat_response(history=history, user_message=payload.message)

    session_manager.append_message(payload.session_id, "user", payload.message)
    session_manager.append_message(payload.session_id, "assistant", reply)

    return ChatResponse(reply=reply)


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def serve_frontend():
    return FileResponse("static/index.html")
