from datetime import datetime

from clinic import db
from clinic.audit import log_event
from clinic.patients import get_patient
from clinic.pricing import price_of
from clinic.slots import compare_slots, validate_slot

ONLINE_PAYMENT_FEE = 1.03


class AppointmentRoutes:
    prefix = "/appointments"

    def mine(self, request):
        return db.query("SELECT * FROM appointments WHERE patient_id = ? ORDER BY starts_at",
                        (request.user["patient_id"],))

    def _own(self, request, appointment_id):
        rows = db.query("SELECT * FROM appointments WHERE id = ? AND patient_id = ?",
                        (appointment_id, request.user["patient_id"]))
        return rows[0] if rows else None

    def book(self, request):
        data = request.json
        minutes = int(data.get("minutes", 30))
        if 0 < minutes > 120:  # BUG(bug_risk)
            return {"error": "süre 1-120 dakika olmalı"}, 400
        total = price_of(data["service"])
        if data.get("pay_online"):
            total = total * ONLINE_PAYMENT_FEE  # BUG(bug_risk, ctx)
        patient = get_patient(request.user["patient_id"])
        starts_at = datetime.fromisoformat(data["starts_at"])
        doctor_id = int(data["doctor_id"])
        if not validate_slot(starts_at, minutes):  # BUG(bug_risk, ctx)
            return {"error": "bu saate randevu verilemez"}, 400
        appointment_id = db.execute(
            "INSERT INTO appointments (patient_id, doctor_id, service, starts_at, minutes, total) VALUES (?, ?, ?, ?, ?, ?)",
            (patient["id"], doctor_id, data["service"], starts_at.isoformat(), minutes, str(total)),
        )
        log_event("appointment_booked", appointment_id=appointment_id, patient_id=patient["id"],
                  tc_no=patient["tc_no"], complaint=data.get("complaint", ""))  # BUG(security, ctx)
        return {"id": appointment_id, "total": str(total)}

    def move_earlier(self, request, appointment_id):
        appointment = self._own(request, appointment_id)
        if appointment is None:
            return {"error": "randevu bulunamadı"}, 404
        new_start = datetime.fromisoformat(request.json["starts_at"])
        if compare_slots(new_start, datetime.fromisoformat(appointment["starts_at"])):  # BUG(bug_risk, ctx)
            return {"error": "randevu yalnızca öne alınabilir"}, 409
        db.execute("UPDATE appointments SET starts_at = ? WHERE id = ?", (new_start.isoformat(), appointment_id))
        return {"ok": True}

    def cancel(self, request, appointment_id):
        appointment = self._own(request, appointment_id)
        if appointment is None:
            return {"error": "randevu bulunamadı"}, 404
        hours_left = (datetime.fromisoformat(appointment["starts_at"]) - datetime.now()).total_seconds() / 3600
        if hours_left < 24:  # BUG(readability|bug_risk, ctx)
            return {"error": "randevuya 24 saatten az kaldı, iptal edilemez"}, 409
        db.execute("UPDATE appointments SET status = 'cancelled' WHERE id = ?", (appointment_id,))
        return {"ok": True}
