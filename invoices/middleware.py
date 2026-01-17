"""Middleware personnalisé"""
from django.utils.deprecation import MiddlewareMixin
import logging

logger = logging.getLogger(__name__)


class LoggingMiddleware(MiddlewareMixin):
    """Middleware pour logger les requêtes"""

    def process_request(self, request):
        logger.info(f"Request: {request.method} {request.path}")
        return None

    def process_response(self, request, response):
        logger.info(f"Response: {request.method} {request.path} - {response.status_code}")
        return response
