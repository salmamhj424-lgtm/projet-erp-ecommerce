from odoo import fields, models
class StageSkill(models.Model):
    """Compétence demandée par une offre ou trouvée dans un CV."""

    _name = 'stage.skill'
    _description = 'Compétence'
    _order = 'category, name'

    name = fields.Char(
        string="Compétence",
        required=True
    )

    category = fields.Selection([
        ('tech', "Technique"),
        ('data', "Données / BI"),
        ('gestion', "Gestion"),
        ('langue', "Langue"),
        ('soft', "Savoir-être"),
    ], string="Catégorie", default='tech', required=True)

    color = fields.Integer(string="Couleur")

    active = fields.Boolean(default=True)

    _name_uniq = models.Constraint(
        'unique(name)',
        "Cette compétence existe déjà."
    )
