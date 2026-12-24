"""Records asks the appointments service two things before a doctor may touch a patient's records: does this doctor have this
patient, and who is this doctor (name and speciality, so a visit note is signed by the real doctor, not by the request)."""
import httpx

from common.config import APPOINTMENTS_TIMEOUT, APPOINTMENTS_URL
from common.http import internal_headers


class LookupUnavailable(Exception):
    pass


class AppointmentsLookup:
    def __init__(self, http: httpx.Client | None = None):
        self._http = http or httpx.Client(base_url=APPOINTMENTS_URL, timeout=APPOINTMENTS_TIMEOUT)

    def _get(self, path: str, **params):
        try:
            r = self._http.get(path, params=params, headers=internal_headers())
        except httpx.HTTPError:
            raise LookupUnavailable from None
        if r.status_code == 404:
            return None
        if r.status_code >= 400:
            raise LookupUnavailable
        return r.json()

    def has_relationship(self, doctor_id: str, patient_id: str) -> bool:
        data = self._get("/internal/relationship", doctor_id=doctor_id, patient_id=patient_id)
        return bool(data and data.get("has_relationship"))

    def doctor(self, doctor_id: str) -> dict | None:
        d = self._get(f"/doctors/{doctor_id}")
        return None if d is None else {"name": d["name"], "specialty": d.get("specialty_name", d["specialty"])}
