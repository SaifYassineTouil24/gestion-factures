from django.contrib import admin
from django.utils.html import format_html
from .models import Client, Invoice, Payment, EmailReminder

@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'phone', 'created_at')
    search_fields = ('name', 'email', 'phone')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Informations', {
            'fields': ('name', 'email', 'phone', 'address')
        }),
        ('Métadonnées', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'client', 'total_amount', 'payment_status_display', 'due_date', 'is_overdue_display')
    list_filter = ('payment_status', 'invoice_date', 'due_date')
    search_fields = ('invoice_number', 'client__name')
    readonly_fields = ('created_at', 'updated_at', 'extracted_text', 'remaining_amount_display')
    
    fieldsets = (
        ('Informations de facture', {
            'fields': ('invoice_number', 'client', 'invoice_date', 'due_date', 'description')
        }),
        ('Montants', {
            'fields': ('total_amount', 'paid_amount', 'remaining_amount_display')
        }),
        ('Statut', {
            'fields': ('payment_status', 'last_payment_date', 'reminder_sent', 'reminder_sent_at')
        }),
        ('Fichier et extraction OCR', {
            'fields': ('invoice_file', 'extracted_text'),
            'classes': ('collapse',)
        }),
        ('Notes', {
            'fields': ('notes',),
            'classes': ('collapse',)
        }),
        ('Métadonnées', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def payment_status_display(self, obj):
        colors = {
            'paid': 'green',
            'pending': 'orange',
            'partial': 'blue',
            'overdue': 'red',
            'cancelled': 'gray'
        }
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            colors.get(obj.payment_status, 'black'),
            obj.get_payment_status_display()
        )
    payment_status_display.short_description = 'Statut de paiement'

    def is_overdue_display(self, obj):
        if obj.is_overdue:
            return format_html('<span style="color: red; font-weight: bold;">✓ En retard</span>')
        return '✗'
    is_overdue_display.short_description = 'En retard'

    def remaining_amount_display(self, obj):
        return format_html(
            '<strong>{}DH</strong>',
            obj.remaining_amount
        )
    remaining_amount_display.short_description = 'Montant restant'


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('get_invoice_number', 'amount', 'payment_date', 'payment_method', 'get_client_name')
    list_filter = ('payment_method', 'payment_date')
    search_fields = ('invoice__invoice_number', 'reference', 'invoice__client__name')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('Facture', {
            'fields': ('invoice',)
        }),
        ('Paiement', {
            'fields': ('amount', 'payment_date', 'payment_method', 'reference')
        }),
        ('Notes', {
            'fields': ('notes',),
            'classes': ('collapse',)
        }),
        ('Métadonnées', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )

    def get_invoice_number(self, obj):
        return obj.invoice.invoice_number
    get_invoice_number.short_description = 'Numéro de facture'

    def get_client_name(self, obj):
        return obj.invoice.client.name
    get_client_name.short_description = 'Client'


@admin.register(EmailReminder)
class EmailReminderAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'recipient', 'reminder_type', 'is_sent', 'sent_at')
    list_filter = ('reminder_type', 'is_sent', 'sent_at')
    search_fields = ('invoice__invoice_number', 'recipient')
    readonly_fields = ('created_at', 'sent_at')
    
    fieldsets = (
        ('Facture et destinataire', {
            'fields': ('invoice', 'recipient')
        }),
        ('Contenu du rappel', {
            'fields': ('reminder_type', 'subject', 'message')
        }),
        ('Statut d\'envoi', {
            'fields': ('is_sent', 'sent_at')
        }),
        ('Métadonnées', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
