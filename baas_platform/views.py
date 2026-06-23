from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils import timezone
from django.db import transaction as db_transaction
from decimal import Decimal
from datetime import date, timedelta
import random
import string

from .models import (
    Account, Bank, CustomerProfile, Beneficiary, Transaction,
    BalanceCheckLog, TransactionLimitLog, BillPayment,
    FixedDeposit, LoanApplication, Dispute
)
from django.conf import settings


BALANCE_CHECK_LIMIT = getattr(settings, 'BALANCE_CHECK_DAILY_LIMIT', 3)
TRANSACTION_DAILY_LIMIT = getattr(settings, 'TRANSACTION_DAILY_LIMIT', 10)
MAX_TRANSACTION_AMOUNT = Decimal(str(getattr(settings, 'MAX_TRANSACTION_AMOUNT', 100000.00)))


def get_today_balance_checks(user, account):
    today = timezone.now().date()
    return BalanceCheckLog.objects.filter(
        user=user,
        account=account,
        checked_at__date=today
    ).count()


def get_today_transaction_log(user):
    today = date.today()
    log, created = TransactionLimitLog.objects.get_or_create(user=user, date=today)
    return log


def generate_ref():
    return 'TXN' + ''.join(random.choices(string.digits, k=10))


def home(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return redirect('login')


def user_login(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'baas/login.html')


def user_register(request):
    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        username = request.POST.get('username')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        password = request.POST.get('password')
        password2 = request.POST.get('password2')

        if password != password2:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'baas/register.html')

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
            return render(request, 'baas/register.html')

        if CustomerProfile.objects.filter(phone=phone).exists():
            messages.error(request, 'Phone number already registered.')
            return render(request, 'baas/register.html')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        CustomerProfile.objects.create(user=user, phone=phone)

        bank = Bank.objects.filter(is_active=True).first()
        if bank:
            Account.objects.create(user=user, bank=bank, account_type='savings', balance=Decimal('10000.00'))

        messages.success(request, 'Account created successfully. Please login.')
        return redirect('login')

    return render(request, 'baas/register.html')


def user_logout(request):
    logout(request)
    return redirect('login')


@login_required
def dashboard(request):
    accounts = Account.objects.filter(user=request.user).select_related('bank')
    profile = CustomerProfile.objects.filter(user=request.user).first()
    recent_transactions = Transaction.objects.filter(
        account__user=request.user
    ).order_by('-created_at')[:5]

    today = date.today()
    txn_log = get_today_transaction_log(request.user)

    context = {
        'accounts': accounts,
        'profile': profile,
        'recent_transactions': recent_transactions,
        'txn_count_today': txn_log.count,
        'txn_limit': TRANSACTION_DAILY_LIMIT,
        'balance_check_limit': BALANCE_CHECK_LIMIT,
    }
    return render(request, 'baas/dashboard.html', context)


@login_required
def balance_enquiry(request):
    accounts = Account.objects.filter(user=request.user).select_related('bank')
    balance_info = []

    for acc in accounts:
        checks_today = get_today_balance_checks(request.user, acc)
        balance_info.append({
            'account': acc,
            'checks_today': checks_today,
            'limit': BALANCE_CHECK_LIMIT,
            'can_check': checks_today < BALANCE_CHECK_LIMIT,
        })

    if request.method == 'POST':
        account_id = request.POST.get('account_id')
        account = get_object_or_404(Account, id=account_id, user=request.user)
        checks_today = get_today_balance_checks(request.user, account)

        if checks_today >= BALANCE_CHECK_LIMIT:
            messages.error(
                request,
                f'Balance check limit reached. You can only check balance {BALANCE_CHECK_LIMIT} times per day.'
            )
            return redirect('balance_enquiry')

        BalanceCheckLog.objects.create(user=request.user, account=account)
        checks_today += 1

        context = {
            'balance_info': balance_info,
            'revealed_account': account,
            'revealed_balance': account.balance,
            'checks_used': checks_today,
            'checks_remaining': BALANCE_CHECK_LIMIT - checks_today,
        }
        return render(request, 'baas/balance_enquiry.html', context)

    return render(request, 'baas/balance_enquiry.html', {'balance_info': balance_info})


@login_required
def transaction_history(request):
    accounts = Account.objects.filter(user=request.user)
    selected_account = None
    transactions = []

    account_id = request.GET.get('account_id')
    txn_type = request.GET.get('type', '')
    from_date = request.GET.get('from_date', '')
    to_date = request.GET.get('to_date', '')

    if account_id:
        selected_account = get_object_or_404(Account, id=account_id, user=request.user)
        transactions = Transaction.objects.filter(account=selected_account)
        if txn_type:
            transactions = transactions.filter(transaction_type=txn_type)
        if from_date:
            transactions = transactions.filter(created_at__date__gte=from_date)
        if to_date:
            transactions = transactions.filter(created_at__date__lte=to_date)
        transactions = transactions.order_by('-created_at')

    context = {
        'accounts': accounts,
        'selected_account': selected_account,
        'transactions': transactions,
        'txn_type': txn_type,
        'from_date': from_date,
        'to_date': to_date,
    }
    return render(request, 'baas/transaction_history.html', context)


@login_required
def fund_transfer(request):
    accounts = Account.objects.filter(user=request.user, status='active')
    beneficiaries = Beneficiary.objects.filter(user=request.user, is_active=True)

    if request.method == 'POST':
        from_account_id = request.POST.get('from_account')
        to_account_number = request.POST.get('to_account_number')
        amount = request.POST.get('amount')
        description = request.POST.get('description', '')

        try:
            amount = Decimal(amount)
        except Exception:
            messages.error(request, 'Invalid amount.')
            return render(request, 'baas/fund_transfer.html', {'accounts': accounts, 'beneficiaries': beneficiaries})

        if amount <= 0:
            messages.error(request, 'Amount must be positive.')
            return render(request, 'baas/fund_transfer.html', {'accounts': accounts, 'beneficiaries': beneficiaries})

        if amount > MAX_TRANSACTION_AMOUNT:
            messages.error(request, f'Transaction limit exceeded. Maximum allowed is ₹{MAX_TRANSACTION_AMOUNT}.')
            return render(request, 'baas/fund_transfer.html', {'accounts': accounts, 'beneficiaries': beneficiaries})

        txn_log = get_today_transaction_log(request.user)
        if txn_log.count >= TRANSACTION_DAILY_LIMIT:
            messages.error(request, f'Daily transaction limit reached. You can only do {TRANSACTION_DAILY_LIMIT} transactions per day.')
            return render(request, 'baas/fund_transfer.html', {'accounts': accounts, 'beneficiaries': beneficiaries})

        from_account = get_object_or_404(Account, id=from_account_id, user=request.user, status='active')

        if from_account.balance < amount:
            messages.error(request, 'Insufficient balance.')
            return render(request, 'baas/fund_transfer.html', {'accounts': accounts, 'beneficiaries': beneficiaries})

        to_account = Account.objects.filter(account_number=to_account_number).first()

        with db_transaction.atomic():
            from_account.balance -= amount
            from_account.save()

            ref = generate_ref()

            Transaction.objects.create(
                account=from_account,
                transaction_type='transfer',
                amount=amount,
                balance_after=from_account.balance,
                description=description or f'Transfer to {to_account_number}',
                reference_number=ref,
                status='success'
            )

            if to_account:
                to_account.balance += amount
                to_account.save()
                Transaction.objects.create(
                    account=to_account,
                    transaction_type='credit',
                    amount=amount,
                    balance_after=to_account.balance,
                    description=f'Transfer from {from_account.account_number}',
                    reference_number='CR' + ref,
                    status='success'
                )

            txn_log.count += 1
            txn_log.total_amount += amount
            txn_log.save()

        messages.success(request, f'Transfer successful! Reference: {ref}')
        return redirect('transaction_history')

    return render(request, 'baas/fund_transfer.html', {'accounts': accounts, 'beneficiaries': beneficiaries})


@login_required
def beneficiary_management(request):
    beneficiaries = Beneficiary.objects.filter(user=request.user)
    banks = Bank.objects.filter(is_active=True)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'add':
            name = request.POST.get('name')
            account_number = request.POST.get('account_number')
            bank_id = request.POST.get('bank')
            ifsc_code = request.POST.get('ifsc_code')

            bank = get_object_or_404(Bank, id=bank_id)
            Beneficiary.objects.create(
                user=request.user,
                name=name,
                account_number=account_number,
                bank=bank,
                ifsc_code=ifsc_code
            )
            messages.success(request, 'Beneficiary added successfully.')

        elif action == 'delete':
            bene_id = request.POST.get('bene_id')
            Beneficiary.objects.filter(id=bene_id, user=request.user).delete()
            messages.success(request, 'Beneficiary removed.')

        return redirect('beneficiary_management')

    return render(request, 'baas/beneficiary.html', {'beneficiaries': beneficiaries, 'banks': banks})


@login_required
def bill_payments(request):
    accounts = Account.objects.filter(user=request.user, status='active')
    bill_history = BillPayment.objects.filter(user=request.user).order_by('-paid_at')[:10]

    if request.method == 'POST':
        account_id = request.POST.get('account_id')
        bill_type = request.POST.get('bill_type')
        biller_name = request.POST.get('biller_name')
        consumer_number = request.POST.get('consumer_number')
        amount = request.POST.get('amount')

        try:
            amount = Decimal(amount)
        except Exception:
            messages.error(request, 'Invalid amount.')
            return render(request, 'baas/bill_payments.html', {'accounts': accounts, 'bill_history': bill_history})

        if amount > MAX_TRANSACTION_AMOUNT:
            messages.error(request, f'Amount exceeds transaction limit of ₹{MAX_TRANSACTION_AMOUNT}.')
            return render(request, 'baas/bill_payments.html', {'accounts': accounts, 'bill_history': bill_history})

        txn_log = get_today_transaction_log(request.user)
        if txn_log.count >= TRANSACTION_DAILY_LIMIT:
            messages.error(request, 'Daily transaction limit reached.')
            return render(request, 'baas/bill_payments.html', {'accounts': accounts, 'bill_history': bill_history})

        account = get_object_or_404(Account, id=account_id, user=request.user, status='active')

        if account.balance < amount:
            messages.error(request, 'Insufficient balance.')
            return render(request, 'baas/bill_payments.html', {'accounts': accounts, 'bill_history': bill_history})

        with db_transaction.atomic():
            account.balance -= amount
            account.save()

            ref = generate_ref()
            Transaction.objects.create(
                account=account,
                transaction_type='bill_payment',
                amount=amount,
                balance_after=account.balance,
                description=f'{bill_type} bill - {biller_name}',
                reference_number=ref,
                status='success'
            )

            BillPayment.objects.create(
                user=request.user,
                account=account,
                bill_type=bill_type,
                biller_name=biller_name,
                consumer_number=consumer_number,
                amount=amount,
                status='success'
            )

            txn_log.count += 1
            txn_log.total_amount += amount
            txn_log.save()

        messages.success(request, f'Bill payment successful! Reference: {ref}')
        return redirect('bill_payments')

    return render(request, 'baas/bill_payments.html', {'accounts': accounts, 'bill_history': bill_history})


@login_required
def upi_payment(request):
    accounts = Account.objects.filter(user=request.user, status='active')

    if request.method == 'POST':
        account_id = request.POST.get('account_id')
        upi_id = request.POST.get('upi_id')
        amount = request.POST.get('amount')
        remarks = request.POST.get('remarks', '')

        try:
            amount = Decimal(amount)
        except Exception:
            messages.error(request, 'Invalid amount.')
            return render(request, 'baas/upi_payment.html', {'accounts': accounts})

        if amount > MAX_TRANSACTION_AMOUNT:
            messages.error(request, f'Amount exceeds transaction limit of ₹{MAX_TRANSACTION_AMOUNT}.')
            return render(request, 'baas/upi_payment.html', {'accounts': accounts})

        txn_log = get_today_transaction_log(request.user)
        if txn_log.count >= TRANSACTION_DAILY_LIMIT:
            messages.error(request, 'Daily transaction limit reached.')
            return render(request, 'baas/upi_payment.html', {'accounts': accounts})

        account = get_object_or_404(Account, id=account_id, user=request.user, status='active')

        if account.balance < amount:
            messages.error(request, 'Insufficient balance.')
            return render(request, 'baas/upi_payment.html', {'accounts': accounts})

        with db_transaction.atomic():
            account.balance -= amount
            account.save()

            ref = generate_ref()
            Transaction.objects.create(
                account=account,
                transaction_type='upi',
                amount=amount,
                balance_after=account.balance,
                description=f'UPI to {upi_id} - {remarks}',
                reference_number=ref,
                status='success'
            )

            txn_log.count += 1
            txn_log.total_amount += amount
            txn_log.save()

        messages.success(request, f'UPI Payment successful! Reference: {ref}')
        return redirect('dashboard')

    return render(request, 'baas/upi_payment.html', {'accounts': accounts})


@login_required
def fixed_deposits(request):
    accounts = Account.objects.filter(user=request.user, status='active')
    fds = FixedDeposit.objects.filter(user=request.user).order_by('-created_at')
    interest_rates = {'6': 5.5, '12': 6.5, '24': 7.0, '36': 7.5}

    if request.method == 'POST':
        account_id = request.POST.get('account_id')
        amount = request.POST.get('amount')
        tenure = request.POST.get('tenure')

        try:
            amount = Decimal(amount)
            tenure = int(tenure)
        except Exception:
            messages.error(request, 'Invalid input.')
            return render(request, 'baas/fixed_deposits.html', {'accounts': accounts, 'fds': fds, 'interest_rates': interest_rates})

        account = get_object_or_404(Account, id=account_id, user=request.user, status='active')

        if account.balance < amount:
            messages.error(request, 'Insufficient balance to create FD.')
            return render(request, 'baas/fixed_deposits.html', {'accounts': accounts, 'fds': fds, 'interest_rates': interest_rates})

        rate = Decimal(str(interest_rates.get(str(tenure), 6.5)))
        maturity = amount + (amount * rate * Decimal(tenure) / Decimal('1200'))
        maturity_date = date.today() + timedelta(days=tenure * 30)

        with db_transaction.atomic():
            account.balance -= amount
            account.save()

            ref = generate_ref()
            Transaction.objects.create(
                account=account,
                transaction_type='debit',
                amount=amount,
                balance_after=account.balance,
                description=f'FD Created for {tenure} months',
                reference_number=ref,
                status='success'
            )

            FixedDeposit.objects.create(
                user=request.user,
                account=account,
                principal_amount=amount,
                interest_rate=rate,
                tenure_months=tenure,
                maturity_amount=maturity.quantize(Decimal('0.01')),
                maturity_date=maturity_date,
                status='active'
            )

        messages.success(request, f'Fixed Deposit created successfully! Maturity Amount: ₹{maturity:.2f}')
        return redirect('fixed_deposits')

    return render(request, 'baas/fixed_deposits.html', {'accounts': accounts, 'fds': fds, 'interest_rates': interest_rates})


@login_required
def loan_services(request):
    accounts = Account.objects.filter(user=request.user, status='active')
    loans = LoanApplication.objects.filter(user=request.user).order_by('-applied_at')

    if request.method == 'POST':
        account_id = request.POST.get('account_id')
        loan_type = request.POST.get('loan_type')
        amount = request.POST.get('amount')
        tenure = request.POST.get('tenure')
        purpose = request.POST.get('purpose', '')

        try:
            amount = Decimal(amount)
            tenure = int(tenure)
        except Exception:
            messages.error(request, 'Invalid input.')
            return render(request, 'baas/loan_services.html', {'accounts': accounts, 'loans': loans})

        account = get_object_or_404(Account, id=account_id, user=request.user, status='active')

        rate = Decimal('10.5')
        monthly_rate = rate / Decimal('1200')
        n = tenure
        if monthly_rate > 0:
            emi = amount * monthly_rate * (1 + monthly_rate) ** n / ((1 + monthly_rate) ** n - 1)
        else:
            emi = amount / n

        LoanApplication.objects.create(
            user=request.user,
            account=account,
            loan_type=loan_type,
            amount=amount,
            tenure_months=tenure,
            interest_rate=rate,
            emi_amount=emi.quantize(Decimal('0.01')),
            purpose=purpose,
            status='pending'
        )

        messages.success(request, f'Loan application submitted! EMI would be ₹{emi:.2f}/month. Awaiting approval.')
        return redirect('loan_services')

    return render(request, 'baas/loan_services.html', {'accounts': accounts, 'loans': loans})


@login_required
def emi_repayment(request):
    approved_loans = LoanApplication.objects.filter(user=request.user, status='approved')
    accounts = Account.objects.filter(user=request.user, status='active')

    if request.method == 'POST':
        loan_id = request.POST.get('loan_id')
        account_id = request.POST.get('account_id')

        loan = get_object_or_404(LoanApplication, id=loan_id, user=request.user, status='approved')
        account = get_object_or_404(Account, id=account_id, user=request.user, status='active')
        emi_amount = loan.emi_amount

        if account.balance < emi_amount:
            messages.error(request, 'Insufficient balance for EMI payment.')
            return render(request, 'baas/emi_repayment.html', {'approved_loans': approved_loans, 'accounts': accounts})

        txn_log = get_today_transaction_log(request.user)
        if txn_log.count >= TRANSACTION_DAILY_LIMIT:
            messages.error(request, 'Daily transaction limit reached.')
            return render(request, 'baas/emi_repayment.html', {'approved_loans': approved_loans, 'accounts': accounts})

        with db_transaction.atomic():
            account.balance -= emi_amount
            account.save()

            ref = generate_ref()
            Transaction.objects.create(
                account=account,
                transaction_type='emi',
                amount=emi_amount,
                balance_after=account.balance,
                description=f'EMI for {loan.get_loan_type_display()} Loan #{loan.id}',
                reference_number=ref,
                status='success'
            )

            txn_log.count += 1
            txn_log.total_amount += emi_amount
            txn_log.save()

        messages.success(request, f'EMI of ₹{emi_amount} paid successfully! Reference: {ref}')
        return redirect('emi_repayment')

    return render(request, 'baas/emi_repayment.html', {'approved_loans': approved_loans, 'accounts': accounts})


@login_required
def kyc_verification(request):
    profile = CustomerProfile.objects.filter(user=request.user).first()

    if request.method == 'POST':
        doc_type = request.POST.get('doc_type')
        doc_number = request.POST.get('doc_number')

        if profile:
            profile.kyc_document_type = doc_type
            profile.kyc_document_number = doc_number
            profile.kyc_verified = True
            profile.save()
            messages.success(request, 'KYC verification submitted successfully!')
        return redirect('kyc_verification')

    return render(request, 'baas/kyc.html', {'profile': profile})


@login_required
def dispute_support(request):
    disputes = Dispute.objects.filter(user=request.user).order_by('-created_at')
    transactions = Transaction.objects.filter(account__user=request.user).order_by('-created_at')[:20]

    if request.method == 'POST':
        subject = request.POST.get('subject')
        description = request.POST.get('description')
        txn_id = request.POST.get('transaction_id', '')

        transaction = None
        if txn_id:
            transaction = Transaction.objects.filter(id=txn_id, account__user=request.user).first()

        Dispute.objects.create(
            user=request.user,
            transaction=transaction,
            subject=subject,
            description=description,
            status='open'
        )
        messages.success(request, 'Dispute raised successfully. We will review it shortly.')
        return redirect('dispute_support')

    return render(request, 'baas/dispute.html', {'disputes': disputes, 'transactions': transactions})


@login_required
def account_management(request):
    accounts = Account.objects.filter(user=request.user).select_related('bank')
    profile = CustomerProfile.objects.filter(user=request.user).first()
    banks = Bank.objects.filter(is_active=True)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'update_profile':
            address = request.POST.get('address', '')
            if profile:
                profile.address = address
                profile.save()
            request.user.email = request.POST.get('email', request.user.email)
            request.user.save()
            messages.success(request, 'Profile updated.')

        elif action == 'add_account':
            bank_id = request.POST.get('bank_id')
            acc_type = request.POST.get('account_type')
            bank = get_object_or_404(Bank, id=bank_id)
            Account.objects.create(user=request.user, bank=bank, account_type=acc_type, balance=Decimal('0.00'))
            messages.success(request, 'New account created.')

        return redirect('account_management')

    return render(request, 'baas/account_management.html', {
        'accounts': accounts,
        'profile': profile,
        'banks': banks,
    })
