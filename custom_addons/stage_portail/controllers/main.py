import base64
import logging
import re

from odoo import SUPERUSER_ID, _, http
from odoo.http import request

_logger = logging.getLogger(__name__)

MAX_CV_SIZE = 5 * 1024 * 1024  # 5 Mo
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Filtre « durée » : clé -> (min, max) en semaines
DURATIONS = {
    'court': (0, 4, "4 semaines ou moins"),
    'moyen': (5, 12, "5 à 12 semaines"),
    'long': (13, 1000, "Plus de 12 semaines"),
}
# Score IA minimum pour qu'un candidat soit « présélectionné » dans l'espace entreprise
PRESELECTION_SCORE = 40


class StagePortal(http.Controller):

    # ------------------------------------------------------------------
    # Outils
    # ------------------------------------------------------------------
    def _published_jobs(self):
        return request.env['hr.job'].sudo().search([
            ('stage_published', '=', True),
            ('active', '=', True),
            ('partner_company_id.state', '=', 'partner'),
        ])

    def _get_published_job(self, job_id):
        job = request.env['hr.job'].sudo().browse(job_id).exists()
        if not job or not job.stage_published or job.partner_company_id.state != 'partner':
            return None
        return job

    def _sectors(self):
        return request.env['stage.partner.company']._fields['sector'].selection

    # ------------------------------------------------------------------
    # Page /stages : liste des offres avec filtres
    # ------------------------------------------------------------------
    @http.route('/stages', type='http', auth='public', website=True, sitemap=True)
    def stages(self, domaine=None, ville=None, duree=None, remuneration=None, **kw):
        domain = [
            ('stage_published', '=', True),
            ('active', '=', True),
            ('partner_company_id.state', '=', 'partner'),
        ]
        if domaine:
            domain.append(('stage_sector', '=', domaine))
        if ville:
            domain.append(('stage_city', '=ilike', ville))
        if duree in DURATIONS:
            low, high, _label = DURATIONS[duree]
            domain += [('stage_duration_weeks', '>=', low), ('stage_duration_weeks', '<=', high)]
        if remuneration == 'oui':
            domain.append(('stage_allowance', '>', 0))
        elif remuneration == 'non':
            domain.append(('stage_allowance', '=', 0))

        jobs = request.env['hr.job'].sudo().search(domain, order='create_date desc')
        cities = sorted({c for c in self._published_jobs().mapped('stage_city') if c})
        return request.render('stage_portail.stages_list', {
            'jobs': jobs,
            'sectors': self._sectors(),
            'sector_labels': dict(self._sectors()),
            'cities': cities,
            'durations': [(k, v[2]) for k, v in DURATIONS.items()],
            'filters': {'domaine': domaine or '', 'ville': ville or '',
                        'duree': duree or '', 'remuneration': remuneration or ''},
        })

    # ------------------------------------------------------------------
    # Page /stages/<id> : détail d'une offre + formulaire « Postuler »
    # ------------------------------------------------------------------
    @http.route('/stages/<int:job_id>', type='http', auth='public', website=True, sitemap=False)
    def stage_detail(self, job_id, **kw):
        job = self._get_published_job(job_id)
        if not job:
            raise request.not_found()
        return request.render('stage_portail.stage_detail', {
            'job': job,
            'sector_labels': dict(self._sectors()),
            'error': {},
            'values': {},
        })

    @http.route('/stages/<int:job_id>/postuler', type='http', auth='public', website=True,
                methods=['POST'], sitemap=False)
    def stage_apply(self, job_id, **post):
        job = self._get_published_job(job_id)
        if not job:
            raise request.not_found()

        name = (post.get('name') or '').strip()
        email = (post.get('email') or '').strip()
        phone = (post.get('phone') or '').strip()
        message = (post.get('message') or '').strip()
        cv = request.httprequest.files.get('cv')

        # 1. Vérifier le formulaire
        error = {}
        if not name:
            error['name'] = _("Indiquez votre nom complet.")
        if not EMAIL_RE.match(email):
            error['email'] = _("Indiquez une adresse e-mail valide.")
        cv_data = cv.read() if cv else b''
        if not cv_data:
            error['cv'] = _("Joignez votre CV au format PDF.")
        elif len(cv_data) > MAX_CV_SIZE:
            error['cv'] = _("Le CV ne doit pas dépasser 5 Mo.")
        elif not cv_data.startswith(b'%PDF'):
            error['cv'] = _("Le CV doit être un fichier PDF.")
        if error:
            return request.render('stage_portail.stage_detail', {
                'job': job,
                'sector_labels': dict(self._sectors()),
                'error': error,
                'values': {'name': name, 'email': email, 'phone': phone, 'message': message},
            })

        # 2. Créer la candidature dans le module Recrutement (au nom d'OdooBot)
        env = request.env(user=SUPERUSER_ID)
        notes = _("<p>Candidature reçue depuis le portail web StageConnect.</p>")
        if message:
            notes += "<p>%s</p>" % (
                message.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))
        applicant = env['hr.applicant'].create({
            'partner_name': name,
            'email_from': email,
            'partner_phone': phone,
            'job_id': job.id,
            'applicant_notes': notes,
        })
        filename = re.sub(r'[^\w.\- ]', '_', cv.filename or 'CV.pdf')
        if not filename.lower().endswith('.pdf'):
            filename += '.pdf'
        env['ir.attachment'].create({
            'name': filename,
            'datas': base64.b64encode(cv_data),
            'mimetype': 'application/pdf',
            'res_model': 'hr.applicant',
            'res_id': applicant.id,
        })

        # 3. Lancer automatiquement l'analyse IA (module 3 + workflow n8n WF1)
        try:
            applicant.action_analyze_ai()
        except Exception as error_ai:  # l'analyse ne doit jamais bloquer la candidature
            _logger.warning("Portail : analyse IA non lancée pour la candidature %s : %s",
                            applicant.id, error_ai)

        return request.redirect('/stages/merci?offre=%s&ref=CAND-%05d' % (job.id, applicant.id))

    @http.route('/stages/merci', type='http', auth='public', website=True, sitemap=False)
    def stage_thanks(self, offre=None, ref=None, **kw):
        job = self._get_published_job(int(offre)) if offre and str(offre).isdigit() else None
        reference = ref if ref and re.fullmatch(r'CAND-\d{5,}', ref) else None
        return request.render('stage_portail.apply_thanks', {'job': job, 'reference': reference})

    # ------------------------------------------------------------------
    # Page /entreprises : entreprises partenaires et leurs offres
    # ------------------------------------------------------------------
    @http.route('/entreprises', type='http', auth='public', website=True, sitemap=True)
    def companies(self, **kw):
        companies = request.env['stage.partner.company'].sudo().search(
            [('state', '=', 'partner')], order='name')
        return request.render('stage_portail.companies_list', {
            'companies': companies,
            'sector_labels': dict(self._sectors()),
        })

    @http.route('/entreprises/<int:company_id>', type='http', auth='public', website=True,
                sitemap=False)
    def company_detail(self, company_id, **kw):
        company = request.env['stage.partner.company'].sudo().browse(company_id).exists()
        if not company or company.state != 'partner':
            raise request.not_found()
        jobs = company.job_ids.filtered(lambda j: j.stage_published and j.active)
        return request.render('stage_portail.company_detail', {
            'company': company,
            'jobs': jobs,
            'sector_labels': dict(self._sectors()),
        })

    # ------------------------------------------------------------------
    # Page /mon-espace : espace de l'entreprise connectée
    # ------------------------------------------------------------------
    @http.route('/mon-espace', type='http', auth='user', website=True, sitemap=False)
    def company_space(self, **kw):
        user = request.env.user
        # Seules les entreprises dont l'utilisateur fait partie (module 2 : user_ids)
        companies = request.env['stage.partner.company'].sudo().search(
            [('user_ids', 'in', user.id)])
        jobs = companies.mapped('job_ids').filtered('active')
        applicants = request.env['hr.applicant'].sudo().search([
            ('job_id', 'in', jobs.ids),
            ('ai_state', '=', 'done'),
            ('ai_score', '>=', PRESELECTION_SCORE),
        ], order='ai_score desc')
        counts = {job.id: request.env['hr.applicant'].sudo().search_count(
            [('job_id', '=', job.id)]) for job in jobs}
        return request.render('stage_portail.company_space', {
            'companies': companies,
            'jobs': jobs,
            'applicants': applicants,
            'counts': counts,
            'min_score': PRESELECTION_SCORE,
        })
