from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import (
    ListView, DetailView, CreateView, UpdateView, DeleteView, TemplateView
)
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.db.models import Q, Sum, Count
from django.db.models.functions import TruncMonth
from django.utils import timezone
from django.contrib import messages
from django.http import JsonResponse, FileResponse
from datetime import timedelta
import json
import mimetypes

from .models import Client, Invoice, Payment, EmailReminder
from .forms import (
    ClientForm, InvoiceForm, InvoiceUploadForm, PaymentForm, InvoiceFilterForm
)
from .services import OCRService, InvoiceProcessingService, PaymentReminderService
from .tasks import process_invoice_ocr, send_payment_reminder_emails  # Fixed function name from send_payment_reminders to send_payment_reminder_emails

# ============= Dashboard Views =============

class DashboardView(TemplateView):
    """Vue du tableau de bord principal"""
    template_name = 'invoices/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        today = timezone.now().date()
        
        # Statistiques générales
        invoices = Invoice.objects.all()
        
        context['total_invoices'] = invoices.count()
        context['total_revenue'] = invoices.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
        context['total_paid'] = invoices.aggregate(Sum('paid_amount'))['paid_amount__sum'] or 0
        context['total_pending'] = context['total_revenue'] - context['total_paid']
        
        if context['total_revenue'] > 0:
            context['payment_percentage'] = round((context['total_paid'] / context['total_revenue']) * 100, 1)
        else:
            context['payment_percentage'] = 0
        
        # Statuts
        context['paid_count'] = invoices.filter(payment_status='paid').count()
        context['pending_count'] = invoices.filter(payment_status='pending').count()
        context['partial_count'] = invoices.filter(payment_status='partial').count()
        context['overdue_count'] = invoices.filter(payment_status='overdue').count()
        
        # Calculated value for total pending invoices (pending + partial)
        context['pending_and_partial_count'] = context['pending_count'] + context['partial_count']
        
        # Factures récentes
        context['recent_invoices'] = invoices.order_by('-invoice_date')[:5]
        
        # Factures en retard
        context['overdue_invoices'] = invoices.filter(
            payment_status__in=['pending', 'partial', 'overdue'],
            due_date__lt=today
        ).order_by('due_date')[:5]
        
        # Factures à venir (7 jours)
        context['upcoming_invoices'] = invoices.filter(
            payment_status__in=['pending', 'partial'],
            due_date__gte=today,
            due_date__lte=today + timedelta(days=7)
        ).order_by('due_date')[:5]
        
        # Clients principaux
        context['top_clients'] = Client.objects.annotate(
            invoice_count=Count('invoices'),
            total_due=Sum('invoices__total_amount')
        ).order_by('-total_due')[:5]
        
        return context


class InvoiceListView(ListView):
    """Liste de toutes les factures"""
    model = Invoice
    template_name = 'invoices/invoice_list.html'
    paginate_by = 20
    context_object_name = 'invoices'
    
    def get_queryset(self):
        queryset = Invoice.objects.all().select_related('client').order_by('-invoice_date')
        
        # Filtrage
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(payment_status=status)
        
        client_id = self.request.GET.get('client')
        if client_id:
            queryset = queryset.filter(client_id=client_id)
        
        from_date = self.request.GET.get('from_date')
        if from_date:
            queryset = queryset.filter(invoice_date__gte=from_date)
        
        to_date = self.request.GET.get('to_date')
        if to_date:
            queryset = queryset.filter(invoice_date__lte=to_date)
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filter_form'] = InvoiceFilterForm(self.request.GET)
        return context


class InvoiceDetailView(DetailView):
    """Détails d'une facture"""
    model = Invoice
    template_name = 'invoices/invoice_detail.html'
    context_object_name = 'invoice'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invoice = self.get_object()
        context['payments'] = invoice.payments.all().order_by('-payment_date')
        context['reminders'] = invoice.email_reminders.all().order_by('-created_at')
        context['payment_form'] = PaymentForm()
        return context


# ============= Invoice Views =============

class InvoiceCreateView(CreateView):
    """Créer une nouvelle facture"""
    model = Invoice
    form_class = InvoiceForm
    template_name = 'invoices/invoice_form.html'
    success_url = reverse_lazy('invoice-list')
    
    def form_valid(self, form):
        messages.success(self.request, 'Facture créée avec succès.')
        return super().form_valid(form)


class InvoiceUploadView(CreateView):
    """Télécharger et traiter une facture avec OCR"""
    model = Invoice
    form_class = InvoiceUploadForm
    template_name = 'invoices/invoice_upload.html'
    success_url = reverse_lazy('invoice-list')
    
    def form_valid(self, form):
        invoice = form.save(commit=False)
        
        # Générer un numéro de facture par défaut si absent
        if not invoice.invoice_number:
            last_invoice = Invoice.objects.all().order_by('-id').first()
            if last_invoice:
                # Incrémenter le dernier numéro
                invoice.invoice_number = f"FAC-{timezone.now().year}-{last_invoice.id + 1:04d}"
            else:
                invoice.invoice_number = f"FAC-{timezone.now().year}-0001"
        
        invoice.save()
        
        # Traiter l'OCR de manière asynchrone
        process_invoice_ocr.delay(invoice.id)
        
        messages.success(self.request, 'Facture téléchargée. L\'extraction OCR est en cours...')
        return redirect('invoice-detail', pk=invoice.id)


class InvoiceUpdateView(UpdateView):
    """Éditer une facture"""
    model = Invoice
    form_class = InvoiceForm
    template_name = 'invoices/invoice_form.html'
    success_url = reverse_lazy('invoice-list')
    
    def form_valid(self, form):
        messages.success(self.request, 'Facture mise à jour avec succès.')
        return super().form_valid(form)


class InvoiceDeleteView(DeleteView):
    """Supprimer une facture"""
    model = Invoice
    template_name = 'invoices/invoice_confirm_delete.html'
    success_url = reverse_lazy('invoice-list')
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Facture supprimée avec succès.')
        return super().delete(request, *args, **kwargs)


class InvoiceDownloadView(DetailView):
    """Télécharger le fichier de facture avec les bons headers"""
    model = Invoice
    
    def get(self, request, *args, **kwargs):
        invoice = self.get_object()
        
        if not invoice.invoice_file:
            messages.error(request, 'Aucun fichier associé à cette facture.')
            return redirect('invoice-detail', pk=invoice.id)
        
        try:
            file_path = invoice.invoice_file.path
            
            # Debug logging
            import os
            print(f"[v0] Download attempt: Invoice {invoice.id}, File path: {file_path}")
            print(f"[v0] File exists: {os.path.exists(file_path)}")
            
            if not os.path.exists(file_path):
                print(f"[v0] File not found at path: {file_path}")
                messages.error(request, f'Fichier introuvable: {file_path}')
                return redirect('invoice-detail', pk=invoice.id)
            
            # Generate filename
            file_ext = invoice.invoice_file.name.split('.')[-1] if '.' in invoice.invoice_file.name else 'pdf'
            file_name = f"{invoice.invoice_number}.{file_ext}"
            
            # Determine content type
            content_type, _ = mimetypes.guess_type(file_path)
            if not content_type:
                content_type = 'application/octet-stream'
            
            print(f"[v0] Serving file: {file_name}, Content-Type: {content_type}")
            
            # Create response with proper headers for download
            response = FileResponse(
                open(file_path, 'rb'),
                content_type=content_type,
                as_attachment=True,
                filename=file_name
            )
            return response
        except Exception as e:
            print(f"[v0] Download error: {str(e)}")
            messages.error(request, f'Erreur lors du téléchargement: {str(e)}')
            return redirect('invoice-detail', pk=invoice.id)


class SendInvoiceEmailView(DetailView):
    """Envoyer la facture par email au client"""
    model = Invoice
    
    def post(self, request, *args, **kwargs):
        invoice = self.get_object()
        
        try:
            from django.core.mail import send_mail
            from django.template.loader import render_to_string
            from django.conf import settings
            
            # Préparer le contexte email
            context = {
                'invoice': invoice,
                'client': invoice.client,
                'remaining_amount': invoice.remaining_amount,
            }
            
            # Rendre le template email
            message = render_to_string('invoices/email/invoice_notification.html', context)
            
            # Envoyer l'email
            send_mail(
                subject=f"Facture {invoice.invoice_number}",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[invoice.client.email],
                html_message=message,
                fail_silently=False,
            )
            
            # Enregistrer le rappel
            EmailReminder.objects.create(
                invoice=invoice,
                recipient=invoice.client.email,
                reminder_type='payment_confirmation',
                subject=f"Facture {invoice.invoice_number}",
                message=message,
                is_sent=True,
                sent_at=timezone.now()
            )
            
            messages.success(request, f'Facture envoyée avec succès à {invoice.client.email}')
        except Exception as e:
            messages.error(request, f'Erreur lors de l\'envoi de la facture: {str(e)}')
        
        return redirect('invoice-detail', pk=invoice.id)


class SendReminderEmailView(DetailView):
    """Envoyer un rappel de paiement par email"""
    model = Invoice
    
    def post(self, request, *args, **kwargs):
        invoice = self.get_object()
        
        try:
            from django.core.mail import send_mail
            from django.template.loader import render_to_string
            from django.conf import settings
            
            # Préparer le contexte email
            context = {
                'invoice': invoice,
                'client': invoice.client,
                'remaining_amount': invoice.remaining_amount,
            }
            
            # Rendre le template email
            message = render_to_string('invoices/email/payment_reminder.html', context)
            
            # Envoyer l'email
            send_mail(
                subject=f"Rappel : Facture {invoice.invoice_number} en attente de paiement",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[invoice.client.email],
                html_message=message,
                fail_silently=False,
            )
            
            # Enregistrer le rappel
            EmailReminder.objects.create(
                invoice=invoice,
                recipient=invoice.client.email,
                reminder_type='overdue',
                subject=f"Rappel : Facture {invoice.invoice_number}",
                message=message,
                is_sent=True,
                sent_at=timezone.now()
            )
            
            # Mettre à jour la facture
            invoice.reminder_sent = True
            invoice.reminder_sent_at = timezone.now()
            invoice.save()
            
            messages.success(request, f'Rappel envoyé avec succès à {invoice.client.email}')
        except Exception as e:
            messages.error(request, f'Erreur lors de l\'envoi du rappel: {str(e)}')
        
        return redirect('invoice-detail', pk=invoice.id)


# ============= Client Views =============

class ClientListView(ListView):
    """Liste de tous les clients"""
    model = Client
    template_name = 'invoices/client_list.html'
    paginate_by = 20
    context_object_name = 'clients'
    
    def get_queryset(self):
        queryset = Client.objects.all().annotate(
            invoice_count=Count('invoices'),
            total_amount=Sum('invoices__total_amount')
        ).order_by('-total_amount')
        
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(email__icontains=search)
            )
        
        return queryset


class ClientDetailView(DetailView):
    """Détails d'un client"""
    model = Client
    template_name = 'invoices/client_detail.html'
    context_object_name = 'client'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        client = self.get_object()
        context['invoices'] = client.invoices.all().order_by('-invoice_date')
        context['total_invoices'] = context['invoices'].count()
        context['total_amount'] = context['invoices'].aggregate(Sum('total_amount'))['total_amount__sum'] or 0
        context['paid_amount'] = context['invoices'].aggregate(Sum('paid_amount'))['paid_amount__sum'] or 0
        context['pending_amount'] = context['total_amount'] - context['paid_amount']
        return context


class ClientCreateView(CreateView):
    """Créer un nouveau client"""
    model = Client
    form_class = ClientForm
    template_name = 'invoices/client_form.html'
    success_url = reverse_lazy('client-list')
    
    def form_valid(self, form):
        messages.success(self.request, 'Client créé avec succès.')
        return super().form_valid(form)


class ClientUpdateView(UpdateView):
    """Éditer un client"""
    model = Client
    form_class = ClientForm
    template_name = 'invoices/client_form.html'
    success_url = reverse_lazy('client-list')
    
    def form_valid(self, form):
        messages.success(self.request, 'Client mis à jour avec succès.')
        return super().form_valid(form)


# ============= Payment Views =============

class PaymentCreateView(CreateView):
    """Enregistrer un paiement pour une facture"""
    model = Payment
    form_class = PaymentForm
    template_name = 'invoices/payment_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invoice = get_object_or_404(Invoice, pk=self.kwargs['invoice_pk'])
        context['invoice'] = invoice
        return context
    
    def form_valid(self, form):
        payment = form.save(commit=False)
        invoice = get_object_or_404(Invoice, pk=self.kwargs['invoice_pk'])
        payment.invoice = invoice
        payment.save()
        
        # Mettre à jour le statut de la facture
        invoice.update_payment_status()
        
        messages.success(self.request, 'Paiement enregistré avec succès.')
        return redirect('invoice-detail', pk=invoice.id)
    
    def get_success_url(self):
        invoice = get_object_or_404(Invoice, pk=self.kwargs['invoice_pk'])
        return reverse_lazy('invoice-detail', args=[invoice.id])


# ============= Analysis Views =============

class AnalyticsView(TemplateView):
    """Vue d'analyse des dépenses et revenus"""
    template_name = 'invoices/analytics.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invoices = Invoice.objects.all()
        
        # Statistiques globales
        context['total_revenue'] = invoices.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
        context['total_paid'] = invoices.aggregate(Sum('paid_amount'))['paid_amount__sum'] or 0
        context['total_pending'] = context['total_revenue'] - context['total_paid']
        
        if context['total_revenue'] > 0:
            context['payment_percentage'] = round((context['total_paid'] / context['total_revenue']) * 100, 1)
        else:
            context['payment_percentage'] = 0
        
        # Données pour graphiques (par mois)
        monthly_data = invoices.annotate(
            month=TruncMonth('invoice_date')
        ).values('month').annotate(
            total=Sum('total_amount'),
            paid=Sum('paid_amount')
        ).order_by('month')
        
        context['monthly_revenue'] = list(monthly_data)
        
        # Top clients
        context['top_clients'] = Client.objects.annotate(
            total_amount=Sum('invoices__total_amount'),
            invoice_count=Count('invoices')
        ).order_by('-total_amount')[:10]
        
        return context
