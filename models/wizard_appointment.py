from odoo import models, fields, api, _
from odoo.exceptions import UserError

class WizardAppointment(models.TransientModel):
    _name = "wizard.appointment"
    _description = "Asistente para nueva cita"

    x_step = fields.Selection([
        ('1', '1. Cliente'),
        ('2', '2. Vehiculo'),
        ('3', '3. Confirmar Cita'),
    ], string="Paso", default='1', required=True)

    # paso 1 del asistente para el cliente
    x_client_action = fields.Selection([
        ('existing', 'Seleccionar cliente existente'),
        ('new', 'Crear nuevo cliente'),
    ], string="Opcion", default='existing', required=True)
    
    x_partner_id = fields.Many2one('res.partner', string="Cliente Existente")
    
    x_new_partner_name = fields.Char(string="Nombre completo")
    x_new_partner_phone = fields.Char(string="Telefono")
    x_new_partner_email = fields.Char(string="Email")

    # paso 2 para el vehiculo
    x_vehicle_action = fields.Selection([
        ('existing', 'Seleccionar vehiculo del cliente'),
        ('new', 'Registrar nuevo vehiculo'),
    ], string="Opcion", default='existing', required=True)
    
    x_vehicle_id = fields.Many2one('workshop.vehicle', string="Vehiculo Existente", domain="[('x_owner_id', '=', x_partner_id)]")
    
    x_new_license_plate = fields.Char(string="Matricula")
    x_new_brand_id = fields.Many2one('workshop.brand', string="Marca")
    x_new_model_id = fields.Many2one('workshop.model', string="Modelo", domain="[('x_brand_id', '=', x_new_brand_id)]")
    x_new_year = fields.Char(string="Año")
    x_new_fuel_type = fields.Selection([
        ('gasoline', 'Gasolina'),
        ('diesel', 'Diésel'),
        ('electric', 'Eléctrico'),
        ('hybrid', 'Híbrido'),
    ], string="Combustible")
    x_new_color = fields.Char(string="Color")

    # paso 3 para la cita
    x_date_appointment = fields.Datetime(string="Fecha y hora", default=fields.Datetime.now, required=True)
    x_service_type = fields.Selection([
        ('revision', 'Revision'),
        ('repair', 'Reparacion'),
        ('maintenance', 'Mantenimiento'),
        ('diagnostic', 'Diagnostico'),
    ], string="Tipo de servicio", default='repair', required=True)
    x_notes = fields.Text(string="Observaciones")

    # para pasar al siguiente paso del asistente
    # compruebo que no se deje campos vacios llamando a validate
    def action_next_step(self):
        self.ensure_one()
        if self.x_step == '1':
            self._validate_step_1()
            self.x_step = '2'
        elif self.x_step == '2':
            self._validate_step_2()
            self.x_step = '3'
        return self._reopen()

    # boton de volver atras
    def action_prev_step(self):
        self.ensure_one()
        if self.x_step == '2':
            self.x_step = '1'
        elif self.x_step == '3':
            self.x_step = '2'
        return self._reopen()

    # el boton final que coge los 3 pasos y crea cliente coche y cita
    def action_create_appointment(self):
        self.ensure_one()
        self._validate_step_3()

        # 1. Cliente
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

        # 3. Cita
        appointment = self.env['workshop.appointment'].create({
            'x_partner_id': partner.id,
            'x_vehicle_id': vehicle.id,
            'x_date_appointment': self.x_date_appointment,
            'x_service_type': self.x_service_type,
            'x_notes': self.x_notes,
        })
        
        # Confirmar la cita automáticamente al finalizar el wizard
        appointment.action_confirm()

        # Cerrar wizard y volver a la vista Kanban de citas
        return {
            'type': 'ir.actions.act_window',
            'name': 'Citas',
            'res_model': 'workshop.appointment',
            'view_mode': 'kanban,tree,form',
            'target': 'main',
        }

    # comprueba cliente
    def _validate_step_1(self):
        if self.x_client_action == 'existing' and not self.x_partner_id:
            raise UserError("Debes seleccionar un cliente existente.")
        if self.x_client_action == 'new' and not self.x_new_partner_name:
            raise UserError("Debes indicar el nombre del nuevo cliente.")

    # comprueba vehiculo
    def _validate_step_2(self):
        if self.x_vehicle_action == 'existing' and not self.x_vehicle_id:
            raise UserError("Debes seleccionar un vehiculo existente.")
        if self.x_vehicle_action == 'new' and not self.x_new_license_plate:
            raise UserError("Debes indicar la matricula del nuevo vehiculo.")

    # comprueba cita
    def _validate_step_3(self):
        if not self.x_date_appointment:
            raise UserError("Debes indicar la fecha de la cita.")

    # truco para que odoo no cierre el popup al darle a siguiente
    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }
