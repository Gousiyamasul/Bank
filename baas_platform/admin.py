from django.contrib import admin
from .models import (
    Bank, CustomerProfile, Account, Beneficiary, Transaction,
    BalanceCheckLog, TransactionLimitLog, BillPayment,
    FixedDeposit, LoanApplication, Dispute
)

admin.site.register(Bank)
admin.site.register(CustomerProfile)
admin.site.register(Account)
admin.site.register(Beneficiary)
admin.site.register(Transaction)
admin.site.register(BalanceCheckLog)
admin.site.register(TransactionLimitLog)
admin.site.register(BillPayment)
admin.site.register(FixedDeposit)
admin.site.register(LoanApplication)
admin.site.register(Dispute)
