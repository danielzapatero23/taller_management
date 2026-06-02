from odoo import models, fields, api


class ResPartner(models.Model):
    _inherit = 'res.partner'

    x_is_workshop_customer = fields.Boolean(string="Cliente de taller")
    x_vehicle_ids = fields.One2many(comodel_name="workshop.vehicle", inverse_name="x_owner_id", string="Vehículos")
    x_repair_ids = fields.One2many(comodel_name="workshop.repair", inverse_name="x_partner_id", string="Reparaciones")
    x_repair_count = fields.Integer(string='Nº Reparaciones', compute='_compute_x_repair_count')
    x_vehicle_count = fields.Integer(string="Vehículos", compute='_compute_x_vehicle_count')
    x_note = fields.Text(string="Observaciones")

    # Cuenta el número de reparaciones asociadas al cliente
    @api.depends('x_repair_ids')
    def _compute_x_repair_count(self):
        for partner in self:
            partner.x_repair_count = len(partner.x_repair_ids)

    # Cuenta el número de vehículos asociados al cliente
    @api.depends('x_vehicle_ids')
    def _compute_x_vehicle_count(self):
        for partner in self:
            partner.x_vehicle_count = len(partner.x_vehicle_ids)

    # Abre la lista de vehículos filtrada por este cliente
    def action_view_vehicles(self):
        self.ensure_one()
        return {
            'name': 'Vehículos del Cliente',
            'type': 'ir.actions.act_window',
            'res_model': 'workshop.vehicle',
            'view_mode': 'tree,form',
            'domain': [('x_owner_id', '=', self.id)],
            'context': {'default_x_owner_id': self.id},
        }

    # Abre la lista de reparaciones filtrada por este cliente
    def action_view_repairs(self):
        self.ensure_one()
        return {
            'name': 'Reparaciones del Cliente',
            'type': 'ir.actions.act_window',
            'res_model': 'workshop.repair',
            'view_mode': 'tree,form',
            'domain': [('x_partner_id', '=', self.id)],
            'context': {'default_x_partner_id': self.id},
        }
