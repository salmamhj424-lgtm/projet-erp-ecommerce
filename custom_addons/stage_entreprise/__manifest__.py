{
    'name': "StageConnect - Entreprises partenaires",
    'version': '19.0.1.0.0',
    'summary': "Gestion des entreprises partenaires qui proposent des stages",
    'description': """
Module 1 du projet StageConnect (Plateforme de Recrutement, Stages et Opportunités).

- Fiches des entreprises partenaires (secteur, ville, contact, capacité d'accueil)
- Liaison avec les offres de stage (postes du module Recrutement)
- Création d'une opportunité de partenariat dans le CRM
- Groupes de sécurité : Responsable des stages / Entreprise partenaire
    """,
    'author': "Groupe 4 - StageConnect (ISG Sousse, 3ème LIG)",
    'category': 'Human Resources/Recruitment',
    'license': 'LGPL-3',
    'depends': ['base', 'contacts', 'crm', 'hr_recruitment', 'mail'],
    'data': [
        'security/stage_security.xml',
        'security/ir.model.access.csv',
        'views/stage_partner_company_views.xml',
        'views/hr_job_views.xml',
        'views/stage_menus.xml',
    ],
    'application': True,
    'installable': True,
}
