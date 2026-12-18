from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    stage_chatbot_webhook_url = fields.Char(
        string="URL du webhook n8n du chatbot",
        config_parameter='stage_portail.chatbot_webhook_url',
        help="Adresse du workflow n8n WF2, vue depuis le conteneur Odoo "
             "(ex. http://n8n:5678/webhook/stage-chatbot).")
