from clinic import db


def get_patient(patient_id):
    rows = db.query("SELECT * FROM patients WHERE id = ?", (patient_id,))
    return rows[0] if rows else None
