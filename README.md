# BaaS Platform - Banking as a Service (Django)

## Requirements
- Python 3.8+
- MySQL 8.0+
- pip

## Setup Instructions

### Step 1 — Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 2 — Configure MySQL
Open `baas_project/settings.py` and update the database section:
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': 'baas_db',
        'USER': 'root',
        'PASSWORD': 'your_mysql_password',   # <-- change this
        'HOST': 'localhost',
        'PORT': '3306',
    }
}
```

### Step 3 — Create Database
```bash
mysql -u root -p
```
Inside MySQL:
```sql
CREATE DATABASE baas_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
EXIT;
```

### Step 4 — Run Migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

### Step 5 — Seed Banks
```bash
mysql -u root -p baas_db < setup_db.sql
```

### Step 6 — Create Superuser (for Admin Panel)
```bash
python manage.py createsuperuser
```

### Step 7 — Run Server
```bash
python manage.py runserver
```

Visit: http://127.0.0.1:8000/

---

## Features

### Core Banking Services
| Feature | Description |
|---|---|
| Account Management | Create and manage savings/current/salary accounts |
| Balance Enquiry | Check balance — limited to **3 times per day** per account |
| Transaction History | Filter by type, date range |
| Fund Transfer | NEFT/RTGS/IMPS — max ₹1,00,000 per transaction |
| Beneficiary Management | Add/remove saved payees |
| Bill Payments | Electricity, water, gas, broadband, mobile, insurance |
| UPI Payments | Send money via UPI ID |
| Fixed / Recurring Deposits | Create FDs with 5.5%–7.5% interest |
| Loan Services | Personal, Home, Auto, Education loans |
| EMI Repayment | Pay EMI for approved loans |
| KYC / eKYC | Submit Aadhaar, PAN, Passport etc. |
| Dispute & Support | Raise and track disputes |

### Security & Limits
- **Balance Check Limit:** 3 checks per account per day
- **Daily Transaction Limit:** 10 transactions per day
- **Max Transaction Amount:** ₹1,00,000 per transaction
- CSRF protection on all forms
- Login required for all banking pages
- Session-based authentication

### Admin Panel
Access Django admin at: http://127.0.0.1:8000/admin/

From admin you can:
- Approve/reject loan applications
- View all transactions
- Manage banks and accounts
- Mark disputes as resolved

---

## Project Structure
```
baas_project/
├── manage.py
├── requirements.txt
├── setup_db.sql
├── README.md
├── baas_project/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── baas_platform/
    ├── models.py         # All database models
    ├── views.py          # All views with business logic
    ├── urls.py           # URL routing
    ├── admin.py          # Admin registration
    └── templates/baas/
        ├── base.html
        ├── login.html
        ├── register.html
        ├── dashboard.html
        ├── balance_enquiry.html
        ├── transaction_history.html
        ├── fund_transfer.html
        ├── beneficiary.html
        ├── bill_payments.html
        ├── upi_payment.html
        ├── fixed_deposits.html
        ├── loan_services.html
        ├── emi_repayment.html
        ├── kyc.html
        ├── dispute.html
        └── account_management.html
```
