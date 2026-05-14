import re
from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError


class WorkshopVehicle(models.Model):
    _name = "workshop.vehicle"
    _description = "Vehículos"
    _rec_name = "x_license_plate"

    x_license_plate = fields.Char(string="Matrícula")
    x_vin = fields.Char(string="VIN", size=17)
    image_1920 = fields.Binary("Foto del vehículo")
    x_brand_id = fields.Many2one("workshop.brand", string="Marca")
    x_model_id = fields.Many2one("workshop.model", string="Modelo")
    x_year = fields.Char(string="Año")
    x_fuel_type = fields.Selection([
        ('gasoline', 'Gasolina'),
        ('diesel', 'Diésel'),
        ('electric', 'Eléctrico'),
        ('hybrid', 'Híbrido'),
    ], string="Combustible")
    x_mileage = fields.Integer(string="Kilometraje")
    color = fields.Selection([
        ('blanco',   'Blanco'),
        ('negro',    'Negro'),
        ('gris',     'Gris'),
        ('plata',    'Plata'),
        ('rojo',     'Rojo'),
        ('azul',     'Azul'),
        ('verde',    'Verde'),
        ('naranja',  'Naranja'),
        ('marron',   'Marrón'),
        ('beige',    'Beige'),
    ], string="Color")
    x_owner_id = fields.Many2one("res.partner", string="Propietario")
    x_note = fields.Text(string="Observaciones")

    # relaciones añadidas para el reporte en pdf y dependencias
    x_repair_ids = fields.One2many("workshop.repair", "x_vehicle_id", string="Reparaciones")
    x_history_ids = fields.One2many("workshop.vehicle.history", "x_vehicle_id", string="Historial")
    x_appointment_ids = fields.One2many("workshop.appointment", "x_vehicle_id", string="Citas")

    # campos para que funcionen los botones inteligentes de arriba
    x_appointment_count = fields.Integer(string="Citas", compute='_compute_appointment_count')
    x_repair_count = fields.Integer(string="Reparaciones", compute='_compute_repair_count')

    # cuenta cuantas citas tiene este coche para el boton de arriba
    @api.depends('x_appointment_ids')
    def _compute_appointment_count(self):
        for record in self:
            record.x_appointment_count = len(record.x_appointment_ids)

    # lo mismo pero para contar las reparaciones
    @api.depends('x_repair_ids')
    def _compute_repair_count(self):
        for record in self:
            record.x_repair_count = len(record.x_repair_ids)

    # abre la lista de citas cuando pulsas el boton
    def action_view_appointments(self):
        self.ensure_one()
        return {
            'name': 'Citas del Vehículo',
            'type': 'ir.actions.act_window',
            'res_model': 'workshop.appointment',
            'view_mode': 'tree,form',
            'domain': [('x_vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id, 'default_partner_id': self.x_owner_id.id},
        }

    # abre la lista de reparaciones del coche
    def action_view_repairs(self):
        self.ensure_one()
        return {
            'name': 'Reparaciones del Vehículo',
            'type': 'ir.actions.act_window',
            'res_model': 'workshop.repair',
            'view_mode': 'tree,form',
            'domain': [('x_vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id, 'default_partner_id': self.x_owner_id.id},
        }

    @api.constrains('x_license_plate')
    def _check_license_plate(self):
        for rec in self:
            if rec.x_license_plate:
                plate = rec.x_license_plate.upper().strip()
                if not re.match(r'^\d{4}-[A-Z]{3}$', plate):
                    raise ValidationError(
                        "La matrícula debe tener el formato español: 4 dígitos + guión + 3 letras (ej: 1234-BCF)."
                    )

    @api.constrains('x_year')
    def _check_year(self):
        for rec in self:
            if rec.x_year:
                try:
                    y = int(rec.x_year)
                    if y < 1900 or y > 2026:
                        raise ValidationError("El año del vehículo debe estar entre 1900 y 2026.")
                except ValueError:
                    raise ValidationError("El año debe ser un número válido (ej: 2020).")

    @api.constrains('x_mileage')
    def _check_mileage(self):
        for rec in self:
            if rec.x_mileage < 0:
                raise ValidationError("El kilometraje no puede ser negativo.")

    # esto intenta bajar los modelos de internet si no hay ninguno al elegir marca
    @api.onchange('x_brand_id')
    def _onchange_brand_id(self):
        if self.x_brand_id and self.x_brand_id.x_model_count == 0:
            try:
                self.x_brand_id.action_load_models_from_api()
            except Exception:
                pass