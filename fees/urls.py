from django.urls import path
from . import views

app_name = 'fees'

urlpatterns = [
    # Admin / accountant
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