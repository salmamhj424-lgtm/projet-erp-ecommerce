import base64
import io
import logging
from datetime import timedelta

import requests

from odoo import SUPERUSER_ID, _, api, fields, models
from odoo.exceptions import UserError
from odoo.modules.registry import Registry
from markupsafe import Markup, escape

from odoo.tools import formataddr, html2plaintext
from odoo.tools.pdf import PdfReader

_logger = logging.getLogger(__name__)

# Seuils du cahier des charges (score IA sur 100) :
# >= 70 « Très compatible », 40 à 69 « À étudier », < 40 « Non retenu »
LEVEL_STRONG = 70
LEVEL_MEDIUM = 40
# Étape du pipeline de recrutement atteinte selon le niveau
STAGE_BY_LEVEL = {
    'high': 'hr_recruitment.stage_job2',    # Premier entretien
    'medium': 'hr_recruitment.stage_job1',  # Qualification
}
# Au-delà de ce délai sans réponse de n8n, l'analyse passe en erreur
AI_TIMEOUT_MINUTES = 10


class HrApplicant(models.Model):
    """Ajoute l'analyse IA (n8n + Gemini) et le score de compatibilité sur la candidature."""
    _inherit = 'hr.applicant'

    stage_skill_ids = fields.Many2many(
        'stage.skill', 'hr_applicant_stage_skill_rel', 'applicant_id', 'skill_id',
        string="Compétences détectées")
    job_stage_skill_ids = fields.Many2many(related='job_id.stage_skill_ids', string="Compétences demandées")
    stage_matched_skill_ids = fields.Many2many(
        'stage.skill', compute='_compute_skill_match', string="Compétences trouvées")
    stage_missing_skill_ids = fields.Many2many(
        'stage.skill', compute='_compute_skill_match', string="Compétences manquantes")
    stage_skill_match_rate = fields.Integer(
        compute='_compute_skill_match', string="Correspondance des compétences (%)")

    ai_score = fields.Integer(string="Score IA", tracking=True, copy=False, aggregator='avg')
    ai_level = fields.Selection([
        ('low', "Non retenu"),
        ('medium', "À étudier"),
        ('high', "Très compatible"),
    ], string="Compatibilité", compute='_compute_ai_level', store=True)
    ai_justification = fields.Text(string="Justification de l'IA", copy=False)
    ai_state = fields.Selection([
        ('none', "Non analysée"),
        ('pending', "Analyse en cours"),
        ('done', "Analysée"),
        ('error', "Erreur"),
    ], string="État de l'analyse", default='none', required=True, copy=False, tracking=True)
    ai_date = fields.Datetime(string="Date de l'analyse", readonly=True, copy=False)
    ai_request_date = fields.Datetime(string="Date de la demande", readonly=True, copy=False)
    ai_error = fields.Text(string="Message d'erreur", readonly=True, copy=False)
    ai_decision_done = fields.Boolean(
        string="Suite donnée par l'IA", readonly=True, copy=False,
        help="Coché quand l'étape, l'e-mail au candidat et l'activité ont été faits après l'analyse. "
             "Ils ne sont faits qu'une seule fois (sauf après « Réinitialiser l'analyse »).")

    _ai_score_range = models.Constraint(
        'CHECK(ai_score >= 0 AND ai_score <= 100)',
        "Le score IA doit être compris entre 0 et 100.",
    )

    @api.depends('stage_skill_ids', 'job_id.stage_skill_ids')
    def _compute_skill_match(self):
        for applicant in self:
            required = applicant.job_id.stage_skill_ids
            matched = applicant.stage_skill_ids & required
            applicant.stage_matched_skill_ids = matched
            applicant.stage_missing_skill_ids = required - applicant.stage_skill_ids
            applicant.stage_skill_match_rate = round(100 * len(matched) / len(required)) if required else 0

    @api.depends('ai_score', 'ai_state')
    def _compute_ai_level(self):
        for applicant in self:
            if applicant.ai_state != 'done':
                applicant.ai_level = False
            elif applicant.ai_score >= LEVEL_STRONG:
                applicant.ai_level = 'high'
            elif applicant.ai_score >= LEVEL_MEDIUM:
                applicant.ai_level = 'medium'
            else:
                applicant.ai_level = 'low'

    # ------------------------------------------------------------------
    # Envoi vers n8n
    # ------------------------------------------------------------------
    def _get_cv_attachments(self):
        self.ensure_one()
        return self.env['ir.attachment'].sudo().search([
            ('res_model', '=', 'hr.applicant'),
            ('res_id', '=', self.id),
            ('mimetype', '=', 'application/pdf'),
        ], order='id desc', limit=1)

    def _get_cv_text(self, attachment):
        """Texte du CV : contenu du PDF joint + notes de la candidature."""
        self.ensure_one()
        texts = []
        if attachment and attachment.datas:
            try:
                reader = PdfReader(io.BytesIO(base64.b64decode(attachment.datas)), strict=False)
                texts += [page.extract_text() or '' for page in reader.pages]
            except Exception as error:  # PDF illisible : on continue avec les notes
                _logger.warning("Lecture du CV %s impossible : %s", attachment.name, error)
        if self.applicant_notes:
            texts.append(html2plaintext(self.applicant_notes))
        return "\n".join(t for t in texts if t).strip()

    def _prepare_ai_payload(self):
        self.ensure_one()
        params = self.env['ir.config_parameter'].sudo()
        callback_base = (params.get_param('stage_matching.callback_base_url')
                         or self.get_base_url()).rstrip('/')
        attachment = self._get_cv_attachments()
        return {
            'applicant_id': self.id,
            'candidate_name': self.partner_name or self.partner_id.name or '',
            'candidate_email': self.email_from or '',
            'job_name': self.job_id.name or '',
            'job_description': html2plaintext(self.job_id.description or ''),
            'required_skills': self.job_id.stage_skill_ids.mapped('name'),
            'known_skills': self.env['stage.skill'].search([]).mapped('name'),
            'cv_text': self._get_cv_text(attachment),
            'cv_file_name': attachment.name or '',
            'cv_file_base64': attachment.datas.decode() if attachment and attachment.datas else '',
            'callback_url': callback_base + '/stage_matching/ai_result',
        }

    def action_analyze_ai(self):
        params = self.env['ir.config_parameter'].sudo()
        webhook_url = params.get_param('stage_matching.webhook_url')
        token = params.get_param('stage_matching.api_token')
        if not webhook_url or not token:
            raise UserError(_("Configurez d'abord l'URL du webhook n8n et le jeton secret "
                              "(Matching IA > Configuration > Paramètres)."))
        requests_to_send = []
        for applicant in self:
            if not applicant.job_id:
                raise UserError(_("La candidature de %s n'est liée à aucune offre de stage.",
                                  applicant.partner_name or applicant.display_name))
            payload = applicant._prepare_ai_payload()
            if not payload['cv_text'] and not payload['cv_file_base64']:
                raise UserError(_("Ajoutez d'abord le CV (PDF) en pièce jointe ou des notes sur le candidat."))
            requests_to_send.append((applicant.id, payload))
        self.write({'ai_state': 'pending', 'ai_error': False, 'ai_request_date': fields.Datetime.now()})
        for applicant in self:
            applicant.message_post(body=_("Analyse IA demandée au workflow n8n."))

        # n8n répond très vite : on l'appelle seulement APRÈS l'enregistrement en base,
        # sinon son retour arriverait pendant que cette transaction est encore ouverte.
        dbname = self.env.cr.dbname

        @self.env.cr.postcommit.add
        def _send_to_n8n():
            for applicant_id, payload in requests_to_send:
                try:
                    response = requests.post(
                        webhook_url, json=payload, timeout=20,
                        headers={'X-StageConnect-Token': token})
                    response.raise_for_status()
                except requests.exceptions.RequestException as error:
                    _logger.warning("Matching IA : n8n injoignable pour la candidature %s : %s",
                                    applicant_id, error)
                    with Registry(dbname).cursor() as cr:
                        env = api.Environment(cr, SUPERUSER_ID, {})
                        env['hr.applicant'].browse(applicant_id).write({
                            'ai_state': 'error',
                            'ai_error': _("Impossible de joindre le workflow n8n : %s", error),
                        })

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'info',
                'message': _("Analyse envoyée au workflow n8n. Le score s'affiche dans l'onglet « Analyse IA »."),
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }

    # ------------------------------------------------------------------
    # Retour de n8n (appelé par la route API, voir controllers/main.py)
    # ------------------------------------------------------------------
    def _apply_ai_result(self, data):
        """Enregistre le résultat renvoyé par n8n : score, justification et compétences."""
        self.ensure_one()
        try:
            score = int(round(float(data.get('score', 0))))
        except (TypeError, ValueError):
            raise UserError(_("Le score reçu n'est pas un nombre."))
        score = max(0, min(100, score))

        skill_model = self.env['stage.skill'].sudo()
        skills = skill_model
        for name in data.get('skills') or []:
            name = str(name).strip()
            if not name:
                continue
            skill = skill_model.with_context(active_test=False).search([('name', '=ilike', name)], limit=1)
            skills |= skill or skill_model.create({'name': name})

        vals = {
            'ai_score': score,
            'ai_justification': str(data.get('justification') or '').strip(),
            'ai_state': 'done',
            'ai_date': fields.Datetime.now(),
            'ai_error': False,
        }
        if skills:
            vals['stage_skill_ids'] = [(6, 0, skills.ids)]
        self.write(vals)
        self.message_post(body=_("Analyse IA terminée : score %(score)s/100 (%(level)s).",
                                 score=score, level=dict(self._fields['ai_level'].selection).get(self.ai_level)))
        # La suite (étape, activité, e-mail) se fait en « tout ou rien » : en cas d'erreur, rien n'est
        # enregistré à moitié, le score reste enregistré et l'erreur est notée dans le fil de discussion.
        try:
            with self.env.cr.savepoint():
                self._apply_ai_decision(data.get('email_body'))
        except Exception as error:
            _logger.exception("Matching IA : suite automatique impossible pour la candidature %s", self.id)
            self.message_post(body=_("Suite automatique non faite (%s). Relancez l'analyse ou "
                                     "faites la suite à la main.", error))
        return True

    # ------------------------------------------------------------------
    # Suite donnée selon le niveau (étape du pipeline, e-mail, activité)
    # ------------------------------------------------------------------
    def _apply_ai_decision(self, refusal_text=None):
        """Très compatible : étape « Premier entretien », e-mail de convocation et activité
        « Planifier un entretien » pour le recruteur. À étudier : étape « Qualification ».
        Non retenu : motif de refus et e-mail de réponse rédigé par l'IA (n8n).
        Rien n'est fait deux fois, et un candidat déjà avancé dans le pipeline ne recule pas.
        L'e-mail au candidat part en DERNIER, quand tout le reste a réussi."""
        self.ensure_one()
        if self.ai_decision_done or self.ai_state != 'done' or not self.active or self.refuse_reason_id:
            return False
        level = self.ai_level
        candidate = self.partner_name or self.partner_id.name or _("Madame, Monsieur")
        job = self.job_id.name or _("stage")

        # 1. Préparer l'e-mail (avant toute écriture)
        email = None
        if level == 'high':
            email = (_("Convocation à un entretien - %s", job), Markup(
                "<p>%s</p><p>%s</p><p>%s</p><p>%s<br/>%s</p>"
            ) % (
                _("Bonjour %s,", candidate),
                _("Merci pour votre candidature au stage « %s ». Votre profil correspond bien à cette "
                  "offre : nous souhaitons vous rencontrer en entretien.", job),
                _("Le responsable du recrutement vous contactera très prochainement pour fixer "
                  "la date et l'heure de l'entretien."),
                _("Cordialement,"), _("L'équipe StageConnect"),
            ))
        elif level == 'low':
            text = (refusal_text or '').strip()[:3000] or _(
                "Bonjour %(name)s,\n\nMerci pour l'intérêt que vous portez au stage « %(job)s ». "
                "Après étude de votre candidature, nous ne pouvons pas y donner une suite favorable, "
                "car votre profil ne correspond pas assez aux compétences demandées.\n\n"
                "Nous vous encourageons à consulter nos autres offres sur StageConnect.\n\n"
                "Cordialement,\nL'équipe StageConnect", name=candidate, job=job)
            email = (_("Votre candidature au stage %s", job), Markup('').join(
                Markup('<p>%s</p>') % Markup('<br/>').join(escape(line) for line in para.split('\n'))
                for para in text.split('\n\n') if para.strip()))

        # 2. Étape du pipeline, refus éventuel et activité
        vals = {'ai_decision_done': True}
        stage = STAGE_BY_LEVEL.get(level) and self.env.ref(STAGE_BY_LEVEL[level])
        if stage and (not self.stage_id or self.stage_id.sequence < stage.sequence):
            vals['stage_id'] = stage.id
        if level == 'low':
            vals['refuse_reason_id'] = self.env.ref('stage_matching.refuse_reason_ai').id
            vals['refuse_date'] = fields.Datetime.now()
        self.write(vals)
        if level == 'high':
            self.activity_schedule(
                'mail.mail_activity_data_todo',
                summary=_("Planifier un entretien"),
                note=_("Score IA %(score)s/100 : candidat très compatible. Fixez la date de l'entretien.",
                       score=self.ai_score),
                user_id=(self.user_id or self.job_id.user_id or self.env.ref('base.user_admin')).id,
            )
        self.message_post(body=_("Suite donnée automatiquement après l'analyse IA : %s.", {
            'high': _("étape « Premier entretien », e-mail de convocation et activité pour le recruteur"),
            'medium': _("étape « Qualification » (candidature à étudier)"),
            'low': _("candidature non retenue et e-mail de réponse au candidat"),
        }.get(level, '-')))

        # 3. E-mail au candidat, en dernier
        if email:
            self._send_ai_email(*email)
        return True

    def _send_ai_email(self, subject, body):
        """Envoie l'e-mail au candidat ; il reste visible dans le fil de discussion de la candidature."""
        self.ensure_one()
        partner = self.partner_id
        if not partner and self.email_from:
            partner = self.env['res.partner'].sudo().find_or_create(
                formataddr((self.partner_name or '', self.email_from)))
        if not partner:
            self.message_post(body=_("E-mail non envoyé : la candidature n'a pas d'adresse e-mail."))
            return False
        # L'e-mail part au nom de la société (StageConnect <contact@...>), pas d'OdooBot
        company = self.company_id or self.env.company
        self.message_post(
            body=body, subject=subject, partner_ids=partner.ids,
            author_id=company.partner_id.id, email_from=company.email_formatted or None,
            message_type='comment', subtype_xmlid='mail.mt_comment')
        return True

    def _apply_ai_error(self, message):
        """Enregistre l'échec signalé par n8n (ex. Gemini indisponible)."""
        self.ensure_one()
        self.write({'ai_state': 'error', 'ai_error': str(message or '')[:1000]})
        self.message_post(body=_("Analyse IA impossible : %s", self.ai_error))
        return True

    def action_reset_ai(self):
        self.write({'ai_state': 'none', 'ai_score': 0, 'ai_justification': False,
                    'ai_date': False, 'ai_request_date': False, 'ai_error': False,
                    'ai_decision_done': False})

    @api.model
    def _cron_ai_timeout(self):
        """Tâche planifiée : une analyse restée « en cours » trop longtemps passe en erreur
        (ex. n8n arrêté ou Odoo injoignable au moment du retour)."""
        limit = fields.Datetime.now() - timedelta(minutes=AI_TIMEOUT_MINUTES)
        stuck = self.search([('ai_state', '=', 'pending'), '|',
                             ('ai_request_date', '<', limit),
                             ('ai_request_date', '=', False)])
        for applicant in stuck:
            applicant._apply_ai_error(_("Pas de réponse du workflow n8n après %s minutes. "
                                        "Relancez l'analyse.", AI_TIMEOUT_MINUTES))
        return True
