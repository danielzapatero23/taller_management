from odoo import models,fields,api

class HrEmployee(models.Model):
    _inherit= 'hr.employee'

    # añado campos extra al empleado de odoo para saber si es mecanico y cuanto cuesta
    x_is_mechanic = fields.Boolean(string="Es mecánico")
    x_hourly_cost = fields.Float(string="Coste por hora")
    
    # esto lo enlaza con las reparaciones que tiene asignadas
    x_repair_ids = fields.One2many(comodel_name="workshop.repair", inverse_name="x_mechanic_id", string="Relación con reparaciones asignadas")
    x_hours_worked = fields.Float(string="Horas trabajadas", compute="_compute_hours_worked", store=True)

    @api.depends('attendance_ids', 'attendance_ids.worked_hours')
    def _compute_hours_worked(self):
        for employee in self:
            # calculo las horas totales que el mecanico ha estado fichado
            # usando la relacion directa para no romper la cache de odoo
            employee.x_hours_worked = sum(employee.attendance_ids.mapped('worked_hours'))