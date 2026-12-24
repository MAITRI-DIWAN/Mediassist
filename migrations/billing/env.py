from migrations._env_common import run
from services.billing.models import Base

run(Base.metadata, "BILLING_DATABASE_URL")
