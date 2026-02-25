"""A2A protocol server configuration and application factory."""

from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentSkill
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from template_agent.src.a2a.agent_executor import (
    TemplateAgentExecutor,
    a2a_bearer_token,
)
from template_agent.src.settings import settings
from template_agent.utils.pylogger import get_python_logger

logger = get_python_logger(settings.PYTHON_LOG_LEVEL)


class BearerTokenMiddleware(BaseHTTPMiddleware):
    """Extract the Bearer token from incoming A2A requests.

    Stores the token in a context variable so the executor can forward it
    to the MCP server.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Store the Authorization Bearer token and forward the request."""
        token: str | None = None
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]

        reset_token = a2a_bearer_token.set(token)
        try:
            return await call_next(request)
        finally:
            a2a_bearer_token.reset(reset_token)


def build_agent_card() -> AgentCard:
    """Build the A2A agent card from settings."""
    skills = [
        AgentSkill(
            id=settings.A2A_SKILL_ID,
            name=settings.A2A_SKILL_NAME,
            description=settings.A2A_SKILL_DESCRIPTION,
            tags=["agent", "general"],
            examples=["Process this request", "Help me with a task"],
        ),
    ]

    return AgentCard(
        name=settings.A2A_AGENT_NAME,
        description=settings.A2A_AGENT_DESCRIPTION,
        url=settings.A2A_AGENT_URL,
        version=settings.A2A_AGENT_VERSION,
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        capabilities=AgentCapabilities(streaming=False),
        skills=skills,
    )


def create_a2a_app() -> ASGIApp:
    """Create and configure the A2A Starlette application."""
    agent_card = build_agent_card()

    request_handler = DefaultRequestHandler(
        agent_executor=TemplateAgentExecutor(),
        task_store=InMemoryTaskStore(),
    )

    server = A2AStarletteApplication(
        agent_card=agent_card,
        http_handler=request_handler,
    )

    a2a_app = server.build()
    a2a_app.add_middleware(BearerTokenMiddleware)
    return a2a_app
