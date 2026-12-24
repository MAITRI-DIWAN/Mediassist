from migrations._env_common import run
from services.appointments.models import Base

run(Base.metadata, "APPOINTMENTS_DATABASE_URL")
