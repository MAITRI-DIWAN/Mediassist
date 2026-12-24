"""Shared Alembic environment for both service databases."""
from alembic import context
from sqlalchemy import create_engine, pool

from common import config as app_config


def run(metadata, url_setting: str) -> None:
    cfg = context.config
    if cfg.config_file_name is not None:
        from logging.config import fileConfig
        fileConfig(cfg.config_file_name, disable_existing_loggers=False)
    url = context.get_x_argument(as_dictionary=True).get("url") or getattr(app_config, url_setting)

    if context.is_offline_mode():
        context.configure(url=url, target_metadata=metadata, literal_binds=True, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=metadata, compare_type=True,
                          render_as_batch=url.startswith("sqlite"))
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
