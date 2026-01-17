from django.urls import path
from . import views

urlpatterns = [
    # Dashboard
    path('', views.DashboardView.as_view(), name='dashboard'),
    
    # Invoices
    path('invoices/', views.InvoiceListView.as_view(), name='invoice-list'),
    path('invoices/<int:pk>/', views.InvoiceDetailView.as_view(), name='invoice-detail'),
    path('invoices/create/', views.InvoiceCreateView.as_view(), name='invoice-create'),
    path('invoices/upload/', views.InvoiceUploadView.as_view(), name='invoice-upload'),
    path('invoices/<int:pk>/update/', views.InvoiceUpdateView.as_view(), name='invoice-update'),
    path('invoices/<int:pk>/delete/', views.InvoiceDeleteView.as_view(), name='invoice-delete'),
    path('invoices/<int:pk>/download/', views.InvoiceDownloadView.as_view(), name='invoice-download'),
    path('invoices/<int:pk>/send-email/', views.SendInvoiceEmailView.as_view(), name='invoice-send-email'),
    path('invoices/<int:pk>/send-reminder/', views.SendReminderEmailView.as_view(), name='invoice-send-reminder'),
    
    # Payments
    path('invoices/<int:invoice_pk>/payment/create/', views.PaymentCreateView.as_view(), name='payment-create'),
    
    # Clients
    path('clients/', views.ClientListView.as_view(), name='client-list'),
    path('clients/<int:pk>/', views.ClientDetailView.as_view(), name='client-detail'),
    path('clients/create/', views.ClientCreateView.as_view(), name='client-create'),
    path('clients/<int:pk>/update/', views.ClientUpdateView.as_view(), name='client-update'),
    
    # Analytics
    path('analytics/', views.AnalyticsView.as_view(), name='analytics'),
]
