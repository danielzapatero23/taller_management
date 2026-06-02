from odoo import models, fields, api, _
from odoo.exceptions import UserError


class WizardAppointment(models.TransientModel):
    _name = "wizard.appointment"
    _description = "Asistente para nueva cita"

    x_step = fields.Selection([
        ('1', '1. Cliente'),
        ('2', '2. Vehículo'),
        ('3', '3. Confirmar Cita'),
    ], string="Paso", default='1', required=True)

    x_client_action = fields.Selection([
        ('existing', 'Seleccionar cliente existente'),
        ('new', 'Crear nuevo cliente'),
    ], string="Opción", default='existing', required=True)

    x_partner_id = fields.Many2one('res.partner', string="Cliente Existente")
    x_new_partner_name = fields.Char(string="Nombre completo")
    x_new_partner_phone = fields.Char(string="Teléfono")
    x_new_partner_email = fields.Char(string="Email")

    x_vehicle_action = fields.Selection([
        ('existing', 'Seleccionar vehículo del cliente'),
        ('new', 'Registrar nuevo vehículo'),
    ], string="Opción", default='existing', required=True)

    x_vehicle_id = fields.Many2one('workshop.vehicle', string="Vehículo Existente", domain="[('x_owner_id', '=', x_partner_id)]")
    x_new_license_plate = fields.Char(string="Matrícula")
    x_new_brand_id = fields.Many2one('workshop.brand', string="Marca")
    x_new_model_id = fields.Many2one('workshop.model', string="Modelo", domain="[('x_brand_id', '=', x_new_brand_id)]")
    x_new_year = fields.Char(string="Año")
    x_new_fuel_type = fields.Selection([
        ('gasoline', 'Gasolina'),
        ('diesel', 'Diésel'),
        ('electric', 'Eléctrico'),
        ('hybrid', 'Híbrido'),
    ], string="Combustible")
    x_new_color = fields.Selection([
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

    x_date_appointment = fields.Datetime(string="Fecha y hora", default=fields.Datetime.now, required=True)
    x_service_type = fields.Selection([
        ('revision', 'Revisión'),
        ('repair', 'Reparación'),
        ('maintenance', 'Mantenimiento'),
        ('diagnostic', 'Diagnóstico'),
    ], string="Tipo de servicio", default='repair', required=True)
    x_notes = fields.Text(string="Observaciones")

    # Valida el paso actual del wizard y avanza al siguiente
    def action_next_step(self):
        self.ensure_one()
        if self.x_step == '1':
            self._validate_step_1()
            self.x_step = '2'
        elif self.x_step == '2':
            self._validate_step_2()
            self.x_step = '3'
        return self._reopen()

    # Retrocede al paso anterior del wizard
    def action_prev_step(self):
        self.ensure_one()
        if self.x_step == '2':
            self.x_step = '1'
        elif self.x_step == '3':
            self.x_step = '2'
        return self._reopen()

    # Crea el cliente, el vehículo y la cita con los datos del wizard, luego la confirma
    def action_create_appointment(self):
        self.ensure_one()
        self._validate_step_3()

        partner = self.x_partner_id
        if self.x_client_action == 'new':
            partner = self.env['res.partner'].create({
                'name': self.x_new_partner_name,
                'phone': self.x_new_partner_phone,
                'email': self.x_new_partner_email,
                'lang': 'es_ES',
                'x_is_workshop_customer': True,
            })

        vehicle = self.x_vehicle_id
        if self.x_vehicle_action == 'new':
            vehicle = self.env['workshop.vehicle'].create({
                'x_license_plate': self.x_new_license_plate,
                'x_brand_id': self.x_new_brand_id.id if self.x_new_brand_id else False,
                'x_model_id': self.x_new_model_id.id if self.x_new_model_id else False,
                'x_year': self.x_new_year,
                'x_fuel_type': self.x_new_fuel_type,
                'color': self.x_new_color,
                'x_owner_id': partner.id,
            })

        appointment = self.env['workshop.appointment'].create({
            'x_partner_id': partner.id,
            'x_vehicle_id': vehicle.id,
            'x_date_appointment': self.x_date_appointment,
            'x_service_type': self.x_service_type,
            'x_notes': self.x_notes,
        })
        appointment.action_confirm()

        return {
            'type': 'ir.actions.act_window',
            'name': 'Citas',
            'res_model': 'workshop.appointment',
            'view_mode': 'kanban,tree,form',
            'target': 'main',
        }

    # Valida que haya cliente seleccionado o nombre del nuevo cliente introducido
    def _validate_step_1(self):
        if self.x_client_action == 'existing' and not self.x_partner_id:
            raise UserError("Debes seleccionar un cliente existente.")
        if self.x_client_action == 'new' and not self.x_new_partner_name:
            raise UserError("Debes indicar el nombre del nuevo cliente.")

    # Valida que haya vehículo seleccionado o matrícula del nuevo vehículo introducida
    def _validate_step_2(self):
        if self.x_vehicle_action == 'existing' and not self.x_vehicle_id:
            raise UserError("Debes seleccionar un vehículo existente.")
        if self.x_vehicle_action == 'new' and not self.x_new_license_plate:
            raise UserError("Debes indicar la matrícula del nuevo vehículo.")

    # Valida que se haya indicado la fecha y hora de la cita
    def _validate_step_3(self):
        if not self.x_date_appointment:
            raise UserError("Debes indicar la fecha de la cita.")

    # Devuelve la acción para reabrir el wizard en el paso actual
    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Nueva Cita',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }
