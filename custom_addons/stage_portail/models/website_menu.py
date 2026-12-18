from odoo import api, models


class WebsiteMenu(models.Model):
    _inherit = 'website.menu'

    @api.model
    def _stage_portail_remove_jobs_menu(self):
        """Retire le menu « Postes » (/jobs) ajouté par le module Recrutement en ligne :
        les offres de stage sont déjà sur la page /stages du menu « Stages »."""
        self.sudo().search([('url', '=', '/jobs')]).unlink()
        return True
