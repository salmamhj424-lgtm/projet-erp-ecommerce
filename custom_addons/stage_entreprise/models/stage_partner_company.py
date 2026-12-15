from odoo import api, fields, models, _
from odoo.exceptions import UserError


class StagePartnerCompany(models.Model):
    """Entreprise partenaire qui accueille des stagiaires."""
    _name = 'stage.partner.company'
    _description = 'Entreprise partenaire'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    # --- Informations générales ---
    name = fields.Char(string="Nom de l'entreprise", required=True, tracking=True)
    logo = fields.Image(string="Logo", max_width=256, max_height=256)
    active = fields.Boolean(default=True)
    partner_id = fields.Many2one(
        'res.partner', string="Fiche contact",
        help="Fiche de l'entreprise dans les Contacts d'Odoo.")
    sector = fields.Selection([
        ('informatique', "Informatique"),
        ('finance', "Banque / Finance"),
        ('marketing', "Marketing / Communication"),
        ('industrie', "Industrie"),
        ('telecom', "Télécommunications"),
        ('sante', "Santé"),
        ('commerce', "Commerce"),
        ('autre', "Autre"),
    ], string="Secteur d'activité", required=True, default='informatique', tracking=True)
    city = fields.Char(string="Ville", tracking=True)
    country_id = fields.Many2one(
        'res.country', string="Pays",
        default=lambda self: self.env.ref('base.tn', raise_if_not_found=False))
    website = fields.Char(string="Site web")
    description = fields.Html(string="Présentation")

    # --- Contact ---
    contact_name = fields.Char(string="Personne à contacter")
    email = fields.Char(string="E-mail")
    phone = fields.Char(string="Téléphone")
    user_id = fields.Many2one(
        'res.users', string="Responsable des stages",
        default=lambda self: self.env.user, tracking=True)

    # --- Partenariat ---
    state = fields.Selection([
        ('prospect', "Prospect"),
        ('partner', "Partenaire"),
        ('inactive', "Inactive"),
    ], string="Statut", default='prospect', required=True, tracking=True)
    capacity = fields.Integer(string="Capacité d'accueil (stagiaires / an)", default=1)
    interns_count = fields.Integer(string="Stagiaires déjà accueillis")
    opportunity_id = fields.Many2one(
        'crm.lead', string="Opportunité CRM", readonly=True, copy=False,
        groups='stage_entreprise.group_stage_manager')

    # --- Offres de stage liées (postes du module Recrutement) ---
    job_ids = fields.One2many('hr.job', 'partner_company_id', string="Offres de stage")
    job_count = fields.Integer(string="Nombre d'offres", compute='_compute_job_count')

    _name_uniq = models.Constraint(
        'unique(name)',
        "Cette entreprise partenaire existe déjà.",
    )
    _capacity_positive = models.Constraint(
        'CHECK(capacity >= 0)',
        "La capacité d'accueil doit être positive.",
    )

    @api.depends('job_ids')
    def _compute_job_count(self):
        for company in self:
            company.job_count = len(company.job_ids)

    def _creation_message(self):
        return _("Entreprise partenaire créée")

    # --- Boutons du statut ---
    def action_set_partner(self):
        self.write({'state': 'partner'})

    def action_set_inactive(self):
        self.write({'state': 'inactive'})

    def action_set_prospect(self):
        self.write({'state': 'prospect'})

    # --- Lien avec le CRM ---
    def action_create_opportunity(self):
        """Crée une opportunité de partenariat dans le CRM."""
        self.ensure_one()
        if self.opportunity_id:
            raise UserError(_("Une opportunité existe déjà pour cette entreprise."))
        lead = self.env['crm.lead'].create({
            'name': _("Partenariat stages - %s", self.name),
            'type': 'opportunity',
            'partner_id': self.partner_id.id,
            'partner_name': self.name,
            'contact_name': self.contact_name,
            'email_from': self.email,
            'phone': self.phone,
            'website': self.website,
            'city': self.city,
            'country_id': self.country_id.id,
            'user_id': self.user_id.id,
        })
        self.opportunity_id = lead
        self.message_post(body=_("Opportunité CRM créée : %s", lead.name))
        return self.action_open_opportunity()

    def action_open_opportunity(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Opportunité"),
            'res_model': 'crm.lead',
            'res_id': self.opportunity_id.id,
            'view_mode': 'form',
        }

    def action_open_jobs(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Offres de stage"),
            'res_model': 'hr.job',
            'view_mode': 'list,form',
            'domain': [('partner_company_id', '=', self.id)],
            'context': {'default_partner_company_id': self.id},
        }
