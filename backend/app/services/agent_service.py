import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Agent

logger = structlog.get_logger()

class AgentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_agent_by_elevenlabs_id(self, elevenlabs_agent_id: str) -> Agent | None:
        logger.info("attempt_agent_lookup", elevenlabs_agent_id=elevenlabs_agent_id)
        
        stmt = select(Agent).where(Agent.elevenlabs_agent_id == elevenlabs_agent_id)
        result = await self.session.execute(stmt)
        agent = result.scalar_one_or_none()
        
        if agent:
            logger.info("agent_found", agent_id=str(agent.id), organization_id=str(agent.organization_id))
            return agent
            
        logger.warning("agent_not_found", elevenlabs_agent_id=elevenlabs_agent_id)
        return None
