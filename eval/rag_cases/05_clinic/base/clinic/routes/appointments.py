from clinic import db


class AppointmentRoutes:
    prefix = "/appointments"

    def mine(self, request):
        return db.query("SELECT * FROM appointments WHERE patient_id = ? ORDER BY starts_at",
                        (request.user["patient_id"],))
