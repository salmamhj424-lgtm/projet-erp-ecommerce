from odoo import api, fields, models


class HrJob(models.Model):
    """Informations de l'offre de stage affichées sur le site public."""
    _inherit = 'hr.job'

    stage_published = fields.Boolean(
        string="Publiée sur le portail", copy=False,
        help="Si coché, l'offre apparaît sur la page publique /stages.")
    stage_duration_weeks = fields.Integer(string="Durée (semaines)", default=8)
    stage_allowance = fields.Float(
        string="Rémunération mensuelle (DT)", digits=(10, 0),
        help="Laisser 0 pour un stage non rémunéré.")
    stage_city = fields.Char(
        string="Ville du stage", compute='_compute_stage_city', store=True, readonly=False,
        help="Par défaut, la ville de l'entreprise partenaire.")
    stage_sector = fields.Selection(
        related='partner_company_id.sector', string="Domaine", store=True)

    _stage_duration_positive = models.Constraint(
        'CHECK(stage_duration_weeks >= 0)',
        "La durée du stage ne peut pas être négative.",
    )
    _stage_allowance_positive = models.Constraint(
        'CHECK(stage_allowance >= 0)',
        "La rémunération ne peut pas être négative.",
    )

    @api.depends('partner_company_id.city')
    def _compute_stage_city(self):
        for job in self:
            if not job.stage_city and job.partner_company_id.city:
                job.stage_city = job.partner_company_id.city

    def action_toggle_stage_published(self):
        for job in self:
            job.stage_published = not job.stage_published
