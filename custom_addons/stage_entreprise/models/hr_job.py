from odoo import fields, models


class HrJob(models.Model):
    """Une offre de stage (poste) est rattachée à une entreprise partenaire."""
    _inherit = 'hr.job'

    partner_company_id = fields.Many2one(
        'stage.partner.company', string="Entreprise partenaire",
        index=True, ondelete='set null')
