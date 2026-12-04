from library.loans import find_loan


class LoanRoutes:
    prefix = "/loans"

    def show(self, request, loan_id):
        loan = find_loan(loan_id)
        if loan is None or loan["member_id"] != request.user["member_id"]:
            return {"error": "ödünç bulunamadı"}, 404
        return loan
