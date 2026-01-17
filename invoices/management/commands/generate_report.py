"""Commande pour générer des rapports"""
from django.core.management.base import BaseCommand
from django.db.models import Sum, Count
from datetime import datetime, timedelta
from invoices.models import Invoice, Client
import xlsxwriter


class Command(BaseCommand):
    help = 'Génère un rapport Excel sur les factures et les paiements'

    def add_arguments(self, parser):
        parser.add_argument(
            '--type',
            type=str,
            default='summary',
            choices=['summary', 'details', 'aged'],
            help='Type de rapport'
        )
        parser.add_argument(
            '--output',
            type=str,
            default='invoice_report.xlsx',
            help='Chemin du fichier de sortie'
        )

    def handle(self, *args, **options):
        report_type = options['type']
        output_file = options['output']

        if report_type == 'summary':
            self._generate_summary_report(output_file)
        elif report_type == 'details':
            self._generate_details_report(output_file)
        elif report_type == 'aged':
            self._generate_aged_report(output_file)

        self.stdout.write(
            self.style.SUCCESS(f"✅ Rapport généré: {output_file}")
        )

    def _generate_summary_report(self, filename):
        """Génère un rapport récapitulatif"""
        workbook = xlsxwriter.Workbook(filename)
        worksheet = workbook.add_worksheet('Résumé')

        # Formats
        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#2563eb',
            'font_color': 'white',
            'border': 1
        })
        total_format = workbook.add_format({
            'bold': True,
            'bg_color': '#f0f0f0',
            'border': 1,
            'num_format': '#,##0.00"DH"'
        })
        normal_format = workbook.add_format({'border': 1, 'num_format': '#,##0.00"DH"'})

        # Titres
        worksheet.write('A1', 'Rapport Récapitulatif - Factures', header_format)

        # Statistiques
        invoices = Invoice.objects.all()
        total_revenue = invoices.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
        total_paid = invoices.aggregate(Sum('paid_amount'))['paid_amount__sum'] or 0
        total_pending = total_revenue - total_paid

        row = 3
        worksheet.write(row, 0, 'Indicateur', header_format)
        worksheet.write(row, 1, 'Montant', header_format)

        row += 1
        worksheet.write(row, 0, 'Revenu Total')
        worksheet.write(row, 1, total_revenue, total_format)

        row += 1
        worksheet.write(row, 0, 'Montant Payé')
        worksheet.write(row, 1, total_paid, total_format)

        row += 1
        worksheet.write(row, 0, 'Montant Restant')
        worksheet.write(row, 1, total_pending, total_format)

        # Statuts
        row += 2
        worksheet.write(row, 0, 'Statut', header_format)
        worksheet.write(row, 1, 'Nombre', header_format)
        worksheet.write(row, 2, 'Montant', header_format)

        for status, label in Invoice.PAYMENT_STATUS_CHOICES:
            row += 1
            status_invoices = invoices.filter(payment_status=status)
            count = status_invoices.count()
            amount = status_invoices.aggregate(Sum('total_amount'))['total_amount__sum'] or 0

            worksheet.write(row, 0, label)
            worksheet.write(row, 1, count)
            worksheet.write(row, 2, amount, normal_format)

        worksheet.set_column('A:A', 30)
        worksheet.set_column('B:B', 15)
        worksheet.set_column('C:C', 15)

        workbook.close()

    def _generate_details_report(self, filename):
        """Génère un rapport détaillé"""
        workbook = xlsxwriter.Workbook(filename)
        worksheet = workbook.add_worksheet('Détails')

        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#2563eb',
            'font_color': 'white',
            'border': 1
        })
        normal_format = workbook.add_format({'border': 1})
        money_format = workbook.add_format({'border': 1, 'num_format': '#,##0.00"DH"'})

        # Titres
        headers = ['N° Facture', 'Client', 'Date', 'Échéance', 'Montant', 'Payé', 'Statut']
        for col, header in enumerate(headers):
            worksheet.write(0, col, header, header_format)

        # Données
        invoices = Invoice.objects.all().order_by('-invoice_date')
        for row, invoice in enumerate(invoices, start=1):
            worksheet.write(row, 0, invoice.invoice_number, normal_format)
            worksheet.write(row, 1, invoice.client.name, normal_format)
            worksheet.write(row, 2, invoice.invoice_date.strftime('%d/%m/%Y'), normal_format)
            worksheet.write(row, 3, invoice.due_date.strftime('%d/%m/%Y'), normal_format)
            worksheet.write(row, 4, invoice.total_amount, money_format)
            worksheet.write(row, 5, invoice.paid_amount, money_format)
            worksheet.write(row, 6, invoice.get_payment_status_display(), normal_format)

        # Ajuster les largeurs
        for i in range(7):
            worksheet.set_column(i, i, 18)

        workbook.close()

    def _generate_aged_report(self, filename):
        """Génère un rapport d'arriéré de paiement"""
        workbook = xlsxwriter.Workbook(filename)
        worksheet = workbook.add_worksheet('Arriérés')

        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#dc2626',
            'font_color': 'white',
            'border': 1
        })
        normal_format = workbook.add_format({'border': 1})
        money_format = workbook.add_format({'border': 1, 'num_format': '#,##0.00"DH"'})

        # Titres
        headers = ['N° Facture', 'Client', 'Montant', 'Jours de retard', 'Statut']
        for col, header in enumerate(headers):
            worksheet.write(0, col, header, header_format)

        # Données des factures en retard
        from django.utils import timezone
        today = timezone.now().date()

        overdue_invoices = Invoice.objects.filter(
            payment_status__in=['pending', 'partial', 'overdue'],
            due_date__lt=today
        ).order_by('due_date')

        for row, invoice in enumerate(overdue_invoices, start=1):
            days_overdue = (today - invoice.due_date).days
            worksheet.write(row, 0, invoice.invoice_number, normal_format)
            worksheet.write(row, 1, invoice.client.name, normal_format)
            worksheet.write(row, 2, invoice.remaining_amount, money_format)
            worksheet.write(row, 3, days_overdue, normal_format)
            worksheet.write(row, 4, invoice.get_payment_status_display(), normal_format)

        # Ajuster les largeurs
        for i in range(5):
            worksheet.set_column(i, i, 20)

        workbook.close()
