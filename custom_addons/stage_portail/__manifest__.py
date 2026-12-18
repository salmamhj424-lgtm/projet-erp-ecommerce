{
    'name': "StageConnect - Portail web des stages",
    'version': '19.0.1.0.0',
    'summary': "Site public : offres de stage, entreprises partenaires, candidature en ligne et espace entreprise",
    'description': """
Module 4 du projet StageConnect (Plateforme de Recrutement, Stages et Opportunités).

- Page /stages : offres de stage publiées, avec filtres (domaine, ville, durée, rémunération) et page de détail
- Page /entreprises : entreprises partenaires et leurs offres
- Bouton « Postuler » : formulaire avec CV (PDF) qui crée la candidature dans le module Recrutement
  et lance automatiquement l'analyse IA (workflow n8n WF1)
- Page /mon-espace : une entreprise connectée consulte ses offres et ses candidats présélectionnés
    """,
    'author': "Groupe 4 - StageConnect (ISG Sousse, 3ème LIG)",
    'category': 'Website',
    'license': 'LGPL-3',
    'depends': ['website', 'hr_recruitment', 'stage_entreprise', 'stage_matching'],
    'data': [
        'views/hr_job_views.xml',
        'views/portal_templates.xml',
        'views/website_menus.xml',
    ],
    'application': False,
    'installable': True,
}
