from odoo import api, fields, models, _


class StagePartnerCompany(models.Model):
    """Ajoute les conventions et les utilisateurs sur la fiche de l'entreprise partenaire."""
    _inherit = 'stage.partner.company'

    convention_ids = fields.One2many('stage.convention', 'partner_company_id', string="Conventions")
    convention_count = fields.Integer(string="Nombre de conventions", compute='_compute_convention_count')
    user_ids = fields.Many2many(
        'res.users', 'stage_partner_company_users_rel', 'company_id', 'user_id',
        string="Utilisateurs de l'entreprise",
        help="Comptes Odoo de l'entreprise : ils voient uniquement les conventions de leur entreprise.")

    @api.depends('convention_ids')
    def _compute_convention_count(self):
        for company in self:
            company.convention_count = len(company.convention_ids)

    def action_open_conventions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Conventions de stage"),
            'res_model': 'stage.convention',
            'view_mode': 'list,form',
            'domain': [('partner_company_id', '=', self.id)],
            'context': {'default_partner_company_id': self.id},
        }
