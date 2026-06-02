from odoo import models, fields, api, _
from odoo.exceptions import UserError


class WizardVehicle(models.TransientModel):
    _name = "wizard.vehicle"
    _description = "Asistente para registrar nuevo vehículo"

    x_step = fields.Selection([
        ('1', '1. Propietario'),
        ('2', '2. Datos del Vehículo'),
    ], string="Paso", default='1', required=True)

    x_client_action = fields.Selection([
        ('existing', 'Seleccionar cliente existente'),
        ('new', 'Crear nuevo cliente'),
    ], string="Opción", default='existing', required=True)

    x_partner_id = fields.Many2one('res.partner', string="Cliente Existente")
    x_new_partner_name = fields.Char(string="Nombre completo")
    x_new_partner_phone = fields.Char(string="Teléfono")
    x_new_partner_email = fields.Char(string="Email")

    x_license_plate = fields.Char(string="Matrícula", required=False)
    x_vin = fields.Char(string="VIN", size=17)
    x_brand_id = fields.Many2one('workshop.brand', string="Marca")
    x_model_id = fields.Many2one('workshop.model', string="Modelo", domain="[('x_brand_id', '=', x_brand_id)]")
    x_year = fields.Char(string="Año")
    x_fuel_type = fields.Selection([
        ('gasoline', 'Gasolina'),
        ('diesel', 'Diésel'),
        ('electric', 'Eléctrico'),
        ('hybrid', 'Híbrido'),
    ], string="Combustible")
    color = fields.Selection([
        ('blanco',  'Blanco'),
        ('negro',   'Negro'),
        ('gris',    'Gris'),
        ('plata',   'Plata'),
        ('rojo',    'Rojo'),
        ('azul',    'Azul'),
        ('verde',   'Verde'),
        ('naranja', 'Naranja'),
        ('marron',  'Marrón'),
        ('beige',   'Beige'),
    ], string="Color")
    x_mileage = fields.Integer(string="Kilometraje actual")

    # Valida el paso 1 y avanza al paso 2
    def action_next_step(self):
        self.ensure_one()
        if self.x_step == '1':
            self._validate_step_1()
            self.x_step = '2'
        return self._reopen()

    # Retrocede al paso anterior del wizard
    def action_prev_step(self):
        self.ensure_one()
        if self.x_step == '2':
            self.x_step = '1'
        return self._reopen()

    # Crea el propietario si es nuevo y registra el vehículo con los datos del wizard
    def action_create_vehicle(self):
        self.ensure_one()
        self._validate_step_2()

        partner = self.x_partner_id
        if self.x_client_action == 'new':
            partner = self.env['res.partner'].create({
                'name': self.x_new_partner_name,
                'phone': self.x_new_partner_phone,
                'email': self.x_new_partner_email,
                'lang': 'es_ES',
                'x_is_workshop_customer': True,
            })

        self.env['workshop.vehicle'].create({
            'x_license_plate': self.x_license_plate,
            'x_vin': self.x_vin,
            'x_brand_id': self.x_brand_id.id if self.x_brand_id else False,
            'x_model_id': self.x_model_id.id if self.x_model_id else False,
            'x_year': self.x_year,
            'x_fuel_type': self.x_fuel_type,
            'color': self.color,
            'x_mileage': self.x_mileage,
            'x_owner_id': partner.id,
        })

        return {
            'type': 'ir.actions.act_window',
            'name': 'Vehículos',
            'res_model': 'workshop.vehicle',
            'view_mode': 'tree,form',
            'target': 'main',
        }

    # Valida que haya cliente seleccionado o nombre del nuevo cliente introducido
    def _validate_step_1(self):
        if self.x_client_action == 'existing' and not self.x_partner_id:
            raise UserError("Debes seleccionar un cliente existente.")
        if self.x_client_action == 'new' and not self.x_new_partner_name:
            raise UserError("Debes indicar el nombre del nuevo cliente.")

    # Valida que se haya indicado la matrícula del vehículo
    def _validate_step_2(self):
        if not self.x_license_plate:
            raise UserError("Debes indicar la matrícula del vehículo.")

    # Devuelve la acción para reabrir el wizard en el paso actual
    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Registrar Vehículo',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }
