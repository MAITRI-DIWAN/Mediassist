from migrations._env_common import run
from services.gateway.models import Base

run(Base.metadata, "GATEWAY_DATABASE_URL")
