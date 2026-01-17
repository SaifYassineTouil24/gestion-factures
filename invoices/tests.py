"""Tests unitaires pour l'application invoices"""
from django.test import TestCase, Client
from django.contrib.auth.models import User
from datetime import date, timedelta
from invoices.models import Invoice, Client as ClientModel, Payment
from invoices.services import InvoiceProcessingService, PaymentReminderService


class ClientModelTest(TestCase):
    """Tests pour le modèle Client"""

    def setUp(self):
        self.client_obj = ClientModel.objects.create(
            name='Test Client',
            email='test@example.com',
            phone='+33123456789'
        )

    def test_client_creation(self):
        """Test la création d'un client"""
        self.assertEqual(self.client_obj.name, 'Test Client')
        self.assertEqual(self.client_obj.email, 'test@example.com')

    def test_client_str(self):
        """Test la représentation string du client"""
        self.assertEqual(str(self.client_obj), 'Test Client')


class InvoiceModelTest(TestCase):
    """Tests pour le modèle Invoice"""

    def setUp(self):
        self.client = ClientModel.objects.create(
            name='Test Client',
            email='test@example.com'
        )
        self.invoice = Invoice.objects.create(
            invoice_number='FAC-001',
            client=self.client,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            total_amount=1000.00,
            payment_status='pending'
        )

    def test_invoice_creation(self):
        """Test la création d'une facture"""
        self.assertEqual(self.invoice.invoice_number, 'FAC-001')
        self.assertEqual(self.invoice.total_amount, 1000.00)

    def test_invoice_remaining_amount(self):
        """Test le calcul du montant restant"""
        self.assertEqual(self.invoice.remaining_amount, 1000.00)
        
        self.invoice.paid_amount = 500.00
        self.assertEqual(self.invoice.remaining_amount, 500.00)

    def test_invoice_days_until_due(self):
        """Test le calcul des jours jusqu'à l'échéance"""
        days = self.invoice.days_until_due
        self.assertEqual(days, 30)


class PaymentModelTest(TestCase):
    """Tests pour le modèle Payment"""

    def setUp(self):
        self.client = ClientModel.objects.create(
            name='Test Client',
            email='test@example.com'
        )
        self.invoice = Invoice.objects.create(
            invoice_number='FAC-001',
            client=self.client,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            total_amount=1000.00,
            payment_status='pending'
        )

    def test_payment_creation(self):
        """Test la création d'un paiement"""
        payment = Payment.objects.create(
            invoice=self.invoice,
            amount=500.00,
            payment_date=date.today(),
            payment_method='bank_transfer'
        )
        self.assertEqual(payment.amount, 500.00)
        self.assertEqual(self.invoice.paid_amount, 500.00)

    def test_payment_status_update(self):
        """Test la mise à jour du statut après un paiement"""
        Payment.objects.create(
            invoice=self.invoice,
            amount=500.00,
            payment_date=date.today(),
            payment_method='bank_transfer'
        )
        
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.payment_status, 'partial')

    def test_full_payment(self):
        """Test le marquage comme payé après paiement complet"""
        Payment.objects.create(
            invoice=self.invoice,
            amount=1000.00,
            payment_date=date.today(),
            payment_method='bank_transfer'
        )
        
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.payment_status, 'paid')


class InvoiceProcessingServiceTest(TestCase):
    """Tests pour le service de traitement des factures"""

    def test_extract_invoice_number(self):
        """Test l'extraction du numéro de facture"""
        text = "Facture N°: FAC-2024-001 Date: 01/01/2024"
        number = InvoiceProcessingService._extract_invoice_number(text)
        self.assertIn('FAC', number)

    def test_extract_amount(self):
        """Test l'extraction du montant"""
        text = "Total: 1500.50DH à payer"
        amount = InvoiceProcessingService._extract_amount(text)
        self.assertEqual(amount, 1500.50)


class PaymentReminderServiceTest(TestCase):
    """Tests pour le service de rappel de paiement"""

    def setUp(self):
        self.client = ClientModel.objects.create(
            name='Test Client',
            email='test@example.com'
        )
        # Facture en retard
        self.overdue_invoice = Invoice.objects.create(
            invoice_number='FAC-001',
            client=self.client,
            invoice_date=date.today() - timedelta(days=60),
            due_date=date.today() - timedelta(days=5),
            total_amount=1000.00,
            payment_status='pending'
        )
        # Facture à venir
        self.upcoming_invoice = Invoice.objects.create(
            invoice_number='FAC-002',
            client=self.client,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=1),
            total_amount=500.00,
            payment_status='pending'
        )

    def test_overdue_invoice_reminder(self):
        """Test si un rappel est envoyé pour une facture en retard"""
        should_send = PaymentReminderService.should_send_reminder(self.overdue_invoice)
        self.assertTrue(should_send)

    def test_upcoming_invoice_reminder(self):
        """Test si un rappel est envoyé pour une facture à venir"""
        should_send = PaymentReminderService.should_send_reminder(self.upcoming_invoice)
        self.assertTrue(should_send)

    def test_no_reminder_for_paid(self):
        """Test qu'aucun rappel n'est envoyé pour une facture payée"""
        self.overdue_invoice.payment_status = 'paid'
        self.overdue_invoice.save()
        
        should_send = PaymentReminderService.should_send_reminder(self.overdue_invoice)
        self.assertFalse(should_send)


class ViewsTest(TestCase):
    """Tests pour les vues"""

    def setUp(self):
        self.client_http = Client()
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )

    def test_dashboard_view(self):
        """Test l'accès au dashboard"""
        response = self.client_http.get('/')
        self.assertEqual(response.status_code, 200)

    def test_invoice_list_view(self):
        """Test la liste des factures"""
        response = self.client_http.get('/invoices/')
        self.assertEqual(response.status_code, 200)
