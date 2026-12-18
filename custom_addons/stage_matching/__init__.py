import secrets

from . import models
from . import controllers


def post_init_hook(env):
    """À l'installation : crée le jeton secret partagé entre Odoo et n8n."""
    params = env['ir.config_parameter'].sudo()
    if not params.get_param('stage_matching.api_token'):
        params.set_param('stage_matching.api_token', secrets.token_urlsafe(32))
    if not params.get_param('stage_matching.webhook_url'):
        params.set_param('stage_matching.webhook_url', 'http://n8n:5678/webhook/stage-matching')
    if not params.get_param('stage_matching.callback_base_url'):
        params.set_param('stage_matching.callback_base_url', 'http://odoo:8069')
