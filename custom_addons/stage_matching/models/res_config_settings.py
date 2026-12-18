import secrets

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    """Réglages de la liaison Odoo <-> n8n (Recrutement > Configuration > Paramètres)."""
    _inherit = 'res.config.settings'

    stage_matching_webhook_url = fields.Char(
        string="URL du webhook n8n",
        config_parameter='stage_matching.webhook_url',
        help="Adresse du workflow n8n qui analyse le CV, vue depuis le conteneur Odoo "
             "(ex. http://n8n:5678/webhook/stage-matching).")
    stage_matching_callback_base_url = fields.Char(
        string="URL d'Odoo vue par n8n",
        config_parameter='stage_matching.callback_base_url',
        help="Adresse d'Odoo vue depuis le conteneur n8n (ex. http://odoo:8069).")
    stage_matching_api_token = fields.Char(
        string="Jeton secret",
        config_parameter='stage_matching.api_token',
        help="Jeton partagé : n8n doit l'envoyer dans l'en-tête X-StageConnect-Token.")

    def action_stage_matching_new_token(self):
        self.env['ir.config_parameter'].sudo().set_param(
            'stage_matching.api_token', secrets.token_urlsafe(32))
        return {'type': 'ir.actions.client', 'tag': 'reload'}
