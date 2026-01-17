from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from invoices.models import Client, Invoice, Payment
from decimal import Decimal
import random

class Command(BaseCommand):
    help = 'Populate database with sample data for testing'

    def handle(self, *args, **options):
        # Create sample clients
        clients_data = [
            {
                'name': 'Acme Corporation',
                'email': 'contact@acme.com',
                'phone': '+212612345678',
                'address': '123 Business Street, Casablanca, Morocco'
            },
            {
                'name': 'Tech Solutions Inc',
                'email': 'info@techsolutions.com',
                'phone': '+212612345679',
                'address': '456 Innovation Avenue, Rabat, Morocco'
            },
            {
                'name': 'Global Trade Ltd',
                'email': 'sales@globaltrade.com',
                'phone': '+212612345680',
                'address': '789 Commerce Plaza, Fez, Morocco'
            },
            {
                'name': 'Design Studio Pro',
                'email': 'hello@designstudio.com',
                'phone': '+212612345681',
                'address': '321 Creative Boulevard, Marrakech, Morocco'
            },
            {
                'name': 'Consulting Group',
                'email': 'consulting@group.com',
                'phone': '+212612345682',
                'address': '654 Professional Drive, Tangier, Morocco'
            },
        ]

        clients = []
        for client_data in clients_data:
            client, created = Client.objects.get_or_create(
                email=client_data['email'],
                defaults=client_data
            )
            clients.append(client)
            if created:
                self.stdout.write(self.style.SUCCESS(f'Created client: {client.name}'))
            else:
                self.stdout.write(f'Client already exists: {client.name}')

        # Create sample invoices
        invoice_count = 0
        payment_statuses = ['paid', 'pending', 'partial', 'overdue']
        
        for i, client in enumerate(clients):
            for j in range(random.randint(2, 5)):
                invoice_number = f'INV-2026-{i+1:02d}{j+1:02d}'
                
                try:
                    invoice_date = timezone.now().date() - timedelta(days=random.randint(1, 60))
                    due_date = invoice_date + timedelta(days=30)
                    total_amount = Decimal(str(random.randint(1000, 10000)))
                    status = random.choice(payment_statuses)
                    
                    invoice, created = Invoice.objects.get_or_create(
                        invoice_number=invoice_number,
                        defaults={
                            'client': client,
                            'invoice_date': invoice_date,
                            'due_date': due_date,
                            'total_amount': total_amount,
                            'description': f'Services provided to {client.name}',
                            'payment_status': status,
                            'paid_amount': Decimal('0'),
                            'notes': f'Invoice for {client.name} - Sample data'
                        }
                    )
                    
                    if created:
                        # Create payments based on status
                        if status == 'paid':
                            Payment.objects.create(
                                invoice=invoice,
                                amount=total_amount,
                                payment_date=invoice_date + timedelta(days=random.randint(1, 20)),
                                payment_method=random.choice(['bank_transfer', 'check', 'cash', 'credit_card']),
                                reference=f'PAY-{invoice_number}'
                            )
                        elif status == 'partial':
                            paid = total_amount * Decimal(str(random.uniform(0.3, 0.7)))
                            Payment.objects.create(
                                invoice=invoice,
                                amount=paid,
                                payment_date=invoice_date + timedelta(days=random.randint(1, 20)),
                                payment_method=random.choice(['bank_transfer', 'check', 'cash', 'credit_card']),
                                reference=f'PAY-{invoice_number}'
                            )
                        elif status == 'overdue':
                            invoice.payment_status = 'overdue'
                            invoice.save()
                        
                        invoice_count += 1
                        self.stdout.write(
                            self.style.SUCCESS(f'Created invoice: {invoice_number} for {client.name}')
                        )
                    else:
                        self.stdout.write(f'Invoice already exists: {invoice_number}')
                
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f'Error creating invoice: {str(e)}'))

        self.stdout.write(
            self.style.SUCCESS(f'\nSuccessfully populated database with {len(clients)} clients and {invoice_count} invoices!')
        )
