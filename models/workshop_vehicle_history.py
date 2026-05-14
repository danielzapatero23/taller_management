from odoo import models,fields,api

class WorkshopVehicleHistory(models.Model):
    _name="workshop.vehicle.history"
    _description="Historial del vehículo"
    _rec_name = "date"

    x_vehicle_id=fields.Many2one(comodel_name="workshop.vehicle",string="Vehículo",required=True,index=True)
    x_repair_id = fields.Many2one(comodel_name="workshop.repair",string="Relación con la reparación", required=False)


    x_event_type = fields.Selection(
        [
            ("repair", "Reparación"),
            ("maintenance", "Mantenimiento"),
            ("inspection", "Inspección"),
            ("x_note", "Nota"),
        ],
        string="Tipo",
        default="repair"
    )

    date = fields.Date(string="Fecha",required=True,index=True)
    x_mileage=fields.Integer(string="Kilometraje")
    description = fields.Text(string="Descripción")