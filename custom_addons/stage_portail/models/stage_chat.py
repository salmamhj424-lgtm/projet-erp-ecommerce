import secrets

from odoo import api, fields, models

INTENTS = [
    ('offres', "Recherche d'offres"),
    ('candidature', "Suivi de candidature"),
    ('convention', "Question sur les conventions"),
    ('partenariat', "Entreprise intéressée"),
    ('contact', "Demande de contact"),
    ('autre', "Autre"),
]


class StageChatSession(models.Model):
    """Une conversation du chatbot du site (WF2), enregistrée pour le suivi."""
    _name = 'stage.chat.session'
    _description = "Conversation du chatbot StageConnect"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'last_message_date desc, id desc'

    name = fields.Char(string="Conversation", required=True, readonly=True, copy=False,
                       default=lambda self: self.env['ir.sequence'].next_by_code('stage.chat.session') or "Nouvelle")
    token = fields.Char(string="Jeton de session", required=True, readonly=True, copy=False, index=True,
                        default=lambda self: secrets.token_urlsafe(24), groups='base.group_system')
    visitor_email = fields.Char(string="E-mail du visiteur")
    visitor_name = fields.Char(string="Nom du visiteur")
    user_id = fields.Many2one('res.users', string="Utilisateur connecté", readonly=True)
    message_line_ids = fields.One2many('stage.chat.message', 'session_id', string="Messages")
    message_count = fields.Integer(string="Nombre de messages", compute='_compute_message_count', store=True)
    last_intent = fields.Selection(INTENTS, string="Dernière intention", readonly=True)
    last_message_date = fields.Datetime(string="Dernier message", readonly=True)
    lead_id = fields.Many2one('crm.lead', string="Piste CRM créée", readonly=True)
    state = fields.Selection([
        ('open', "En cours"),
        ('human', "Transférée à un humain"),
        ('closed', "Terminée"),
    ], string="État", default='open', required=True, tracking=True)

    @api.depends('message_line_ids')
    def _compute_message_count(self):
        for session in self:
            session.message_count = len(session.message_line_ids)

    def _add_message(self, role, content, intent=False):
        self.ensure_one()
        self.env['stage.chat.message'].create({
            'session_id': self.id,
            'role': role,
            'content': content,
            'intent': intent or False,
        })
        vals = {'last_message_date': fields.Datetime.now()}
        if intent:
            vals['last_intent'] = intent
        self.write(vals)

    def _history(self, limit=10):
        """Les derniers échanges, envoyés à n8n comme « mémoire » de l'agent IA."""
        self.ensure_one()
        lines = self.message_line_ids.sorted('id')[-limit:]
        return [{'role': line.role, 'content': line.content} for line in lines]

    def action_close(self):
        self.write({'state': 'closed'})


class StageChatMessage(models.Model):
    _name = 'stage.chat.message'
    _description = "Message du chatbot StageConnect"
    _order = 'id'

    session_id = fields.Many2one('stage.chat.session', string="Conversation", required=True,
                                 ondelete='cascade', index=True)
    role = fields.Selection([('user', "Visiteur"), ('assistant', "Assistant IA")],
                            string="Auteur", required=True)
    content = fields.Text(string="Message", required=True)
    intent = fields.Selection(INTENTS, string="Intention détectée")
    create_date = fields.Datetime(string="Date", readonly=True)
