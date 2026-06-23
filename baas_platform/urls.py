from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.user_login, name='login'),
    path('register/', views.user_register, name='register'),
    path('logout/', views.user_logout, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('balance/', views.balance_enquiry, name='balance_enquiry'),
    path('transactions/', views.transaction_history, name='transaction_history'),
    path('transfer/', views.fund_transfer, name='fund_transfer'),
    path('beneficiary/', views.beneficiary_management, name='beneficiary_management'),
    path('bill-payments/', views.bill_payments, name='bill_payments'),
    path('upi/', views.upi_payment, name='upi_payment'),
    path('fixed-deposits/', views.fixed_deposits, name='fixed_deposits'),
    path('loans/', views.loan_services, name='loan_services'),
    path('emi/', views.emi_repayment, name='emi_repayment'),
    path('kyc/', views.kyc_verification, name='kyc_verification'),
    path('dispute/', views.dispute_support, name='dispute_support'),
    path('account/', views.account_management, name='account_management'),
]
