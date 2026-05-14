from odoo import models, fields, api, _
from odoo.exceptions import UserError

class WizardVehicle(models.TransientModel):
    _name = "wizard.vehicle"
    _description = "Asistente para registrar nuevo vehiculo"

    x_step = fields.Selection([
        ('1', '1. Propietario'),
        ('2', '2. Datos del Vehiculo'),
    ], string="Paso", default='1', required=True)

    # paso 1 elegir dueño
    x_client_action = fields.Selection([
        ('existing', 'Seleccionar cliente existente'),
        ('new', 'Crear nuevo cliente'),
    ], string="Opcion", default='existing', required=True)
    
    x_partner_id = fields.Many2one('res.partner', string="Cliente Existente")
    
    x_new_partner_name = fields.Char(string="Nombre completo")
    x_new_partner_phone = fields.Char(string="Telefono")
    x_new_partner_email = fields.Char(string="Email")

    # paso 2 datos del coche
    x_license_plate = fields.Char(string="Matricula", required=False)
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
    color = fields.Char(string="Color")
    x_mileage = fields.Integer(string="Kilometraje actual")

    # para moverse por el asistente
    def action_next_step(self):
        self.ensure_one()
        if self.x_step == '1':
            self._validate_step_1()
            self.x_step = '2'
        return self._reopen()

    def action_prev_step(self):
        self.ensure_one()
        if self.x_step == '2':
            self.x_step = '1'
        return self._reopen()

    def action_create_vehicle(self):
        self.ensure_one()
        self._validate_step_2()

        # 1. Propietario
        partner = self.x_partner_id
        if self.x_client_action == 'new':
            partner = self.env['res.partner'].create({
                'name': self.x_new_partner_name,
                'phone': self.x_new_partner_phone,
                'email': self.x_new_partner_email,
                'lang': 'es_ES',
                'x_is_workshop_customer': True,
            })

        # 2. Vehiculo
        vehicle = self.env['workshop.vehicle'].create({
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

        # Redirigir a la lista de vehiculos
        return {
            'type': 'ir.actions.act_window',
            'name': 'Vehículos',
            'res_model': 'workshop.vehicle',
            'view_mode': 'tree,form',
            'target': 'main',
        }

    # comprobaciones de los campos
    def _validate_step_1(self):
        if self.x_client_action == 'existing' and not self.x_partner_id:
            raise UserError("Debes seleccionar un cliente existente.")
        if self.x_client_action == 'new' and not self.x_new_partner_name:
            raise UserError("Debes indicar el nombre del nuevo cliente.")

    def _validate_step_2(self):
        if not self.x_license_plate:
            raise UserError("Debes indicar la matricula del vehiculo.")

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }
