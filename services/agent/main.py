"""Agent service: orchestrator + specialist agents behind POST /chat.
Run: python -m uvicorn services.agent.main:app --port 8001
Reached only through the gateway (internal token + forwarded patient identity).
"""
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from common.http import require_internal, require_patient
from services.agent.bot import build_bot
from services.agent.core.session import SessionStore, chat_turn


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


class ChatOut(BaseModel):
    session_id: str
    agent: str
    reply: str
    handoff_to_human: bool
    awaiting_confirmation: bool
    data: dict


def create_app(bot=None, sessions: SessionStore | None = None) -> FastAPI:
    app = FastAPI(title="MediAssist Agent Service", version="0.1.0")
    app.state.bot = bot            # built lazily so importing the app never needs an LLM
    app.state.sessions = sessions or SessionStore()

    def get_bot(request: Request):
        if request.app.state.bot is None:
            request.app.state.bot = build_bot()
        return request.app.state.bot

    @app.get("/health")
    def health():
        return {"service": "agent", "status": "ok"}

    @app.post("/chat", response_model=ChatOut, dependencies=[Depends(require_internal)])
    def chat(body: ChatIn, request: Request, patient_id: str = Depends(require_patient)):
        message = body.message.strip()
        if not message:
            raise HTTPException(422, "Message is empty.")

        sess = request.app.state.sessions.get(body.session_id)
        if sess is not None and sess.patient_id != patient_id:
            raise HTTPException(403, "Session belongs to a different patient.")  # no cross-patient reuse
        if sess is None:
            sess = request.app.state.sessions.create(patient_id)

        res = chat_turn(get_bot(request), sess, message)  # sync endpoint -> runs in a worker thread
        return ChatOut(
            session_id=sess.id,
            agent=res.agent,
            reply=res.reply,
            handoff_to_human=res.handoff_to_human,
            awaiting_confirmation=res.pending is not None,
            data=res.data,
        )

    return app


app = create_app()
