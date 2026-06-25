from backend.routes.auth import router as auth_router
from backend.routes.chat import router as chat_router
from backend.routes.agents import router as agents_router
from backend.routes.documents import router as documents_router
from backend.routes.tasks import router as tasks_router
from backend.routes.evaluation import router as evaluation_router

__all__ = ["auth_router", "chat_router", "agents_router", "documents_router", "tasks_router", "evaluation_router"]
