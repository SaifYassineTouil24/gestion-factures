"""Commande personnalisée pour envoyer les rappels de paiement"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from invoices.models import Invoice
from invoices.services import PaymentReminderService
from invoices.tasks import send_payment_reminder_emails


class Command(BaseCommand):
    help = 'Envoie les rappels de paiement pour les factures en retard ou à échéance bientôt'

    def add_arguments(self, parser):
        parser.add_argument(
            '--type',
            type=str,
            default='all',
            choices=['overdue', 'upcoming', 'all'],
            help='Type de rappel à envoyer'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Affiche les e-mails qui seraient envoyés sans les envoyer réellement'
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        reminder_type = options['type']

        if dry_run:
            self.stdout.write(self.style.WARNING('⚠️  Mode simulation activé - Aucun e-mail ne sera envoyé'))

        invoices = Invoice.objects.filter(
            payment_status__in=['pending', 'partial', 'overdue']
        )

        count = 0
        for invoice in invoices:
            if PaymentReminderService.should_send_reminder(invoice):
                if dry_run:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"✓ Rappel serait envoyé: {invoice.invoice_number} -> {invoice.client.email}"
                        )
                    )
                else:
                    send_payment_reminder_emails.delay()
                    count += 1

        if dry_run:
            self.stdout.write(
                self.style.SUCCESS(f"\n{count} rappel(s) auraient été envoyé(s)")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(f"\n✅ {count} rappel(s) envoyé(s) avec succès")
            )
