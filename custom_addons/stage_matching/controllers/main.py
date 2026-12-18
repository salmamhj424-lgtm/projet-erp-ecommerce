import hmac
import json
import logging

from odoo import SUPERUSER_ID, http
from odoo.http import request

_logger = logging.getLogger(__name__)


class StageMatchingController(http.Controller):
    """Route API appelée par n8n pour renvoyer le résultat de l'analyse IA."""

    @http.route('/stage_matching/ai_result', type='http', auth='public', methods=['POST'],
                csrf=False, save_session=False)
    def ai_result(self, **kwargs):
        # 1. Vérifier le jeton secret (en-tête X-StageConnect-Token)
        expected = request.env['ir.config_parameter'].sudo().get_param('stage_matching.api_token') or ''
        received = request.httprequest.headers.get('X-StageConnect-Token', '')
        if not expected or not hmac.compare_digest(expected, received):
            _logger.warning("Matching IA : jeton invalide reçu depuis %s", request.httprequest.remote_addr)
            return request.make_json_response({'ok': False, 'error': "Jeton invalide"}, status=401)

        # 2. Lire le JSON envoyé par n8n
        try:
            data = json.loads(request.httprequest.get_data(as_text=True) or '{}')
        except ValueError:
            return request.make_json_response({'ok': False, 'error': "JSON invalide"}, status=400)

        # 3. Retrouver la candidature et enregistrer le résultat
        try:
            applicant_id = int(data.get('applicant_id'))
        except (TypeError, ValueError):
            return request.make_json_response({'ok': False, 'error': "applicant_id manquant"}, status=400)
        # Le résultat est enregistré au nom d'OdooBot (super-utilisateur), pas de l'utilisateur public
        applicant = request.env['hr.applicant'].with_user(SUPERUSER_ID).browse(applicant_id).exists()
        if not applicant:
            return request.make_json_response({'ok': False, 'error': "Candidature introuvable"}, status=404)
        try:
            # « Tout ou rien » : si une erreur arrive, aucune donnée n'est enregistrée à moitié
            with request.env.cr.savepoint():
                if data.get('error'):
                    # n8n signale un échec (ex. Gemini indisponible)
                    applicant._apply_ai_error(data['error'])
                    return request.make_json_response({'ok': True, 'applicant_id': applicant.id, 'state': 'error'})
                applicant._apply_ai_result(data)
        except Exception as error:
            _logger.exception("Matching IA : erreur pour la candidature %s", applicant_id)
            return request.make_json_response({'ok': False, 'error': str(error)}, status=400)

        return request.make_json_response({
            'ok': True,
            'applicant_id': applicant.id,
            'score': applicant.ai_score,
            'level': applicant.ai_level,
        })
