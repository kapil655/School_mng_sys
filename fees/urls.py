from django.urls import path
from . import views

app_name = 'fees'

urlpatterns = [
    # Accountant dashboard
    path('accountant/', views.AccountantDashboardView.as_view(), name='accountant_dashboard'),
    path('accountant/student-fees/', views.StudentFeeManagementView.as_view(), name='student_fees'),
    path('accountant/fee-collection/', views.FeeCollectionView.as_view(), name='fee_collection'),
    path('accountant/pending-fees/', views.PendingFeesView.as_view(), name='pending_fees'),
    path('accountant/admission-fees/', views.AdmissionFeesView.as_view(), name='admission_fees'),
    path('accountant/payment-history/', views.PaymentHistoryView.as_view(), name='payment_history'),
    path('accountant/receipts/<int:pk>/', views.PaymentReceiptView.as_view(), name='payment_receipt'),

    # Accountant CRUD
    path('accountant/salaries/', views.StaffSalaryListView.as_view(), name='salary_list'),
    path('accountant/salaries/add/', views.StaffSalaryCreateView.as_view(), name='salary_add'),
    path('accountant/salaries/<int:pk>/edit/', views.StaffSalaryUpdateView.as_view(), name='salary_edit'),
    path('accountant/salaries/<int:pk>/delete/', views.StaffSalaryDeleteView.as_view(), name='salary_delete'),

    path('accountant/expenses/', views.ExpenseListView.as_view(), name='expense_list'),
    path('accountant/expenses/add/', views.ExpenseCreateView.as_view(), name='expense_add'),
    path('accountant/expenses/<int:pk>/edit/', views.ExpenseUpdateView.as_view(), name='expense_edit'),
    path('accountant/expenses/<int:pk>/delete/', views.ExpenseDeleteView.as_view(), name='expense_delete'),

    path('accountant/income/', views.IncomeListView.as_view(), name='income_list'),
    path('accountant/income/add/', views.IncomeCreateView.as_view(), name='income_add'),
    path('accountant/income/<int:pk>/edit/', views.IncomeUpdateView.as_view(), name='income_edit'),
    path('accountant/income/<int:pk>/delete/', views.IncomeDeleteView.as_view(), name='income_delete'),

    path('accountant/fines/', views.FineListView.as_view(), name='fine_list'),
    path('accountant/fines/add/', views.FineCreateView.as_view(), name='fine_add'),
    path('accountant/fines/<int:pk>/edit/', views.FineUpdateView.as_view(), name='fine_edit'),
    path('accountant/fines/<int:pk>/delete/', views.FineDeleteView.as_view(), name='fine_delete'),

    path('accountant/discounts/', views.DiscountListView.as_view(), name='discount_list'),
    path('accountant/discounts/add/', views.DiscountCreateView.as_view(), name='discount_add'),
    path('accountant/discounts/<int:pk>/delete/', views.DiscountDeleteView.as_view(), name='discount_delete'),

    path('accountant/suppliers/', views.SupplierListView.as_view(), name='supplier_list'),
    path('accountant/suppliers/add/', views.SupplierCreateView.as_view(), name='supplier_add'),
    path('accountant/suppliers/<int:pk>/edit/', views.SupplierUpdateView.as_view(), name='supplier_edit'),
    path('accountant/suppliers/<int:pk>/delete/', views.SupplierDeleteView.as_view(), name='supplier_delete'),

    path('accountant/budgets/', views.BudgetListView.as_view(), name='budget_list'),
    path('accountant/budgets/add/', views.BudgetCreateView.as_view(), name='budget_add'),
    path('accountant/budgets/<int:pk>/edit/', views.BudgetUpdateView.as_view(), name='budget_edit'),
    path('accountant/budgets/<int:pk>/delete/', views.BudgetDeleteView.as_view(), name='budget_delete'),

    path('accountant/reports/', views.FinancialReportView.as_view(), name='reports'),
    path('accountant/profile/', views.AccountantProfileView.as_view(), name='accountant_profile'),

    # Admin / accountant
    path('management/', views.fee_management, name='management'),
    path('management/categories/<int:pk>/delete/', views.delete_fee_category, name='management_category_delete'),
    path('management/records/<int:pk>/delete/', views.delete_student_fee_record, name='management_record_delete'),
    path('categories/', views.FeeCategoryListView.as_view(), name='category_list'),
    path('categories/add/', views.FeeCategoryCreateView.as_view(), name='category_add'),

    path('structures/', views.FeeStructureListView.as_view(), name='structure_list'),
    path('structures/add/', views.FeeStructureCreateView.as_view(), name='structure_add'),

    path('invoices/', views.InvoiceListView.as_view(), name='invoice_list'),
    path('invoices/add/', views.InvoiceCreateView.as_view(), name='invoice_add'),
    path('invoices/<int:invoice_pk>/pay/', views.RecordPaymentView.as_view(), name='record_payment'),

    # Student
    path('my-invoices/', views.StudentInvoiceListView.as_view(), name='student_invoices'),
]