from odoo import models, fields, api, _
from odoo.exceptions import UserError

class WizardHistory(models.TransientModel):
    _name = "wizard.history"
    _description = "Asistente para añadir historial"

    x_vehicle_id = fields.Many2one('workshop.vehicle', string="Vehiculo", required=True)
    date = fields.Date(string="Fecha", default=fields.Date.context_today, required=True)
    x_event_type = fields.Selection([
        ("maintenance", "Mantenimiento Preventivo"),
        ("inspection", "Inspección General"),
        ("x_note", "Nota / Observacion"),
    ], string="Tipo de evento", default="x_note", required=True)
    x_mileage = fields.Integer(string="Kilometraje")
    description = fields.Text(string="Descripción", required=True)

    def action_create_history(self):
        self.ensure_one()
        
        # si el kilometraje que ponemos es mayor que el que tenia el coche, lo actualizamos
        if self.x_mileage and self.x_mileage > self.x_vehicle_id.x_mileage:
            self.x_vehicle_id.x_mileage = self.x_mileage

        # creamos la linea en el historial
        
        history = self.env['workshop.vehicle.history'].create({
            'x_vehicle_id': self.x_vehicle_id.id,
            'date': self.date,
            'x_event_type': self.x_event_type,
            'x_mileage': self.x_mileage,
            'description': self.description,
        })

        return {
            'type': 'ir.actions.act_window',
            'name': 'Historial del Vehiculo',
            'res_model': 'workshop.vehicle.history',
            'view_mode': 'tree,form',
            'domain': [('x_vehicle_id', '=', self.x_vehicle_id.id)],
            'target': 'main',
        }
