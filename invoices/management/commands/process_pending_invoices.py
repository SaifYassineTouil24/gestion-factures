"""Commande pour traiter les factures en attente"""
from django.core.management.base import BaseCommand
from invoices.models import Invoice
from invoices.services import InvoiceProcessingService


class Command(BaseCommand):
    help = 'Traite les données OCR des factures en attente'

    def add_arguments(self, parser):
        parser.add_argument(
            '--invoice-id',
            type=int,
            help='ID spécifique de la facture à traiter'
        )

    def handle(self, *args, **options):
        invoice_id = options.get('invoice_id')

        if invoice_id:
            try:
                invoice = Invoice.objects.get(id=invoice_id)
                invoices = [invoice]
            except Invoice.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'Facture {invoice_id} non trouvée'))
                return
        else:
            # Traiter les factures sans numéro ou sans montant
            invoices = Invoice.objects.filter(
                extracted_text__isnull=False
            ).filter(
                models.Q(invoice_number__isnull=True) | models.Q(total_amount=0)
            )

        processed = 0
        for invoice in invoices:
            if invoice.extracted_text:
                try:
                    data = InvoiceProcessingService.extract_invoice_data(invoice.extracted_text)

                    if data.get('invoice_number') and not invoice.invoice_number:
                        invoice.invoice_number = data['invoice_number']

                    if data.get('amount') and invoice.total_amount == 0:
                        invoice.total_amount = data['amount']

                    if data.get('dates'):
                        dates = data['dates']
                        if 'invoice_date' in dates and not invoice.invoice_date:
                            invoice.invoice_date = dates['invoice_date']
                        if 'due_date' in dates and not invoice.due_date:
                            invoice.due_date = dates['due_date']

                    invoice.save()
                    processed += 1
                    self.stdout.write(
                        self.style.SUCCESS(f"✓ Facture {invoice.invoice_number} traitée")
                    )

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f"✗ Erreur pour facture {invoice.id}: {str(e)}")
                    )

        self.stdout.write(
            self.style.SUCCESS(f"\n✅ {processed} facture(s) traitée(s)")
        )
