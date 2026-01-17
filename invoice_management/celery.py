"""Configuration Celery pour Django"""
import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'invoice_management.settings')

app = Celery('invoice_management')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Configuration des tâches planifiées
app.conf.beat_schedule = {
    'send-payment-reminders-daily': {
        'task': 'invoices.tasks.send_payment_reminder_emails',
        'schedule': crontab(hour=9, minute=0),  # Chaque jour à 9h
    },
    'check-overdue-invoices': {
        'task': 'invoices.tasks.send_payment_reminder_emails',
        'schedule': crontab(hour=14, minute=0),  # Chaque jour à 14h
    },
}

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
