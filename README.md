# StageConnect – Plateforme de Recrutement, Stages et Opportunités

Projet ERP & Automatisation IA réalisé avec **Odoo 19** et **n8n** dans le cadre du cours *Gestion de la technologie de l'information* (ISG Sousse – 3ème LIG).

StageConnect met en relation les étudiants avec les entreprises partenaires qui proposent des stages. Les candidatures sont analysées automatiquement par un agent IA (score de compatibilité), et les conventions de stage sont gérées directement dans Odoo.

## Équipe

**Chef d'équipe :** Mahjoub Selma

| Membre | Groupe |
|---|---|
| Mahjoub Selma | G4 |
| Houij Maram | G4 |
| Jaballah Meriem | G4 |
| Boukadida Mohamed Sedki | G1 |
| Hmida Safa | G4 |
| Kacem Hanin | G4 |
| Issaoui Nour | G4 |

## Technologies

- Odoo 19 (image Docker `odoo:19.0`)
- PostgreSQL 16 (image Docker `postgres:16`)
- n8n (image Docker `n8nio/n8n`)
- Docker & Docker Compose
- VS Code, Git et GitHub

## Structure du dépôt

```
.
├── config/
│   └── odoo.conf          # configuration d'Odoo
├── custom_addons/         # modules Odoo personnalisés
├── workflows/             # workflows n8n exportés (.json)
├── docker-compose.yml     # lancement d'Odoo, PostgreSQL et n8n
├── .gitignore
└── README.md
```

## Installation et lancement

1. Installer **Docker Desktop**, **Git** et **VS Code**.
2. Cloner le dépôt (bouton **Code** → copier le lien), puis :
   ```bash
   git clone <lien-du-depot>
   cd <nom-du-dossier>
   ```
3. Lancer les services :
   ```bash
   docker compose up -d
   ```
4. Ouvrir dans le navigateur :
   - Odoo : http://localhost:8069
   - n8n : http://localhost:5678
5. Arrêter les services :
   ```bash
   docker compose stop
   ```

## Modules Odoo

**Modules natifs :** Recrutement, Site Web, CRM, Employés, Contacts, Discussion.

**Modules personnalisés** (dans `custom_addons/`) : en cours de développement.

## Workflows n8n

1. Analyse IA des CV et scoring de compatibilité.
2. Assistant IA (chatbot) du site web.

Les workflows sont exportés au format `.json` dans le dossier `workflows/`.

## Organisation du travail

- Une branche par tâche (`feature/...`).
- Chaque membre envoie son travail par **Pull Request**.
- Le chef d'équipe relit et fusionne les Pull Requests dans `main`.
