import base64
from odoo import models, fields, api, _
from markupsafe import Markup
from odoo.exceptions import UserError, ValidationError


class WorkshopRepair(models.Model):
    _name = "workshop.repair"
    _description = "Orden de reparación"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "name"

    name = fields.Char(
        string="Referencia",
        readonly=True,
        default="Nueva orden",
        copy=False,
        tracking=True,
    )

    x_priority = fields.Selection(
        [
            ("0", "Normal"),
            ("1", "Urgente"),
            ("2", "Muy urgente"),
        ],
        string="Prioridad",
        default="0",
        tracking=True,
    )

    x_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Cliente",
        required=True,
        index=True,
        tracking=True,
    )
    x_vehicle_id = fields.Many2one(
        comodel_name="workshop.vehicle",
        string="Vehículo",
        required=True,
        index=True,
        tracking=True,
    )
    x_vehicle_image = fields.Binary(
        related="x_vehicle_id.image_1920",
        string="Foto del Vehículo",
        readonly=True,
    )
    x_appointment_id = fields.Many2one(
        comodel_name="workshop.appointment",
        string="Cita de origen",
        readonly=True,
    )
    x_entry_date = fields.Date(string="Fecha de entrada", tracking=True)
    x_expected_delivery_date = fields.Date(string="Fecha de entrega prevista")
    x_delivery_date = fields.Date(string="Fecha de entrega real")
    x_mileage_in = fields.Integer(string="Km. de entrada")
    x_mileage_out = fields.Integer(string="Km. de salida")

    # Recepción del vehículo (RD 1457/1986)
    x_fuel_level = fields.Selection(
        [
            ("empty", "Reserva"),
            ("quarter", "1/4"),
            ("half", "1/2"),
            ("three_quarters", "3/4"),
            ("full", "Lleno"),
        ],
        string="Nivel de combustible",
        default="half",
    )
    x_vehicle_entry_state = fields.Text(
        string="Estado del vehículo al entrar",
        help="Daños visibles, accesorios, observaciones de recepción (obligatorio por RD 1457/1986)",
    )

    # Síntoma del cliente vs diagnóstico técnico
    x_customer_complaint = fields.Text(
        string="Síntoma / Avería declarada",
        help="Lo que el cliente describe como problema",
    )
    x_diagnosis_notes = fields.Text(
        string="Diagnóstico técnico",
        help="Conclusiones del mecánico tras el diagnóstico",
    )

    # Planificación
    x_estimated_hours = fields.Float(string="Horas estimadas")

    # Garantía de la reparación
    x_warranty_months = fields.Integer(
        string="Garantía (meses)",
        default=3,
        help="Duración de la garantía de la reparación. Legal mínimo 3 meses.",
    )

    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("diagnosis", "Diagnóstico"),
            ("presupuesto", "Presupuesto"),
            ("waiting_parts", "Esperando piezas"),
            ("in_progress", "En reparación"),
            ("done", "Terminada"),
            ("delivered", "Entregada"),
            ("cancelled", "Cancelada"),
        ],
        string="Estado",
        default="draft",
        index=True,
        tracking=True,
    )

    x_category = fields.Selection(
        [
            ("motor", "Motor"),
            ("luces", "Luces"),
            ("ruedas", "Ruedas"),
            ("recambios", "Recambios generales"),
            ("chapa", "Chapa y pintura"),
            ("general", "General / Otros"),
        ],
        string="Categoría de Reparación",
        default="general",
        tracking=True,
    )

    x_line_ids = fields.One2many(
        "workshop.repair.line",
        "x_repair_id",
        string="Líneas de reparación",
    )
    x_mechanic_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Mecánico asignado",
        tracking=True,
    )
    x_total_amount = fields.Float(
        string="Total",
        compute="_compute_total_amount",
        store=True,
    )
    x_labor_total = fields.Float(
        string="Subtotal Mano de Obra",
        compute="_compute_total_amount",
        store=True,
    )
    x_parts_total = fields.Float(
        string="Subtotal Recambios",
        compute="_compute_total_amount",
        store=True,
    )
    x_invoice_id = fields.Many2one("account.move", string="Factura")
    x_note = fields.Text(string="Observaciones internas")

    # Rellena el km. de entrada y el propietario automáticamente al seleccionar vehículo
    @api.onchange('x_vehicle_id')
    def _onchange_vehicle_id(self):
        if self.x_vehicle_id:
            self.x_mileage_in = self.x_vehicle_id.x_mileage
            if not self.x_partner_id:
                self.x_partner_id = self.x_vehicle_id.x_owner_id

    # Asigna el número de secuencia automático al crear una nueva orden de reparación
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Nueva orden') == 'Nueva orden':
                vals['name'] = self.env['ir.sequence'].next_by_code('workshop.repair') or 'REP-NEW'
        return super().create(vals_list)

    # Calcula el total de la orden separando subtotales de mano de obra y recambios
    @api.depends('x_line_ids.x_subtotal', 'x_line_ids.x_line_type')
    def _compute_total_amount(self):
        for record in self:
            record.x_labor_total = sum(l.x_subtotal for l in record.x_line_ids if l.x_line_type == 'labor')
            record.x_parts_total = sum(l.x_subtotal for l in record.x_line_ids if l.x_line_type == 'part')
            record.x_total_amount = record.x_labor_total + record.x_parts_total

    # Valida que el kilometraje de entrada no sea negativo
    @api.constrains('x_mileage_in')
    def _check_mileage_in(self):
        for rec in self:
            if rec.x_mileage_in < 0:
                raise ValidationError("El kilometraje de entrada no puede ser negativo.")

    # Valida que el km. de salida no sea inferior al de entrada
    @api.constrains('x_mileage_out', 'x_mileage_in')
    def _check_mileage_out(self):
        for rec in self:
            if rec.x_mileage_out and rec.x_mileage_in:
                if rec.x_mileage_out < rec.x_mileage_in:
                    raise ValidationError(
                        "El kilometraje de salida no puede ser menor que el de entrada."
                    )

    # Valida que la fecha de entrega prevista no sea anterior a la fecha de entrada
    @api.constrains('x_entry_date', 'x_expected_delivery_date')
    def _check_repair_dates(self):
        for rec in self:
            if rec.x_entry_date and rec.x_expected_delivery_date:
                if rec.x_expected_delivery_date < rec.x_entry_date:
                    raise ValidationError(
                        "La fecha de entrega prevista no puede ser anterior a la fecha de entrada."
                    )

    # Devuelve la orden al estado borrador
    def action_draft(self):
        self.message_post(body=Markup("Estado cambiado a <b>Borrador</b>"))
        self.write({'state': 'draft'})

    # Pasa la orden al estado de diagnóstico técnico
    def action_diagnosis(self):
        self.message_post(body=Markup("Iniciando <b>Diagnóstico</b> del vehículo"))
        self.write({'state': 'diagnosis'})

    # Envía el presupuesto al cliente por email con el PDF adjunto y cambia el estado
    def action_presupuesto(self):
        for rec in self:
            rec.write({'state': 'presupuesto'})
            rec.message_post(body=Markup("<b>Presupuesto enviado al cliente</b> para aprobación."))
            if rec.x_partner_id.email:
                report = self.env.ref(
                    'taller_management.action_report_workshop_presupuesto',
                    raise_if_not_found=False,
                )
                if report:
                    pdf_content, _mime = report._render_qweb_pdf('taller_management.action_report_workshop_presupuesto', [rec.id])
                    attachment = self.env['ir.attachment'].create({
                        'name': f'Presupuesto_{rec.name}.pdf',
                        'type': 'binary',
                        'datas': base64.b64encode(pdf_content),
                        'res_model': self._name,
                        'res_id': rec.id,
                        'mimetype': 'application/pdf',
                    })
                    rec.message_post(
                        body=Markup(_(
                            "Estimado/a <b>%s</b>,<br/><br/>"
                            "Le adjuntamos el presupuesto para la reparación de su vehículo "
                            "<b>%s %s</b> (matrícula <b>%s</b>).<br/><br/>"
                            "Por favor, revíselo y contáctenos para confirmar su autorización."
                        )) % (
                            rec.x_partner_id.name,
                            rec.x_vehicle_id.x_brand_id.name,
                            rec.x_vehicle_id.x_model_id.name,
                            rec.x_vehicle_id.x_license_plate,
                        ),
                        partner_ids=[rec.x_partner_id.id],
                        attachment_ids=[attachment.id],
                        message_type='email',
                        subtype_xmlid='mail.mt_comment',
                    )

    # Aprueba el presupuesto, actualiza el estado a en reparación y notifica al cliente por email
    def action_approve_presupuesto(self):
        for rec in self:
            rec.message_post(body=Markup("<b>Presupuesto aprobado.</b> Se inicia la reparación."))
            if rec.x_partner_id.email:
                rec.message_post(
                    body=Markup(_(
                        "Estimado/a <b>%s</b>,<br/><br/>"
                        "Le confirmamos que el presupuesto para la reparación de su vehículo "
                        "<b>%s %s</b> (matrícula <b>%s</b>) ha sido aprobado y comenzamos los trabajos."
                    )) % (
                        rec.x_partner_id.name,
                        rec.x_vehicle_id.x_brand_id.name,
                        rec.x_vehicle_id.x_model_id.name,
                        rec.x_vehicle_id.x_license_plate,
                    ),
                    partner_ids=[rec.x_partner_id.id],
                    message_type='email',
                    subtype_xmlid='mail.mt_comment',
                )
        self.write({'state': 'in_progress'})

    # Marca la orden en espera de recambios, lista las piezas pendientes y crea actividad
    def action_waiting_parts(self):
        for record in self:
            part_lines = record.x_line_ids.filtered(
                lambda l: l.x_line_type == 'part' and l.x_product_id
            )
            parts_html = Markup("")
            if part_lines:
                items = Markup("").join(
                    Markup("<li>{}: {:.0f} ud.</li>").format(l.x_product_id.name, l.x_quantity)
                    for l in part_lines
                )
                parts_html = Markup("<br/><b>Recambios pendientes de pedir:</b><ul>") + items + Markup("</ul>")

            record.message_post(
                body=Markup("Vehículo en espera de <b>Recambios</b>.") + parts_html,
                message_type='comment',
                subtype_xmlid='mail.mt_note',
            )

            if part_lines:
                activity_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
                if activity_type:
                    record.activity_schedule(
                        activity_type_id=activity_type.id,
                        summary=f"Pedir recambios – {record.name}",
                        note=parts_html,
                        user_id=(
                            record.x_mechanic_id.user_id.id
                            if record.x_mechanic_id and record.x_mechanic_id.user_id
                            else self.env.uid
                        ),
                    )

        self.write({'state': 'waiting_parts'})

    # Crea un pedido de compra con los recambios definidos en la reparación
    def action_create_purchase_order(self):
        self.ensure_one()
        if 'purchase.order' not in self.env:
            raise UserError(_("El módulo de compras no está instalado."))

        part_lines = self.x_line_ids.filtered(
            lambda l: l.x_line_type == 'part' and l.x_product_id
        )
        if not part_lines:
            raise UserError(_("No hay recambios definidos en esta orden de reparación."))

        po_line_vals = []
        for line in part_lines:
            seller = line.x_product_id.seller_ids[:1]
            uom = (
                line.x_product_id.uom_po_id
                or line.x_product_id.uom_id
            )
            po_line_vals.append((0, 0, {
                'product_id': line.x_product_id.id,
                'name': line.description or line.x_product_id.name,
                'product_qty': line.x_quantity,
                'price_unit': seller.price if seller else line.x_product_id.standard_price,
                'product_uom': uom.id if uom else False,
            }))

        partner = (
            self.x_line_ids.filtered(lambda l: l.x_line_type == 'part' and l.x_product_id)
            .mapped('x_product_id.seller_ids')[:1].partner_id
        )
        if not partner:
            raise UserError(_("Ningún recambio tiene proveedor configurado. Añade un proveedor al producto antes de crear el pedido de compra."))

        po_vals = {
            'partner_id': partner.id,
            'origin': self.name,
            'order_line': po_line_vals,
        }

        po = self.env['purchase.order'].create(po_vals)
        self.message_post(
            body=Markup(_(
                "Pedido de compra <b>%s</b> creado con los recambios de esta reparación."
            )) % po.name,
            message_type='comment',
            subtype_xmlid='mail.mt_note',
        )
        return {
            'type': 'ir.actions.act_window',
            'name': _('Pedido de Compra'),
            'res_model': 'purchase.order',
            'res_id': po.id,
            'view_mode': 'form',
        }

    # Inicia la reparación y avisa en el chatter si hay recambios con stock insuficiente
    def action_in_progress(self):
        self.message_post(body=Markup("Reparación iniciada y <b>En Progreso</b>"))
        self.write({'state': 'in_progress'})
        self._warn_low_stock()

    # Finaliza la reparación y notifica al cliente que el vehículo está listo para recoger
    def action_done(self):
        self.write({'state': 'done'})
        for record in self:
            record.message_post(body=Markup("Reparación <b>Finalizada</b>. Pendiente de entrega."))
            if record.x_appointment_id:
                record.x_appointment_id.action_done()
            if record.x_partner_id.email:
                record.message_post(
                    body=Markup(_(
                        "Estimado/a <b>%s</b>,<br/><br/>"
                        "Le informamos de que su vehículo <b>%s %s</b> "
                        "(matrícula <b>%s</b>) ya está listo para recoger en nuestro taller.<br/><br/>"
                        "Puede pasar a recogerlo en horario de apertura. "
                        "Recuerde que pasados 3 días pueden aplicarse gastos de custodia."
                    )) % (
                        record.x_partner_id.name,
                        record.x_vehicle_id.x_brand_id.name,
                        record.x_vehicle_id.x_model_id.name,
                        record.x_vehicle_id.x_license_plate,
                    ),
                    partner_ids=[record.x_partner_id.id],
                    message_type='email',
                    subtype_xmlid='mail.mt_comment',
                )

    # Registra la entrega del vehículo, actualiza su km. y crea el evento de historial
    def action_delivered(self):
        for record in self:
            if not record.x_invoice_id:
                raise UserError(_("Debe crear una factura antes de entregar el vehículo."))
            if record.x_invoice_id.state == 'draft':
                raise UserError(_("La factura debe estar confirmada antes de entregar el vehículo."))

            km_salida = record.x_mileage_out or record.x_mileage_in
            record.write({
                'state': 'delivered',
                'x_delivery_date': fields.Date.today(),
            })
            record.message_post(body=Markup("Vehículo <b>Entregado</b> al cliente."))

            if km_salida and km_salida > record.x_vehicle_id.x_mileage:
                record.x_vehicle_id.write({'x_mileage': km_salida})

            history_exists = self.env['workshop.vehicle.history'].search_count([
                ('x_repair_id', '=', record.id)
            ])
            if not history_exists:
                self.env['workshop.vehicle.history'].create({
                    'x_vehicle_id': record.x_vehicle_id.id,
                    'x_repair_id': record.id,
                    'date': fields.Date.today(),
                    'x_mileage': km_salida,
                    'x_event_type': 'repair' if record.x_category != 'general' else 'maintenance',
                    'description': f"Reparación finalizada: {record.x_note or 'Sin observaciones'}",
                })

    # Cancela la orden de reparación
    def action_cancelled(self):
        self.message_post(body=Markup("Reparación <b>Cancelada</b>"))
        self.write({'state': 'cancelled'})

    # Genera la factura de cliente con las líneas de la reparación
    def action_create_invoice(self):
        self.ensure_one()
        if self.x_invoice_id:
            return

        invoice_lines = []
        for line in self.x_line_ids:
            line_vals = {
                'name': line.description or line.x_product_id.name or 'Servicio de taller',
                'quantity': line.x_quantity,
                'price_unit': line.x_price_unit,
            }
            if line.x_product_id:
                line_vals['product_id'] = line.x_product_id.id
            invoice_lines.append((0, 0, line_vals))

        invoice_vals = {
            'move_type': 'out_invoice',
            'partner_id': self.x_partner_id.id,
            'invoice_date': fields.Date.context_today(self),
            'invoice_origin': self.name,
            'invoice_line_ids': invoice_lines,
        }

        invoice = self.env['account.move'].create(invoice_vals)
        self.x_invoice_id = invoice.id

        return self.action_view_invoice()

    # Abre la factura vinculada a la reparación en modo formulario
    def action_view_invoice(self):
        self.ensure_one()
        if not self.x_invoice_id:
            return
        return {
            'type': 'ir.actions.act_window',
            'name': 'Factura',
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': self.x_invoice_id.id,
        }

    # Genera el PDF del resguardo y lo envía por email al cliente
    def action_send_receipt(self):
        self.ensure_one()
        if not self.x_partner_id.email:
            raise UserError(_("El cliente no tiene dirección de email registrada."))
        report = self.env.ref('taller_management.action_report_workshop_repair')
        pdf_content, _mime = report._render_qweb_pdf('taller_management.action_report_workshop_repair', [self.id])
        attachment = self.env['ir.attachment'].create({
            'name': f'Resguardo_{self.name}.pdf',
            'type': 'binary',
            'datas': base64.b64encode(pdf_content),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf',
        })
        self.message_post(
            body=Markup(_(
                "Estimado/a <b>%s</b>,<br/><br/>"
                "Le adjuntamos el resguardo de entrada de su vehículo "
                "<b>%s %s</b> (matrícula <b>%s</b>).<br/><br/>"
                "Quedamos a su disposición para cualquier consulta."
            )) % (
                self.x_partner_id.name,
                self.x_vehicle_id.x_brand_id.name,
                self.x_vehicle_id.x_model_id.name,
                self.x_vehicle_id.x_license_plate,
            ),
            partner_ids=[self.x_partner_id.id],
            attachment_ids=[attachment.id],
            message_type='email',
            subtype_xmlid='mail.mt_comment',
        )
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': _('Resguardo enviado'), 'type': 'success',
                           'message': _('Email enviado a %s') % self.x_partner_id.email}}

    # Avisa en el chatter si algún recambio tiene stock bajo o insuficiente
    def _warn_low_stock(self):
        if 'stock.quant' not in self.env:
            return
        for record in self:
            warnings = []
            for line in record.x_line_ids.filtered(
                lambda l: l.x_line_type == 'part' and l.x_product_id
            ):
                p = line.x_product_id
                if p.type in ('product', 'consu'):
                    available = p.qty_available
                    if available < line.x_quantity:
                        warnings.append(
                            Markup("• <b>%s</b>: necesario %d, disponible %d") % (
                                p.name, line.x_quantity, available
                            )
                        )
            if warnings:
                record.message_post(
                    body=Markup(_(
                        "<b>Aviso de stock:</b> Los siguientes recambios tienen "
                        "existencias insuficientes:<br/>"
                    )) + Markup("<br/>").join(warnings),
                    message_type='comment',
                    subtype_xmlid='mail.mt_note',
                )

    # Genera una imagen JPG con Pillow que muestra marca/modelo/matrícula/color
    @staticmethod
    def _make_vehicle_image(plate, brand, model_name, year, color_str):
        try:
            from PIL import Image, ImageDraw, ImageFont
            import io, base64
            palettes = {
                'blanco':  ((245, 248, 252), (25,  55, 115), (20,  35,  70)),
                'negro':   ((22,  24,  30),  (210, 215, 225), (230, 235, 245)),
                'gris':    ((95, 103, 115),  (235, 240, 248), (235, 240, 248)),
                'plata':   ((158, 165, 175), (18,  35,  75),  (12,  25,  60)),
                'rojo':    ((150, 18,  22),  (255, 220, 210), (255, 230, 225)),
                'azul':    ((16,  46, 125),  (175, 210, 255), (200, 225, 255)),
                'verde':   ((20,  100, 50),  (210, 245, 225), (180, 235, 205)),
                'naranja': ((180, 70,  10),  (255, 225, 190), (255, 235, 205)),
                'marron':  ((90,  55,  20),  (230, 210, 185), (220, 195, 165)),
                'beige':   ((210, 195, 165), (60,  45,  20),  (50,  35,  10)),
            }
            bg, accent, txt = palettes.get(color_str, ((45, 60, 90), (190, 215, 255), (210, 230, 255)))
            W, H = 640, 400
            img = Image.new('RGB', (W, H), bg)
            draw = ImageDraw.Draw(img)
            draw.rectangle([0, 0, W, 95], fill=accent)

            fp = '/usr/share/fonts/truetype/dejavu/'
            try:
                fb = ImageFont.truetype(fp + 'DejaVuSans-Bold.ttf', 62)
                fm = ImageFont.truetype(fp + 'DejaVuSans-Bold.ttf', 36)
                fs = ImageFont.truetype(fp + 'DejaVuSans.ttf', 26)
                fp2 = ImageFont.truetype(fp + 'DejaVuSans-Bold.ttf', 30)
            except Exception:
                fb = fm = fs = fp2 = ImageFont.load_default()

            draw.text((W // 2, 47), brand.upper(), font=fb, fill=bg, anchor='mm')
            draw.text((W // 2, 170), model_name, font=fm, fill=txt, anchor='mm')
            draw.text((W // 2, 225), str(year), font=fs, fill=txt, anchor='mm')
            draw.text((W // 2, 278), f'Color: {color_str}', font=fs, fill=txt, anchor='mm')

            px1, px2, py1, py2 = W // 2 - 135, W // 2 + 135, H - 78, H - 28
            draw.rounded_rectangle([px1, py1, px2, py2], radius=8, fill=(255, 255, 255))
            draw.rounded_rectangle([px1, py1, px2, py2], radius=8, outline=txt, width=2)
            draw.text((W // 2, (py1 + py2) // 2), plate.upper(), font=fp2,
                      fill=(20, 20, 40), anchor='mm')

            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=85)
            return base64.b64encode(buf.getvalue())
        except Exception:
            return False

    # Regenera todos los datos de demo: limpia lo anterior y crea datos realistas con fotos
    @api.model
    def _populate_workshop_demo_data(self):
        import logging
        import requests
        from datetime import datetime, timedelta
        _logger = logging.getLogger(__name__)

        def fetch_image(url):
            try:
                r = requests.get(url, timeout=8, allow_redirects=True)
                if r.status_code == 200 and 'image/' in r.headers.get('content-type', ''):
                    return base64.b64encode(r.content)
            except Exception:
                pass
            return False

        # ── LIMPIAR DATOS ANTERIORES ──────────────────────────────────────────
        all_repairs = self.search([])
        invoices_to_delete = all_repairs.filtered('x_invoice_id').mapped('x_invoice_id')
        all_repairs.sudo().write({'x_invoice_id': False})

        self.env['workshop.vehicle.history'].sudo().search([]).unlink()
        all_repairs.sudo().unlink()
        self.env['workshop.appointment'].sudo().search([]).unlink()
        self.env['workshop.vehicle'].sudo().search([]).unlink()

        if invoices_to_delete:
            try:
                invoices_to_delete.filtered(lambda i: i.state == 'draft').sudo().unlink()
            except Exception as e:
                _logger.warning("Demo: no se pudieron borrar algunas facturas: %s", e)

        self.env['hr.employee'].sudo().search([('x_is_mechanic', '=', True)]).unlink()

        demo_partners = self.env['res.partner'].search([
            ('x_is_workshop_customer', '=', True),
            ('user_ids', '=', False),
        ])
        for p in demo_partners:
            try:
                p.sudo().unlink()
            except Exception:
                p.write({'active': False, 'x_is_workshop_customer': False})

        # ── IDIOMA ────────────────────────────────────────────────────────────
        if not self.env['res.lang'].search([('code', '=', 'es_ES')], limit=1):
            self.env['res.lang']._activate_lang('es_ES')

        Partner = self.env['res.partner']
        Employee = self.env['hr.employee']
        Brand = self.env['workshop.brand']
        Model = self.env['workshop.model']
        Vehicle = self.env['workshop.vehicle']
        Repair = self.env['workshop.repair']
        Appointment = self.env['workshop.appointment']
        History = self.env['workshop.vehicle.history']

        # ── 1. CLIENTES ───────────────────────────────────────────────────────
        clientes_data = [
            ('María García López',       '612345678', 'maria.garcia@correo.es'),
            ('José Martínez Ruiz',       '623456789', 'jose.martinez@correo.es'),
            ('Ana López García',         '634567890', 'ana.lopez@correo.es'),
            ('Pedro Sánchez Díaz',       '645678901', 'pedro.sanchez@correo.es'),
            ('Carmen Fernández Torres',  '656789012', 'carmen.fernandez@correo.es'),
            ('Miguel González Moreno',   '667890123', 'miguel.gonzalez@correo.es'),
            ('Laura Rodríguez Jiménez',  '678901234', 'laura.rodriguez@correo.es'),
            ('Antonio Hernández Castro', '689012345', 'antonio.hernandez@correo.es'),
            ('Isabel Gómez Vargas',      '690123456', 'isabel.gomez@correo.es'),
            ('David Muñoz Blanco',       '601234567', 'david.munoz@correo.es'),
        ]
        partners = []
        for name, phone, email in clientes_data:
            p = Partner.create({
                'name': name, 'phone': phone, 'email': email,
                'x_is_workshop_customer': True, 'lang': 'es_ES',
            })
            partners.append(p)

        # ── 2. MECÁNICOS ──────────────────────────────────────────────────────
        # Fotos reales de pravatar.cc (número = avatar consistente para cada empleado)
        mecanicos_data = [
            ('Carlos Pérez Méndez',   28.0, 'Mecánico de Motor',       5),
            ('Elena Ruiz López',      27.0, 'Mecánica Eléctrica',       45),
            ('Javier Moreno Sanz',    22.0, 'Chapista y Pintor',        15),
            ('Nuria García Torres',   30.0, 'Técnica de Diagnóstico',   49),
            ('Raúl Torres García',    20.0, 'Mecánico General',         12),
            ('Marta Blanco Ruiz',     24.0, 'Especialista en Frenos',   47),
        ]
        mechanics = []
        for name, cost, job_title, avatar_n in mecanicos_data:
            emp_vals = {
                'name': name,
                'x_is_mechanic': True,
                'x_hourly_cost': cost,
                'job_title': job_title,
            }
            img = fetch_image(f"https://i.pravatar.cc/300?img={avatar_n}")
            if img:
                emp_vals['image_1920'] = img
            mechanics.append(Employee.create(emp_vals))

        # ── 3. MARCAS Y MODELOS ───────────────────────────────────────────────
        marcas_modelos = {
            'SEAT':       ['Ibiza', 'León', 'Arona', 'Ateca'],
            'RENAULT':    ['Clio', 'Mégane', 'Captur', 'Koleos'],
            'TOYOTA':     ['Corolla', 'Yaris', 'RAV4', 'C-HR'],
            'FORD':       ['Focus', 'Fiesta', 'Mustang', 'Kuga'],
            'VOLKSWAGEN': ['Golf', 'Polo', 'Tiguan', 'Passat'],
            'BMW':        ['Serie 1', 'Serie 3', 'X3', 'X5'],
            'MERCEDES':   ['Clase A', 'Clase C', 'GLA', 'GLC'],
            'AUDI':       ['A3', 'A4', 'Q3', 'Q5'],
            'PEUGEOT':    ['208', '308', '2008', '3008'],
            'KIA':        ['Rio', 'Ceed', 'Sportage', 'Stonic'],
        }
        brand_model_cache = {}
        for marca, modelos_lista in marcas_modelos.items():
            b = Brand.search([('name', '=', marca)], limit=1)
            if not b:
                b = Brand.create({'name': marca})
            brand_model_cache[marca] = {}
            for mod in modelos_lista:
                m = Model.search([('name', '=', mod), ('x_brand_id', '=', b.id)], limit=1)
                if not m:
                    m = Model.create({'name': mod, 'x_brand_id': b.id})
                brand_model_cache[marca][mod] = (b, m)

        # ── 4. VEHÍCULOS ──────────────────────────────────────────────────────
        # (matrícula, año, marca, modelo, combustible, color, kms, índice_cliente)
        vehiculos_data = [
            ('1234-BCF', 2019, 'SEAT',       'Arona',   'gasoline', 'blanco',  42000, 0),
            ('5678-DGH', 2016, 'RENAULT',    'Mégane',  'diesel',   'gris',    89000, 0),
            ('9012-JKL', 2021, 'TOYOTA',     'Corolla', 'hybrid',   'azul',    21000, 1),
            ('3456-MNP', 2014, 'BMW',        'Serie 3', 'diesel',   'negro',  142000, 1),
            ('7890-QRS', 2022, 'VOLKSWAGEN', 'Golf',    'gasoline', 'blanco',   8500, 2),
            ('2345-TVW', 2018, 'FORD',       'Focus',   'diesel',   'rojo',    67000, 2),
            ('6789-XYZ', 2020, 'KIA',        'Sportage','hybrid',   'gris',    35000, 3),
            ('0123-ABD', 2013, 'MERCEDES',   'Clase A', 'gasoline', 'plata',  178000, 3),
            ('4567-CEF', 2023, 'SEAT',       'León',    'hybrid',   'azul',     5200, 4),
            ('8901-GHJ', 2017, 'AUDI',       'A3',      'diesel',   'gris',    95000, 4),
            ('3210-KLM', 2021, 'PEUGEOT',    '208',     'electric', 'blanco',  18000, 5),
            ('7654-NPQ', 2015, 'TOYOTA',     'RAV4',    'hybrid',   'negro',  123000, 5),
            ('1098-RST', 2019, 'VOLKSWAGEN', 'Tiguan',  'diesel',   'plata',   58000, 6),
            ('5432-VWX', 2020, 'RENAULT',    'Captur',  'gasoline', 'rojo',    41000, 6),
            ('9876-YZA', 2016, 'BMW',        'X3',      'diesel',   'negro',  108000, 7),
            ('4321-BCD', 2022, 'KIA',        'Ceed',    'gasoline', 'azul',    12000, 7),
            ('8765-EFG', 2018, 'FORD',       'Kuga',    'diesel',   'gris',    73000, 8),
            ('2109-HIJ', 2023, 'MERCEDES',   'GLA',     'hybrid',   'blanco',   3000, 8),
            ('6543-KMN', 2014, 'AUDI',       'Q3',      'diesel',   'plata',  156000, 9),
            ('0987-PQR', 2020, 'PEUGEOT',    '308',     'gasoline', 'rojo',    29000, 9),
        ]
        vehicles = []
        for i, (plate, year, marca, modelo, fuel, color, kms, cli_idx) in enumerate(vehiculos_data):
            cache = brand_model_cache.get(marca, {}).get(modelo, (False, False))
            brand_rec, model_rec = cache

            # Intentar foto real de Wikimedia; si falla, generar imagen con PIL
            img = Vehicle._fetch_image_wikimedia(marca, modelo, year)
            if not img:
                img = self._make_vehicle_image(plate, marca, modelo, year, color)

            v_vals = {
                'x_license_plate': plate,
                'x_brand_id': brand_rec.id if brand_rec else False,
                'x_model_id': model_rec.id if model_rec else False,
                'x_owner_id': partners[cli_idx].id,
                'x_year': str(year),
                'x_mileage': kms,
                'x_fuel_type': fuel,
                'color': color,
            }
            if img:
                v_vals['image_1920'] = img
            vehicles.append(Vehicle.create(v_vals))

        # ── 5. CITAS ──────────────────────────────────────────────────────────
        # (v_idx, mec_idx, días_offset, tipo, estado, notas)
        # días_offset negativo = pasado, positivo = futuro
        citas_config = [
            (0,  0, -120, 'maintenance', 'done',        'Revisión 40.000 km'),
            (1,  2,  -90, 'repair',      'done',        'Reparación freno trasero derecho'),
            (2,  3,  -75, 'diagnostic',  'done',        'Diagnóstico: fallo en arranque'),
            (3,  1,  -60, 'repair',      'done',        'Sustitución batería 12V'),
            (4,  0,  -45, 'revision',    'done',        'Revisión general previa a ITV'),
            (5,  4,  -40, 'repair',      'done',        'Cambio de aceite, filtros y bujías'),
            (6,  5,  -30, 'maintenance', 'done',        'Revisión frenos y amortiguadores'),
            (7,  2,  -25, 'repair',      'done',        'Reparación módulo faros LED'),
            (8,  3,  -15, 'diagnostic',  'in_workshop', 'Pérdida de potencia en autovía'),
            (9,  0,  -10, 'repair',      'in_workshop', 'Ruido metálico al acelerar'),
            (10, 1,   -5, 'revision',    'confirmed',   'Revisión 10.000 km'),
            (11, 4,   -3, 'repair',      'confirmed',   'Cambio neumáticos de invierno'),
            (12, 5,    3, 'revision',    'confirmed',   'Mantenimiento programado 15.000 km'),
            (13, 2,    5, 'maintenance', 'confirmed',   'Mantenimiento general anual'),
            (14, 0,    8, 'repair',      'new',         'Cambio pastillas de freno delanteras'),
            (15, 3,   12, 'diagnostic',  'new',         'Testigo de motor encendido'),
            (16, 1,   15, 'revision',    'new',         'Revisión anual + ITV'),
            (17, 4,   20, 'repair',      'new',         'Reparación sistema de escape'),
            (18, 5,   25, 'maintenance', 'new',         'Revisión 5.000 km'),
            (19, 2,   30, 'repair',      'new',         'Fallo sensor de aparcamiento trasero'),
        ]
        hoy_dt = datetime.now()
        appointments = []
        for v_idx, mec_idx, days, tipo, estado, notas in citas_config:
            fecha = hoy_dt + timedelta(days=days)
            cita = Appointment.create({
                'x_partner_id': vehicles[v_idx].x_owner_id.id,
                'x_vehicle_id': vehicles[v_idx].id,
                'x_date_appointment': fecha,
                'x_service_type': tipo,
                'state': estado,
                'x_notes': notas,
            })
            appointments.append(cita)

        # ── 6. REPARACIONES ───────────────────────────────────────────────────
        # (cita_idx, categoria, estado, km_entrada, nota, lineas)
        # lineas: [(tipo, descripcion, qty, precio)]
        reparaciones_config = [
            (0, 'general', 'delivered', 41800,
             'Revisión de 40.000 km completada sin incidencias',
             [('labor', 'Revisión completa', 1, 28.0),
              ('part', 'Filtro de aceite', 1, 18.50),
              ('part', 'Filtro de aire', 1, 12.00),
              ('part', 'Aceite motor 5W30 5L', 1, 35.00)]),

            (1, 'ruedas', 'delivered', 88700,
             'Freno trasero derecho: pastillas y disco desgastados',
             [('labor', 'Reparación frenos - 2h', 2, 22.0),
              ('part', 'Pastillas de freno traseras', 1, 45.00),
              ('part', 'Disco de freno trasero dcho.', 1, 82.00)]),

            (2, 'motor', 'delivered', 20900,
             'Sensor de cigüeñal defectuoso causaba el fallo de arranque',
             [('labor', 'Diagnóstico y reparación - 3h', 3, 30.0),
              ('part', 'Sensor posición cigüeñal', 1, 78.00)]),

            (3, 'general', 'delivered', 141500,
             'Batería 12V agotada por cortocircuito en el módulo de luces',
             [('labor', 'Diagnóstico y sustitución - 1.5h', 1.5, 27.0),
              ('part', 'Batería AGM 70Ah', 1, 125.00)]),

            (4, 'general', 'delivered', 41700,
             'Revisión ITV: líquido de frenos al límite, sustituido',
             [('labor', 'Revisión + cambio líquido frenos', 1.5, 28.0),
              ('part', 'Líquido de frenos DOT4 1L', 1, 14.00)]),

            (5, 'motor', 'delivered', 66500,
             'Mantenimiento preventivo: aceite, filtros y bujías',
             [('labor', 'Mantenimiento preventivo - 1.5h', 1.5, 20.0),
              ('part', 'Aceite motor 5W40 5L', 1, 38.00),
              ('part', 'Filtro de aceite', 1, 14.00),
              ('part', 'Juego bujías (x4)', 1, 32.00)]),

            (6, 'ruedas', 'delivered', 34600,
             'Frenos y amortiguadores revisados: desgaste normal, todo correcto',
             [('labor', 'Revisión frenos y suspensión - 2h', 2, 24.0)]),

            (7, 'luces', 'delivered', 177800,
             'Módulo LED faro delantero izquierdo fundido, sustituido',
             [('labor', 'Diagnóstico + sustitución - 1.5h', 1.5, 22.0),
              ('part', 'Módulo LED faro delantero izq.', 1, 165.00)]),

            (8, 'motor', 'in_progress', 57800,
             'Diagnóstico en curso: pérdida de potencia en autovía',
             [('labor', 'Diagnóstico electrónico - 2h', 2, 30.0)]),

            (9, 'general', 'diagnosis', 94800,
             'Ruido metálico en aceleración - pendiente apertura de motor',
             [('labor', 'Inspección inicial - 1h', 1, 28.0)]),
        ]

        for cita_idx, cat, estado, km_in, nota, lineas in reparaciones_config:
            cita = appointments[cita_idx]
            v_idx, mec_idx, days_offset = citas_config[cita_idx][:3]
            vehiculo = vehicles[v_idx]
            mecanico = mechanics[mec_idx]
            fecha_entrada = (hoy_dt + timedelta(days=days_offset)).date()

            rep_vals = {
                'x_partner_id': vehiculo.x_owner_id.id,
                'x_vehicle_id': vehiculo.id,
                'x_appointment_id': cita.id,
                'x_mechanic_id': mecanico.id,
                'x_entry_date': fecha_entrada,
                'x_expected_delivery_date': fecha_entrada + timedelta(days=3),
                'x_category': cat,
                'state': estado,
                'x_note': nota,
                'x_mileage_in': km_in,
            }
            if estado == 'delivered':
                rep_vals['x_delivery_date'] = fecha_entrada + timedelta(days=2)

            rep = Repair.create(rep_vals)
            cita.write({'x_repair_id': rep.id})

            for tipo, desc, qty, precio in lineas:
                self.env['workshop.repair.line'].create({
                    'x_repair_id': rep.id,
                    'x_line_type': tipo,
                    'description': desc,
                    'x_quantity': qty,
                    'x_price_unit': precio,
                })

            if estado in ('done', 'delivered'):
                inv_lines = [(0, 0, {'name': d, 'quantity': q, 'price_unit': p})
                             for _, d, q, p in lineas]
                invoice = self.env['account.move'].create({
                    'move_type': 'out_invoice',
                    'partner_id': vehiculo.x_owner_id.id,
                    'invoice_date': fecha_entrada,
                    'invoice_origin': rep.name,
                    'invoice_line_ids': inv_lines,
                })
                rep.x_invoice_id = invoice.id

            if estado == 'delivered':
                History.create({
                    'x_vehicle_id': vehiculo.id,
                    'x_repair_id': rep.id,
                    'x_event_type': 'repair',
                    'date': rep_vals['x_delivery_date'],
                    'x_mileage': km_in,
                    'description': nota,
                })

        return True
