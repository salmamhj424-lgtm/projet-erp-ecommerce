{
    'name': "StageConnect - Portail web des stages",
    'version': '19.0.1.2.0',
    'summary': "Site public : offres de stage, entreprises partenaires, candidature en ligne et espace entreprise",
    'description': """
Module 4 du projet StageConnect (Plateforme de Recrutement, Stages et Opportunités).

- Page /stages : offres de stage publiées, avec filtres (domaine, ville, durée, rémunération) et page de détail
- Page /entreprises : entreprises partenaires et leurs offres
- Bouton « Postuler » : formulaire avec CV (PDF) qui crée la candidature dans le module Recrutement
  et lance automatiquement l'analyse IA (workflow n8n WF1)
- Page /mon-espace : une entreprise connectée consulte ses offres et ses candidats présélectionnés
- Chatbot du site (workflow n8n WF2 + Gemini) : recherche d'offres, suivi de candidature,
  conventions, pistes CRM pour les entreprises et transfert vers un humain ; historique des conversations
    """,
    'author': "Groupe 4 - StageConnect (ISG Sousse, 3ème LIG)",
    'category': 'Website',
    'license': 'LGPL-3',
    'depends': ['website', 'hr_recruitment', 'crm', 'mail', 'stage_entreprise', 'stage_matching'],
    'data': [
        'security/ir.model.access.csv',
        'data/stage_chat_data.xml',
        'data/website_data.xml',
        'views/hr_job_views.xml',
        'views/stage_chat_views.xml',
        'views/portal_templates.xml',
        'views/website_menus.xml',
        'views/website_layout.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'stage_portail/static/src/css/chatbot.css',
            'stage_portail/static/src/js/chatbot.js',
        ],
    },
    'application': False,
    'installable': True,
}
