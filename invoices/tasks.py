"""Tâches Celery pour l'automatisation"""
from celery import shared_task
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone
from django.conf import settings
import logging

from .models import Invoice, EmailReminder
from .services import OCRService, InvoiceProcessingService, PaymentReminderService

logger = logging.getLogger(__name__)


@shared_task
def process_invoice_ocr(invoice_id):
    """Traite l'OCR d'une facture"""
    try:
        invoice = Invoice.objects.get(id=invoice_id)
        
        # Extraire le texte
        extracted_text = OCRService.extract_text_from_image(invoice.invoice_file.path)
        invoice.extracted_text = extracted_text
        
        # Extraire les données
        invoice_data = InvoiceProcessingService.extract_invoice_data(extracted_text)
        
        # Mettre à jour les champs si non vides
        if invoice_data.get('invoice_number') and not invoice.invoice_number:
            invoice.invoice_number = invoice_data['invoice_number']
        
        if invoice_data.get('amount') and not invoice.total_amount:
            invoice.total_amount = invoice_data['amount']
        
        if invoice_data.get('dates'):
            dates = invoice_data['dates']
            if 'invoice_date' in dates and not invoice.invoice_date:
                invoice.invoice_date = dates['invoice_date']
            if 'due_date' in dates:
                invoice.due_date = dates['due_date']
        
        invoice.save()
        logger.info(f"OCR traité avec succès pour la facture {invoice.id}")
        
    except Invoice.DoesNotExist:
        logger.error(f"Facture avec l'ID {invoice_id} non trouvée")
    except Exception as e:
        logger.error(f"Erreur lors du traitement OCR: {str(e)}")


@shared_task
def send_payment_reminder_emails():
    """Envoie les e-mails de rappel de paiement"""
    invoices = Invoice.objects.filter(
        payment_status__in=['pending', 'partial', 'overdue']
    )
    
    for invoice in invoices:
        if PaymentReminderService.should_send_reminder(invoice):
            try:
                # Déterminer le type de rappel
                if invoice.is_overdue:
                    reminder_type = 'overdue'
                    subject = f"Rappel : Facture {invoice.invoice_number} en retard de paiement"
                else:
                    reminder_type = 'upcoming'
                    subject = f"Rappel : Facture {invoice.invoice_number} à échéance bientôt"
                
                # Créer le rappel
                context = {
                    'invoice': invoice,
                    'client': invoice.client,
                    'remaining_amount': invoice.remaining_amount,
                }
                
                message = render_to_string('invoices/email/payment_reminder.html', context)
                
                # Envoyer l'e-mail
                send_mail(
                    subject,
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [invoice.client.email],
                    html_message=message,
                    fail_silently=False,
                )
                
                # Enregistrer le rappel
                EmailReminder.objects.create(
                    invoice=invoice,
                    recipient=invoice.client.email,
                    reminder_type=reminder_type,
                    subject=subject,
                    message=message,
                    is_sent=True,
                    sent_at=timezone.now()
                )
                
                # Mettre à jour la facture
                invoice.reminder_sent = True
                invoice.reminder_sent_at = timezone.now()
                invoice.save()
                
                logger.info(f"Rappel envoyé pour la facture {invoice.invoice_number}")
                
            except Exception as e:
                logger.error(f"Erreur lors de l'envoi du rappel pour {invoice.invoice_number}: {str(e)}")


@shared_task
def send_payment_confirmation_email(payment_id):
    """Envoie une confirmation de paiement"""
    from .models import Payment
    
    try:
        payment = Payment.objects.get(id=payment_id)
        invoice = payment.invoice
        client = invoice.client
        
        context = {
            'payment': payment,
            'invoice': invoice,
            'client': client,
        }
        
        message = render_to_string('invoices/email/payment_confirmation.html', context)
        
        send_mail(
            f"Confirmation de paiement - Facture {invoice.invoice_number}",
            message,
            settings.DEFAULT_FROM_EMAIL,
            [client.email],
            html_message=message,
            fail_silently=False,
        )
        
        # Enregistrer le rappel
        EmailReminder.objects.create(
            invoice=invoice,
            recipient=client.email,
            reminder_type='payment_confirmation',
            subject=f"Confirmation de paiement - Facture {invoice.invoice_number}",
            message=message,
            is_sent=True,
            sent_at=timezone.now()
        )
        
        logger.info(f"Confirmation envoyée pour le paiement {payment.id}")
        
    except Payment.DoesNotExist:
        logger.error(f"Paiement avec l'ID {payment_id} non trouvé")
    except Exception as e:
        logger.error(f"Erreur lors de l'envoi de la confirmation: {str(e)}")
