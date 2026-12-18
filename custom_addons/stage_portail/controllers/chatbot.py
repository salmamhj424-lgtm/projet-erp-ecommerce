import hmac
import json
import logging
import re

import requests

from odoo import SUPERUSER_ID, _, fields, http
from odoo.http import request

from ..models.stage_chat import INTENTS

_logger = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 1000
N8N_TIMEOUT = 150  # secondes : Gemini gratuit peut être lent
FALLBACK_REPLY = ("Désolé, l'assistant ne peut pas répondre pour le moment. "
                  "Votre demande a été transmise au responsable des stages, "
                  "qui vous recontactera. Vous pouvez aussi consulter les offres sur /stages.")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
REF_RE = re.compile(r"CAND-?0*(\d+)", re.IGNORECASE)


def _json_response(data, status=200):
    return request.make_json_response(data, status=status)


class StageChatbot(http.Controller):

    # ------------------------------------------------------------------
    # Outils
    # ------------------------------------------------------------------
    def _env(self):
        return request.env(user=SUPERUSER_ID)

    def _check_token(self):
        expected = request.env['ir.config_parameter'].sudo().get_param('stage_matching.api_token') or ''
        received = request.httprequest.headers.get('X-StageConnect-Token', '')
        return bool(expected) and hmac.compare_digest(expected, received)

    def _read_json(self):
        try:
            return json.loads(request.httprequest.get_data(as_text=True) or '{}')
        except ValueError:
            return None

    def _manager_user(self, env):
        group = env.ref('stage_entreprise.group_stage_manager', raise_if_not_found=False)
        users = group.user_ids.filtered(lambda u: not u.share and u.active) if group else env['res.users']
        return users.sorted('id')[:1] or env.ref('base.user_admin')

    def _ask_human(self, env, session, reason):
        """Transfert vers un humain : activité pour le responsable des stages."""
        manager = self._manager_user(env)
        session.activity_schedule(
            'mail.mail_activity_data_todo',
            user_id=manager.id,
            summary=_("Chatbot : recontacter le visiteur"),
            note=reason,
        )
        session.state = 'human'

    # ------------------------------------------------------------------
    # 1. Message du visiteur (bulle du site) -> n8n -> réponse
    # ------------------------------------------------------------------
    @http.route('/stage_chatbot/message', type='jsonrpc', auth='public', methods=['POST'],
                website=True, sitemap=False)
    def chat_message(self, message=None, session_token=None, email=None, **kw):
        message = (message or '').strip()[:MAX_MESSAGE_LENGTH]
        if not message:
            return {'reply': _("Écrivez votre question, je suis là pour vous aider."), 'session_token': session_token}
        env = self._env()
        Session = env['stage.chat.session']

        session = Session.search([('token', '=', session_token)], limit=1) if session_token else Session
        if not session or session.state == 'closed':
            user = request.env.user
            session = Session.create({
                'user_id': user.id if not user._is_public() else False,
                'visitor_email': user.email if not user._is_public() else False,
                'visitor_name': user.name if not user._is_public() else False,
            })
        if email and EMAIL_RE.match(email.strip()):
            session.visitor_email = email.strip()

        history = session._history()
        session._add_message('user', message)

        params = env['ir.config_parameter']
        webhook_url = params.get_param('stage_portail.chatbot_webhook_url')
        token = params.get_param('stage_matching.api_token')
        callback_base = (params.get_param('stage_matching.callback_base_url') or 'http://odoo:8069').rstrip('/')
        payload = {
            'session': session.name,
            'message': message,
            'history': history,
            'visitor_email': session.visitor_email or '',
            'odoo_api': callback_base + '/stage_chatbot/api',
        }
        reply, intent = FALLBACK_REPLY, 'contact'
        # On enregistre la conversation AVANT d'appeler n8n : le workflow rappelle les routes /api
        # (piste CRM, demande de contact) dans une autre transaction, qui doit trouver la session.
        env.cr.commit()
        try:
            if not webhook_url or not token:
                raise ValueError("webhook ou jeton non configuré")
            response = requests.post(webhook_url, json=payload, timeout=N8N_TIMEOUT,
                                     headers={'X-StageConnect-Token': token})
            response.raise_for_status()
            data = response.json()
            env.invalidate_all()  # relire la session modifiée par les routes /api pendant l'appel
            if isinstance(data, list):
                data = data[0] if data else {}
            reply = (data.get('reply') or '').strip() or FALLBACK_REPLY
            intent = data.get('intent') if data.get('intent') in dict(INTENTS) else 'autre'
            if data.get('lead_id'):
                lead = env['crm.lead'].browse(int(data['lead_id'])).exists()
                if lead:
                    session.lead_id = lead
        except Exception as error:  # IA ou n8n indisponible : message de secours + humain
            env.invalidate_all()
            _logger.warning("Chatbot : n8n injoignable pour %s : %s", session.name, error)
            self._ask_human(env, session, _("Le chatbot n'a pas pu répondre (%s). Question du visiteur : %s",
                                            error, message))
        session._add_message('assistant', reply, intent)
        return {'reply': reply, 'intent': intent, 'session_token': session.token}

    # ------------------------------------------------------------------
    # 2. API appelées par n8n (protégées par le jeton X-StageConnect-Token)
    # ------------------------------------------------------------------
    @http.route('/stage_chatbot/api/offres', type='http', auth='public', methods=['POST'],
                csrf=False, save_session=False)
    def api_offres(self, **kw):
        if not self._check_token():
            return _json_response({'ok': False, 'error': "Jeton invalide"}, 401)
        data = self._read_json() or {}
        env = self._env()
        domain = [('stage_published', '=', True), ('active', '=', True),
                  ('partner_company_id.state', '=', 'partner')]
        sectors = dict(env['stage.partner.company']._fields['sector'].selection)
        domaine = (data.get('domaine') or '').strip().lower()
        if domaine:
            keys = [k for k, label in sectors.items() if domaine in k or domaine in label.lower()]
            if keys:
                domain.append(('stage_sector', 'in', keys))
        if data.get('ville'):
            domain.append(('stage_city', 'ilike', data['ville'].strip()))
        if data.get('remunere') is True:
            domain.append(('stage_allowance', '>', 0))
        if data.get('mots'):
            domain.append(('name', 'ilike', data['mots'].strip()))
        jobs = env['hr.job'].search(domain, limit=5, order='create_date desc')
        base = env['ir.config_parameter'].get_param('web.base.url', '').rstrip('/')
        return _json_response({'ok': True, 'offres': [{
            'titre': job.name,
            'entreprise': job.partner_company_id.name,
            'ville': job.stage_city or '',
            'domaine': sectors.get(job.stage_sector, ''),
            'duree_semaines': job.stage_duration_weeks,
            'remuneration_dt': int(job.stage_allowance),
            'lien': '%s/stages/%s' % (base, job.id),
        } for job in jobs]})

    @http.route('/stage_chatbot/api/candidature', type='http', auth='public', methods=['POST'],
                csrf=False, save_session=False)
    def api_candidature(self, **kw):
        if not self._check_token():
            return _json_response({'ok': False, 'error': "Jeton invalide"}, 401)
        data = self._read_json() or {}
        email = (data.get('email') or '').strip()
        match = REF_RE.search(data.get('reference') or '')
        # E-mail ET référence obligatoires : on ne donne jamais l'état d'une candidature avec l'e-mail seul
        if not EMAIL_RE.match(email) or not match:
            return _json_response({'ok': True, 'trouve': False,
                                   'raison': "Il faut l'e-mail ET la référence (ex. CAND-00012)."})
        applicant = self._env()['hr.applicant'].browse(int(match.group(1))).exists()
        if not applicant or (applicant.email_from or '').strip().lower() != email.lower():
            return _json_response({'ok': True, 'trouve': False,
                                   'raison': "Aucune candidature avec cet e-mail et cette référence."})
        return _json_response({'ok': True, 'trouve': True, 'candidature': {
            'reference': 'CAND-%05d' % applicant.id,
            'offre': applicant.job_id.name or '',
            'entreprise': applicant.job_id.partner_company_id.name or '',
            'etape': applicant.stage_id.name or '',
            'date': fields.Date.to_string(applicant.create_date.date()) if applicant.create_date else '',
            'refusee': not applicant.active,
        }})

    @http.route('/stage_chatbot/api/partenariat', type='http', auth='public', methods=['POST'],
                csrf=False, save_session=False)
    def api_partenariat(self, **kw):
        if not self._check_token():
            return _json_response({'ok': False, 'error': "Jeton invalide"}, 401)
        data = self._read_json() or {}
        company = (data.get('entreprise') or '').strip()
        if not company:
            return _json_response({'ok': False, 'error': "Nom de l'entreprise manquant"}, 400)
        env = self._env()
        session = env['stage.chat.session'].search([('name', '=', data.get('session'))], limit=1)
        lead = env['crm.lead'].create({
            'name': _("Partenariat stages : %s", company),
            'type': 'lead',
            'partner_name': company,
            'contact_name': (data.get('contact') or '').strip(),
            'email_from': (data.get('email') or '').strip(),
            'phone': (data.get('telephone') or '').strip(),
            'description': _("Piste créée par le chatbot du site (%s).\n\n%s",
                             session.name or '-', (data.get('message') or '').strip()),
            'user_id': self._manager_user(env).id,
        })
        if session:
            session.lead_id = lead
        return _json_response({'ok': True, 'lead_id': lead.id})

    @http.route('/stage_chatbot/api/contact', type='http', auth='public', methods=['POST'],
                csrf=False, save_session=False)
    def api_contact(self, **kw):
        if not self._check_token():
            return _json_response({'ok': False, 'error': "Jeton invalide"}, 401)
        data = self._read_json() or {}
        env = self._env()
        session = env['stage.chat.session'].search([('name', '=', data.get('session'))], limit=1)
        if not session:
            return _json_response({'ok': False, 'error': "Conversation introuvable"}, 404)
        if data.get('email') and EMAIL_RE.match(data['email'].strip()):
            session.visitor_email = data['email'].strip()
        if data.get('nom'):
            session.visitor_name = data['nom'].strip()
        self._ask_human(env, session, _("Le visiteur demande à être recontacté (%s).\n%s",
                                        session.visitor_email or _("e-mail non donné"),
                                        (data.get('message') or '').strip()))
        return _json_response({'ok': True})
