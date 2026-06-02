from odoo import models, fields, api, _
from odoo.exceptions import UserError


class WizardHistory(models.TransientModel):
    _name = "wizard.history"
    _description = "Asistente para añadir historial"

    x_vehicle_id = fields.Many2one('workshop.vehicle', string="Vehículo", required=True)
    date = fields.Date(string="Fecha", default=fields.Date.context_today, required=True)
    x_event_type = fields.Selection([
        ("maintenance", "Mantenimiento Preventivo"),
        ("inspection", "Inspección General"),
        ("note", "Nota / Observación"),
    ], string="Tipo de evento", default="note", required=True)
    x_mileage = fields.Integer(string="Kilometraje")
    description = fields.Text(string="Descripción", required=True)

    # Crea el evento de historial y actualiza el km. del vehículo si el nuevo es mayor
    def action_create_history(self):
        self.ensure_one()

        if self.x_mileage and self.x_mileage > self.x_vehicle_id.x_mileage:
            self.x_vehicle_id.x_mileage = self.x_mileage

        self.env['workshop.vehicle.history'].create({
            'x_vehicle_id': self.x_vehicle_id.id,
            'date': self.date,
            'x_event_type': self.x_event_type,
            'x_mileage': self.x_mileage,
            'description': self.description,
        })

        return {
            'type': 'ir.actions.act_window',
            'name': 'Historial del Vehículo',
            'res_model': 'workshop.vehicle.history',
            'view_mode': 'tree,form',
            'domain': [('x_vehicle_id', '=', self.x_vehicle_id.id)],
            'target': 'main',
        }
