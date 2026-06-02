from odoo import models, fields, api, _
from odoo.exceptions import UserError


class WizardTallerAccess(models.TransientModel):
    _name = 'wizard.taller.access'
    _description = 'Acceso al Taller'

    x_employee_id = fields.Many2one('hr.employee', string="Mecánico", default=lambda self: self.env.user.employee_id)
    x_employee_image = fields.Binary(related='x_employee_id.image_128', string="Imagen")
    x_employee_name = fields.Char(related='x_employee_id.name', string="Nombre")
    x_is_checked_in = fields.Boolean(compute='_compute_is_checked_in')

    # Comprueba si el empleado tiene una asistencia abierta (sin check_out registrado)
    @api.depends('x_employee_id')
    def _compute_is_checked_in(self):
        for record in self:
            if not record.x_employee_id:
                record.x_is_checked_in = False
                continue
            attendance = self.env['hr.attendance'].search([
                ('employee_id', '=', record.x_employee_id.id),
                ('check_out', '=', False)
            ], limit=1)
            record.x_is_checked_in = bool(attendance)

    # Registra la entrada del mecánico si no está ya fichado y redirige al taller
    def action_fichar_y_entrar(self):
        self.ensure_one()
        if not self.x_employee_id:
            raise UserError("No tienes un empleado asignado a tu usuario.")

        if not self.x_is_checked_in:
            self.env['hr.attendance'].create({
                'employee_id': self.x_employee_id.id,
                'check_in': fields.Datetime.now(),
            })

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('¡Acceso Autorizado!'),
                'message': _('Has fichado correctamente. Redirigiendo al taller...'),
                'type': 'success',
                'sticky': False,
                'next': {
                    'type': 'ir.actions.act_url',
                    'url': '/web#menu_id=%s' % self.env.ref('taller_management.menu_workshop_vehicle_root').id,
                    'target': 'self',
                }
            }
        }

    # Registra la salida del mecánico cerrando su registro de asistencia abierto
    def action_fichar_salida(self):
        self.ensure_one()
        if not self.x_employee_id:
            raise UserError("No tienes un empleado asignado a tu usuario.")

        attendance = self.env['hr.attendance'].search([
            ('employee_id', '=', self.x_employee_id.id),
            ('check_out', '=', False)
        ], limit=1)

        if attendance:
            attendance.write({'check_out': fields.Datetime.now()})

        return {'type': 'ir.actions.act_window_close'}
