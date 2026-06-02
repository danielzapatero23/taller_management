from odoo import models, fields, api


class WorkshopRepairLine(models.Model):
    _name = "workshop.repair.line"
    _description = "Líneas de reparación"
    _order = "sequence, id"
    _rec_name = "description"

    sequence = fields.Integer(default=10)
    x_repair_id = fields.Many2one("workshop.repair", string="Reparación", required=True, ondelete="cascade", index=True)
    x_line_type = fields.Selection([
        ("labor", "Mano de obra"),
        ("part", "Recambio"),
    ], string="Tipo", default="labor")
    x_product_id = fields.Many2one(comodel_name="product.product", string="Producto")
    description = fields.Text(string="Descripción")
    x_quantity = fields.Float(string="Cantidad", default=1.0)
    x_price_unit = fields.Float(string="Precio por unidad")
    x_subtotal = fields.Float(string='Total parcial', compute='_compute_subtotal', store=True)
    x_mechanic_id = fields.Many2one("hr.employee", string="Mecánico asignado")
    x_hours = fields.Float(string="Horas")
    x_note = fields.Text(string="Observaciones")

    # Calcula el subtotal de la línea multiplicando cantidad por precio unitario
    @api.depends('x_quantity', 'x_price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.x_subtotal = line.x_quantity * line.x_price_unit

    # Rellena descripción, precio y tipo de línea automáticamente al seleccionar un producto
    @api.onchange('x_product_id')
    def _onchange_product_id(self):
        if self.x_product_id:
            self.description = self.x_product_id.name
            self.x_price_unit = self.x_product_id.list_price
            if self.x_product_id.type == 'service':
                self.x_line_type = 'labor'
            else:
                self.x_line_type = 'part'
