from odoo import models, fields, api


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    x_is_mechanic = fields.Boolean(string="Es mecánico")
    x_hourly_cost = fields.Float(string="Coste por hora")
    x_repair_ids = fields.One2many(comodel_name="workshop.repair", inverse_name="x_mechanic_id", string="Reparaciones asignadas")
    x_hours_worked = fields.Float(string="Horas trabajadas", compute="_compute_hours_worked", store=True)

    # Suma las horas trabajadas de todos los registros de asistencia del empleado
    @api.depends('attendance_ids', 'attendance_ids.worked_hours')
    def _compute_hours_worked(self):
        for employee in self:
            employee.x_hours_worked = sum(employee.attendance_ids.mapped('worked_hours'))
