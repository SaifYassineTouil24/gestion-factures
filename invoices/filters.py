"""Filtres personnalisés pour les vues"""
from django_filters import FilterSet, CharFilter, ChoiceFilter, DateFromToRangeFilter
from .models import Invoice


class InvoiceFilterSet(FilterSet):
    """Filtre avancé pour les factures"""
    invoice_number = CharFilter(
        field_name='invoice_number',
        lookup_expr='icontains',
        label='Numéro de facture'
    )
    client__name = CharFilter(
        field_name='client__name',
        lookup_expr='icontains',
        label='Nom du client'
    )
    payment_status = ChoiceFilter(
        field_name='payment_status',
        choices=Invoice.PAYMENT_STATUS_CHOICES,
        label='Statut de paiement'
    )
    invoice_date = DateFromToRangeFilter(
        field_name='invoice_date',
        label='Période de facture'
    )

    class Meta:
        model = Invoice
        fields = ['invoice_number', 'client__name', 'payment_status', 'invoice_date']
