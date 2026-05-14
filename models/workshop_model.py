from odoo import models, fields

class WorkshopModel(models.Model):
    _name = "workshop.model"
    _description = "Modelos de Vehículos"
    _order = "name asc"

    name = fields.Char(string="Modelo", required=True)
    x_brand_id = fields.Many2one(
        comodel_name="workshop.brand",
        string="Marca",
        required=True,
        ondelete="cascade"
    )

    _sql_constraints = [(
        'model_brand_unique', 'unique(name, x_brand_id)',
        'Este modelo ya existe para esta marca'
    )]