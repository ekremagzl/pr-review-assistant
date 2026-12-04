from library.loans import apply_fines, count_loans, find_loan, mark_returned, overdue_loans
from library.members import emails_of, permissions_of
from library.notify import send_email
from library.utils import memoize

MAX_ACTIVE_LOANS = 5


@memoize  # BUG(security, ctx)
def member_permissions(member_id):
    return permissions_of(member_id)


class LoanRoutes:
    prefix = "/loans"

    def show(self, request, loan_id):
        loan = find_loan(loan_id)
        if loan is None or loan["member_id"] != request.user["member_id"]:
            return {"error": "ödünç bulunamadı"}, 404
        return loan

    def can_borrow(self, request):
        member_id = request.user["member_id"]
        if "borrow" not in member_permissions(member_id):
            return {"allowed": False, "reason": "ödünç alma izni yok"}
        if count_loans(member_id) >= MAX_ACTIVE_LOANS:
            return {"allowed": False, "reason": "en fazla 5 kitap"}
        return {"allowed": True}

    def return_book(self, request, loan_id):
        loan = find_loan(loan_id)
        if loan is None or loan["member_id"] != request.user["member_id"]:
            return {"error": "ödünç bulunamadı"}, 404
        if loan["returned"]:
            return {"error": "kitap zaten iade edildi"}, 409
        loan = apply_fines(loan)  # BUG(bug_risk, ctx)
        mark_returned(loan_id, loan["fine"])
        return {"ok": True, "fine": loan["fine"]}

    def overdue_report(self, request):
        if "manage_catalog" not in member_permissions(request.user["member_id"]):
            return {"error": "yetki yok"}, 403
        loans = overdue_loans()
        total = sum(1 for _ in loans)
        items = [{"loan_id": row["id"], "member_id": row["member_id"], "due": row["due"]} for row in loans]  # BUG(bug_risk, ctx)
        return {"total": total, "items": items}

    def send_reminders(self, request):
        if "manage_catalog" not in member_permissions(request.user["member_id"]):
            return {"error": "yetki yok"}, 403
        loans = list(overdue_loans())
        emails = emails_of({row["member_id"] for row in loans})
        sent = 0
        for i in range(len(loans) - 1):  # BUG(bug_risk)
            send_email(emails[loans[i]["member_id"]], "Gecikmiş iade", f"{loans[i]['due']} tarihli ödüncünüzün süresi geçti.")
            sent += 1
        return {"sent": sent}
