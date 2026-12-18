{
    'name': "StageConnect - Matching IA des candidatures",
    'version': '19.0.1.1.0',
    'summary': "Analyse IA des CV et score de compatibilité (n8n + Gemini)",
    'description': """
Module 3 du projet StageConnect (Plateforme de Recrutement, Stages et Opportunités).

- Référentiel de compétences, relié aux offres de stage et aux candidatures
- Bouton « Analyser avec l'IA » sur la candidature : envoi du CV et de l'offre au workflow n8n
- Route API sécurisée par jeton : n8n (Gemini) renvoie le score, la justification et les compétences
- Score IA (0-100) et classement : >= 70 Très compatible, 40-69 À étudier, < 40 Non retenu
- Suite automatique : étape du pipeline, e-mail de convocation ou de refus (rédigé par l'IA), activité « Planifier un entretien »
- Tableau de matching : liste, kanban, pivot et graphique triés par score
    """,
    'author': "Groupe 4 - StageConnect (ISG Sousse, 3ème LIG)",
    'category': 'Human Resources/Recruitment',
    'license': 'LGPL-3',
    'depends': ['hr_recruitment', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'data/stage_skill_data.xml',
        'data/ir_cron.xml',
        'data/hr_recruitment_data.xml',
        'views/stage_skill_views.xml',
        'views/hr_job_views.xml',
        'views/hr_applicant_views.xml',
        'views/res_config_settings_views.xml',
        'views/stage_matching_menus.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'application': True,
    'installable': True,
}
