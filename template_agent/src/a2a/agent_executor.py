"""A2A agent executor that bridges A2A protocol requests to the template agent."""

import contextvars
import logging

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.utils import new_agent_text_message

from template_agent.src.core.manager import AgentManager
from template_agent.src.schema import StreamRequest

logger = logging.getLogger(__name__)

# Stores the Bearer token from the incoming A2A HTTP request so the executor
# can forward it to the MCP server.  Set by BearerTokenMiddleware in server.py.
a2a_bearer_token: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "a2a_bearer_token", default=None
)


class TemplateAgentExecutor(AgentExecutor):
    """Executor that routes A2A requests to the template agent's AgentManager."""

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """Execute an A2A request by forwarding it to the template agent."""
        query = context.get_user_input()
        token = a2a_bearer_token.get()
        logger.info("Executing A2A request for query: %s", query)
        logger.info("Bearer token present: %s", "Yes" if token else "No")

        agent_manager = AgentManager(redhat_sso_token=token)
        request = StreamRequest(message=query, stream_tokens=False)

        result_parts = []
        async for event in agent_manager.stream_response(request):
            event_type = event.get("type")
            if event_type == "message":
                content = event.get("content", {})
                if content.get("type") == "ai" and content.get("content"):
                    result_parts.append(content["content"])
            elif event_type == "error":
                error_msg = event.get("content", {}).get("message", "Unknown error")
                result_parts.append(f"Error: {error_msg}")

        result = result_parts[-1] if result_parts else "No response generated."
        await event_queue.enqueue_event(new_agent_text_message(result))

    async def cancel(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """Cancel a running A2A request."""
        raise Exception("cancel not supported")
