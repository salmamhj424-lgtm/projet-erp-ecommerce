{
    'name': "StageConnect - Conventions de stage",
    'version': '19.0.1.0.0',
    'summary': "Gestion des conventions de stage entre étudiants et entreprises partenaires",
    'description': """
Module 2 du projet StageConnect (Plateforme de Recrutement, Stages et Opportunités).

- Conventions de stage : étudiant, entreprise partenaire, offre, encadrants, dates, sujet
- Cycle de vie : Brouillon > Soumise > Validée > Signée > Terminée (ou Annulée)
- Dépôt de la convention signée (PDF) et impression de la convention (rapport QWeb)
- Création d'une convention depuis une candidature du module Recrutement
- Règles d'accès : une entreprise partenaire ne voit que ses propres conventions
    """,
    'author': "Groupe 4 - StageConnect (ISG Sousse, 3ème LIG)",
    'category': 'Human Resources/Recruitment',
    'license': 'LGPL-3',
    'depends': ['stage_entreprise', 'hr', 'hr_recruitment', 'mail'],
    'data': [
        'security/stage_convention_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'report/stage_convention_report.xml',
        'views/stage_convention_views.xml',
        'views/stage_partner_company_views.xml',
        'views/hr_applicant_views.xml',
        'views/stage_convention_menus.xml',
    ],
    'installable': True,
}
