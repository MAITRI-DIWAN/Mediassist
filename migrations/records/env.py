from migrations._env_common import run
from services.records.models import Base

run(Base.metadata, "RECORDS_DATABASE_URL")
