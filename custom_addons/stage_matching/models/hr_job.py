from odoo import fields, models


class HrJob(models.Model):
    """Compétences demandées par une offre de stage."""
    _inherit = 'hr.job'

    stage_skill_ids = fields.Many2many(
        'stage.skill', 'hr_job_stage_skill_rel', 'job_id', 'skill_id',
        string="Compétences demandées")
