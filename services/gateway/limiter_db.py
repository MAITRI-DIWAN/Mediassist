"""Rate limiter whose counters live in the gateway database, so every worker process and replica shares them.
Same interface as auth.RateLimiter: allowed(key) -> (ok, retry_after_seconds), record_failure(key), reset(key)."""
import time

from sqlalchemy import delete, func, insert, select

from services.gateway.models import RateHitRow


class DbRateLimiter:
    def __init__(self, bucket: str, max_attempts: int, window_seconds: int, engine_getter, clock=time.time):
        self.bucket, self.max, self.window = bucket[:32], max_attempts, window_seconds
        self._engine, self._clock = engine_getter, clock

    def _purge(self, conn, key: str | None = None) -> None:
        q = delete(RateHitRow).where(RateHitRow.bucket == self.bucket, RateHitRow.at <= self._clock() - self.window)
        conn.execute(q if key is None else q.where(RateHitRow.key == key[:320]))

    def allowed(self, key: str) -> tuple[bool, int]:
        key = key[:320]
        with self._engine().begin() as conn:
            self._purge(conn, key)
            n, oldest = conn.execute(select(func.count(), func.min(RateHitRow.at))
                                     .where(RateHitRow.bucket == self.bucket, RateHitRow.key == key)).one()
        if n < self.max:
            return True, 0
        return False, max(1, int(self.window - (self._clock() - oldest)) + 1)

    def record_failure(self, key: str) -> None:
        with self._engine().begin() as conn:
            self._purge(conn)  # keeps the table small: drops every expired row of this bucket
            conn.execute(insert(RateHitRow).values(bucket=self.bucket, key=key[:320], at=self._clock()))

    def reset(self, key: str) -> None:
        with self._engine().begin() as conn:
            conn.execute(delete(RateHitRow).where(RateHitRow.bucket == self.bucket, RateHitRow.key == key[:320]))
