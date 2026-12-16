from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class StageConvention(models.Model):
    """Convention de stage entre un étudiant, l'université et une entreprise partenaire."""
    _name = 'stage.convention'
    _description = 'Convention de stage'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc, id desc'

    name = fields.Char(string="Référence", required=True, copy=False, readonly=True,
                       default=lambda self: _("Nouvelle"))
    state = fields.Selection([
        ('draft', "Brouillon"),
        ('submitted', "Soumise"),
        ('validated', "Validée"),
        ('signed', "Signée"),
        ('done', "Terminée"),
        ('cancelled', "Annulée"),
    ], string="Statut", default='draft', required=True, tracking=True, copy=False,
       group_expand='_expand_states')

    # --- Étudiant ---
    student_id = fields.Many2one('res.partner', string="Étudiant", required=True, tracking=True)
    student_email = fields.Char(related='student_id.email', string="E-mail de l'étudiant")
    student_phone = fields.Char(related='student_id.phone', string="Téléphone de l'étudiant")
    university = fields.Char(string="Établissement", default="ISG Sousse")
    study_level = fields.Selection([
        ('licence1', "Licence 1"),
        ('licence2', "Licence 2"),
        ('licence3', "Licence 3"),
        ('master1', "Master 1"),
        ('master2', "Master 2"),
    ], string="Niveau d'études", default='licence3')
    specialty = fields.Char(string="Spécialité", default="Informatique de Gestion")
    applicant_id = fields.Many2one('hr.applicant', string="Candidature", copy=False)

    # --- Entreprise et offre ---
    partner_company_id = fields.Many2one(
        'stage.partner.company', string="Entreprise partenaire", required=True, tracking=True,
        domain="[('state', '=', 'partner')]")
    job_id = fields.Many2one(
        'hr.job', string="Offre de stage",
        domain="[('partner_company_id', '=', partner_company_id)]")

    # --- Encadrement ---
    academic_tutor_id = fields.Many2one('res.partner', string="Encadrant académique", tracking=True)
    company_tutor_id = fields.Many2one('res.partner', string="Encadrant professionnel", tracking=True)
    user_id = fields.Many2one('res.users', string="Responsable des stages",
                              default=lambda self: self.env.user, tracking=True)

    # --- Stage ---
    stage_type = fields.Selection([
        ('initiation', "Stage d'initiation"),
        ('perfectionnement', "Stage de perfectionnement"),
        ('pfe', "Projet de fin d'études (PFE)"),
    ], string="Type de stage", default='pfe', required=True)
    subject = fields.Char(string="Sujet du stage", required=True, tracking=True)
    missions = fields.Html(string="Missions")
    date_start = fields.Date(string="Date de début", required=True, tracking=True)
    date_end = fields.Date(string="Date de fin", required=True, tracking=True)
    duration_weeks = fields.Integer(string="Durée (semaines)", compute='_compute_duration_weeks', store=True)
    allowance = fields.Float(string="Gratification mensuelle (DT)")
    working_hours = fields.Char(string="Horaires", default="8h00 - 17h00, du lundi au vendredi")

    # --- Document signé ---
    signed_document = fields.Binary(string="Convention signée (PDF)", attachment=True, copy=False)
    signed_document_name = fields.Char(string="Nom du fichier", copy=False)
    date_signed = fields.Date(string="Date de signature", readonly=True, copy=False)
    note = fields.Text(string="Remarques")

    company_id = fields.Many2one('res.company', string="Société", default=lambda self: self.env.company)

    _dates_check = models.Constraint(
        'CHECK(date_end >= date_start)',
        "La date de fin doit être après la date de début.",
    )

    def _expand_states(self, states, domain):
        # Colonnes du kanban toujours dans l'ordre logique (sans « Annulée »)
        return [key for key, _label in self._fields['state'].selection if key != 'cancelled']

    @api.depends('date_start', 'date_end')
    def _compute_duration_weeks(self):
        for convention in self:
            if convention.date_start and convention.date_end:
                days = (convention.date_end - convention.date_start).days + 1
                convention.duration_weeks = max(1, round(days / 7))
            else:
                convention.duration_weeks = 0

    @api.constrains('allowance')
    def _check_allowance(self):
        for convention in self:
            if convention.allowance < 0:
                raise ValidationError(_("La gratification ne peut pas être négative."))

    @api.onchange('partner_company_id')
    def _onchange_partner_company_id(self):
        if self.job_id and self.job_id.partner_company_id != self.partner_company_id:
            self.job_id = False

    @api.onchange('applicant_id')
    def _onchange_applicant_id(self):
        if self.applicant_id:
            if self.applicant_id.partner_id:
                self.student_id = self.applicant_id.partner_id
            if self.applicant_id.job_id:
                self.job_id = self.applicant_id.job_id
                if self.applicant_id.job_id.partner_company_id:
                    self.partner_company_id = self.applicant_id.job_id.partner_company_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _("Nouvelle")) == _("Nouvelle"):
                vals['name'] = self.env['ir.sequence'].next_by_code('stage.convention') or _("Nouvelle")
        return super().create(vals_list)

    def _creation_message(self):
        return _("Convention de stage créée")

    # --- Cycle de vie ---
    def action_submit(self):
        for convention in self:
            if convention.state != 'draft':
                raise UserError(_("Seule une convention en brouillon peut être soumise."))
        self.write({'state': 'submitted'})

    def action_validate(self):
        for convention in self:
            if convention.state != 'submitted':
                raise UserError(_("Seule une convention soumise peut être validée."))
            if convention.partner_company_id.state != 'partner':
                raise UserError(_("L'entreprise %s n'est pas encore un partenaire validé.",
                                  convention.partner_company_id.name))
        self.write({'state': 'validated'})

    def action_sign(self):
        for convention in self:
            if convention.state != 'validated':
                raise UserError(_("Seule une convention validée peut être signée."))
            if not convention.signed_document:
                raise UserError(_("Ajoutez d'abord la convention signée (PDF) dans l'onglet « Document signé »."))
        self.write({'state': 'signed', 'date_signed': fields.Date.context_today(self)})

    def action_done(self):
        for convention in self:
            if convention.state != 'signed':
                raise UserError(_("Seule une convention signée peut être terminée."))
        self.write({'state': 'done'})

    def action_cancel(self):
        for convention in self:
            if convention.state == 'done':
                raise UserError(_("Une convention terminée ne peut pas être annulée."))
        self.write({'state': 'cancelled'})

    def action_reset_draft(self):
        self.write({'state': 'draft', 'date_signed': False})

    def unlink(self):
        for convention in self:
            if convention.state not in ('draft', 'cancelled'):
                raise UserError(_("Vous ne pouvez supprimer qu'une convention en brouillon ou annulée."))
        return super().unlink()
