"""Services pour le traitement des factures et l'OCR"""
import os
import pytesseract
from PIL import Image
from django.core.files.base import ContentFile
from django.utils import timezone
from io import BytesIO
import logging

logger = logging.getLogger(__name__)


class OCRService:
    """Service pour l'extraction de texte depuis les images"""
    
    @staticmethod
    def extract_text_from_image(image_path):
        """Extrait le texte d'une image en utilisant Tesseract OCR"""
        try:
            image = Image.open(image_path)
            # Redimensionner l'image pour améliorer l'OCR
            image = OCRService._preprocess_image(image)
            extracted_text = pytesseract.image_to_string(image, lang='fra+eng')
            return extracted_text.strip() if extracted_text else ""
        except Exception as e:
            logger.error(f"Erreur lors de l'extraction OCR: {str(e)}")
            return ""

    @staticmethod
    def _preprocess_image(image):
        """Prétraite l'image pour améliorer l'OCR"""
        # Convertir en RGB si nécessaire
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Augmenter la taille de l'image pour une meilleure reconnaissance
        width, height = image.size
        if width < 1000:
            new_size = (width * 2, height * 2)
            image = image.resize(new_size, Image.Resampling.LANCZOS)
        
        return image


class InvoiceProcessingService:
    """Service pour traiter les données extraites des factures"""
    
    @staticmethod
    def extract_invoice_data(extracted_text):
        """Extrait les données structurées du texte OCR"""
        data = {
            'invoice_number': InvoiceProcessingService._extract_invoice_number(extracted_text),
            'amount': InvoiceProcessingService._extract_amount(extracted_text),
            'dates': InvoiceProcessingService._extract_dates(extracted_text),
        }
        return data

    @staticmethod
    def _extract_invoice_number(text):
        """Extrait le numéro de facture du texte"""
        import re
        # Cherche des patterns communs de numéros de facture
        patterns = [
            r'(?:Facture|Invoice|N°|No)\s*:?\s*([A-Z0-9\-/]+)',
            r'(?:Facture|Invoice)(?:\s+)?(?:N°|No)\.?\s*([A-Z0-9\-/]+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return ""

    @staticmethod
    def _extract_amount(text):
        """Extrait les montants du texte"""
        import re
        # Cherche les montants en euros ou dollars
        pattern = r'(?:Total|Montant|Amount|Grand Total)\s*:?\s*([0-9]+[.,][0-9]{2})\s*(?:€|EUR|$|USD)?'
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            amount_str = match.group(1).replace(',', '.')
            try:
                return float(amount_str)
            except ValueError:
                pass
        return 0.0

    @staticmethod
    def _extract_dates(text):
        """Extrait les dates du texte"""
        import re
        from datetime import datetime
        
        dates = {}
        # Pattern pour dates en format JJ/MM/AAAA ou DD/MM/YYYY
        date_pattern = r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})'
        matches = re.findall(date_pattern, text)
        
        if matches:
            # La première date est généralement la date de facture
            # La dernière est souvent la date d'échéance
            try:
                first_match = matches[0]
                dates['invoice_date'] = datetime(
                    int(first_match[2]), int(first_match[1]), int(first_match[0])
                ).date()
                
                if len(matches) > 1:
                    last_match = matches[-1]
                    dates['due_date'] = datetime(
                        int(last_match[2]), int(last_match[1]), int(last_match[0])
                    ).date()
                else:
                    # Par défaut, 30 jours après la date de facture
                    from datetime import timedelta
                    dates['due_date'] = dates['invoice_date'] + timedelta(days=30)
            except (ValueError, IndexError):
                pass
        
        return dates


class PaymentReminderService:
    """Service pour la gestion des rappels de paiement"""
    
    @staticmethod
    def calculate_reminder_dates(invoice):
        """Calcule les dates pour les rappels"""
        reminders = []
        
        # Rappel 1 jour avant l'échéance
        if invoice.days_until_due == 1:
            reminders.append({
                'type': 'upcoming',
                'days_before_due': 1,
            })
        
        # Rappel 5 jours après l'échéance (en retard)
        if invoice.is_overdue and (timezone.now().date() - invoice.due_date).days >= 5:
            reminders.append({
                'type': 'overdue',
                'days_overdue': (timezone.now().date() - invoice.due_date).days,
            })
        
        return reminders

    @staticmethod
    def should_send_reminder(invoice):
        """Vérifie si un rappel doit être envoyé"""
        if invoice.payment_status == 'paid':
            return False
        
        days_until_due = invoice.days_until_due
        
        # Envoyer un rappel 1 jour avant l'échéance
        if days_until_due == 1:
            return True
        
        # Envoyer un rappel en retard
        if invoice.is_overdue and not invoice.reminder_sent:
            return True
        
        # Envoyer un rappel tous les 7 jours si en retard
        if invoice.is_overdue and invoice.reminder_sent_at:
            days_since_reminder = (timezone.now() - invoice.reminder_sent_at).days
            if days_since_reminder >= 7:
                return True
        
        return False
