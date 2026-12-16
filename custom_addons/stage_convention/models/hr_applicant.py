from odoo import fields, models, _


class HrApplicant(models.Model):
    """Depuis une candidature, on peut créer directement la convention de stage."""
    _inherit = 'hr.applicant'

    convention_ids = fields.One2many('stage.convention', 'applicant_id', string="Conventions de stage")
    convention_count = fields.Integer(compute='_compute_convention_count')

    def _compute_convention_count(self):
        for applicant in self:
            applicant.convention_count = len(applicant.convention_ids)

    def action_create_convention(self):
        self.ensure_one()
        job = self.job_id
        return {
            'type': 'ir.actions.act_window',
            'name': _("Nouvelle convention de stage"),
            'res_model': 'stage.convention',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_applicant_id': self.id,
                'default_student_id': self.partner_id.id,
                'default_job_id': job.id,
                'default_partner_company_id': job.partner_company_id.id,
                'default_subject': job.name,
            },
        }

    def action_open_conventions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Conventions de stage"),
            'res_model': 'stage.convention',
            'view_mode': 'list,form',
            'domain': [('applicant_id', '=', self.id)],
        }
