from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from markupsafe import Markup
from datetime import date, timedelta, datetime
import logging

_logger = logging.getLogger(__name__)


class WorkshopAppointment(models.Model):
    _name = "workshop.appointment"
    _description = "Cita de taller"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string="Referencia",
        default=lambda self: _('Nueva Cita'),
        readonly=True,
        copy=False,
    )
    x_partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Cliente",
        required=True,
        tracking=True,
    )
    x_vehicle_id = fields.Many2one(
        comodel_name="workshop.vehicle",
        string="Vehículo",
        required=True,
    )
    x_vehicle_image = fields.Binary(
        related="x_vehicle_id.image_1920",
        string="Foto del Vehículo",
        readonly=True,
    )
    x_date_appointment = fields.Datetime(
        string="Fecha cita",
        required=True,
        tracking=True,
    )
    x_service_type = fields.Selection([
        ('revision', 'Revisión'),
        ('repair', 'Reparación'),
        ('maintenance', 'Mantenimiento'),
        ('diagnostic', 'Diagnóstico'),
    ], string="Tipo de servicio", tracking=True)

    state = fields.Selection([
        ("new", "Nueva"),
        ("confirmed", "Confirmada"),
        ("in_workshop", "En Taller"),
        ("done", "Realizada"),
        ("cancelled", "Cancelada"),
    ], string="Estado", default="new", tracking=True)

    x_repair_id = fields.Many2one(
        comodel_name="workshop.repair",
        string="Orden de reparación",
        readonly=True,
    )
    x_mechanic_id = fields.Many2one(
        comodel_name="hr.employee",
        string="Mecánico asignado",
        domain=[('x_is_mechanic', '=', True)],
        tracking=True,
    )
    x_duration = fields.Float(string="Duración estimada (h)", default=1.0)
    x_date_end = fields.Datetime(
        string="Fin previsto",
        compute="_compute_date_end",
        store=True,
    )
    x_notes = fields.Text(string="Observaciones")
    x_reminder_sent = fields.Boolean(
        string="Recordatorio enviado",
        default=False,
        copy=False,
        help="Marca automática cuando el cron ha enviado el recordatorio por email.",
    )

    # Calcula el fin previsto sumando la duración estimada a la hora de inicio de la cita
    @api.depends('x_date_appointment', 'x_duration')
    def _compute_date_end(self):
        for rec in self:
            if rec.x_date_appointment and rec.x_duration:
                rec.x_date_end = rec.x_date_appointment + timedelta(hours=rec.x_duration)
            else:
                rec.x_date_end = rec.x_date_appointment

    # Impide asignar al mismo mecánico dos citas con horarios solapados
    @api.constrains('x_date_appointment', 'x_date_end', 'x_mechanic_id')
    def _check_mechanic_overlap(self):
        for rec in self:
            if not rec.x_mechanic_id or not rec.x_date_appointment or not rec.x_date_end:
                continue
            overlapping = self.search([
                ('id', '!=', rec.id),
                ('x_mechanic_id', '=', rec.x_mechanic_id.id),
                ('state', 'not in', ['done', 'cancelled']),
                ('x_date_appointment', '<', rec.x_date_end),
                ('x_date_end', '>', rec.x_date_appointment),
            ])
            if overlapping:
                raise ValidationError(
                    _(
                        "El mecánico %s ya tiene una cita en ese horario:\n"
                        "%s (%s – %s)"
                    ) % (
                        rec.x_mechanic_id.name,
                        overlapping[0].name,
                        overlapping[0].x_date_appointment,
                        overlapping[0].x_date_end,
                    )
                )

    # Valida que la fecha de cita esté dentro del rango permitido de ±2 años
    @api.constrains('x_date_appointment')
    def _check_date_appointment(self):
        limite_pasado = datetime.now().replace(tzinfo=None) - timedelta(days=730)  # 2 años atrás
        limite_futuro = datetime.now().replace(tzinfo=None) + timedelta(days=730)  # 2 años adelante
        for rec in self:
            if rec.x_date_appointment:
                dt = fields.Datetime.from_string(str(rec.x_date_appointment)) if isinstance(
                    rec.x_date_appointment, str) else rec.x_date_appointment
                if hasattr(dt, 'replace'):
                    dt = dt.replace(tzinfo=None)
                if dt < limite_pasado:
                    raise ValidationError("La fecha de la cita no puede ser anterior a 2 años atrás.")
                if dt > limite_futuro:
                    raise ValidationError("La fecha de la cita no puede estar a más de 2 años en el futuro.")

    # Asigna el número de secuencia automático al crear una nueva cita
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('Nueva Cita')) == _('Nueva Cita'):
                vals['name'] = self.env['ir.sequence'].next_by_code('workshop.appointment') or _('Nueva Cita')
        return super().create(vals_list)

    # Confirma la cita pasando su estado a "confirmada"
    def action_confirm(self):
        self.write({'state': 'confirmed'})

    # Cancela la cita
    def action_cancel(self):
        self.write({'state': 'cancelled'})

    # Marca la cita como realizada
    def action_done(self):
        self.write({'state': 'done'})

    # Crea una orden de reparación desde la cita y pasa el estado a "en taller"
    def action_create_repair(self):
        repair = self.env['workshop.repair'].create({
            'x_partner_id': self.x_partner_id.id,
            'x_vehicle_id': self.x_vehicle_id.id,
            'x_appointment_id': self.id,
        })
        self.write({
            'x_repair_id': repair.id,
            'state': 'in_workshop',
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'workshop.repair',
            'res_id': repair.id,
            'view_mode': 'form',
        }
    
    # Abre la ficha del cliente vinculado a la cita en modo formulario
    def action_open_partner(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'res.partner',
            'res_id': self.x_partner_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    # Cron: envía recordatorio por email a todas las citas confirmadas del día siguiente
    @api.model
    def _cron_send_reminders(self):
        tomorrow_start = fields.Datetime.now().replace(
            hour=0, minute=0, second=0
        ) + timedelta(days=1)
        tomorrow_end = tomorrow_start.replace(hour=23, minute=59, second=59)

        appointments = self.search([
            ('state', '=', 'confirmed'),
            ('x_date_appointment', '>=', tomorrow_start),
            ('x_date_appointment', '<=', tomorrow_end),
            ('x_reminder_sent', '=', False),
        ])

        template = self.env.ref(
            'taller_management.mail_template_appointment_reminder',
            raise_if_not_found=False,
        )

        for appointment in appointments:
            try:
                if template and appointment.x_partner_id.email:
                    template.send_mail(
                        appointment.id,
                        force_send=True,
                        email_layout_xmlid='mail.mail_notification_light',
                    )
                    _logger.info(
                        "Recordatorio email enviado a %s para cita %s",
                        appointment.x_partner_id.email,
                        appointment.name,
                    )
                else:
                    appointment.message_post(
                        body=Markup(_(
                            "<b>Recordatorio automático:</b> La cita está programada para mañana "
                            "(<b>%s</b>). "
                            "El cliente <b>%s</b> no tiene email registrado; "
                            "se recomienda contactarle por teléfono."
                        )) % (
                            appointment.x_date_appointment,
                            appointment.x_partner_id.name,
                        ),
                        message_type='comment',
                        subtype_xmlid='mail.mt_note',
                    )

                appointment.x_reminder_sent = True

            except Exception as e:
                _logger.error(
                    "Error enviando recordatorio para cita %s: %s",
                    appointment.name, str(e),
                )

        _logger.info(
            "Cron recordatorios: %d citas procesadas.", len(appointments)
        )

    # Cron: cancela automáticamente las citas confirmadas cuya fecha de inicio ya ha pasado
    @api.model
    def _cron_close_expired(self):
        try:
            now = fields.Datetime.now()
            expired = self.search([
                ('state', 'in', ['confirmed', 'new']),
                ('x_date_appointment', '<', now),
            ])

            if expired:
                expired.write({'state': 'cancelled'})
                for appointment in expired:
                    appointment.message_post(
                        body=Markup(_("Cita <b>cancelada automáticamente</b> por el sistema: la fecha ha pasado sin registrar asistencia del cliente.")),
                        message_type='comment',
                        subtype_xmlid='mail.mt_note',
                    )
                _logger.info(
                    "Cron cierre expiradas: %d citas canceladas automáticamente.",
                    len(expired),
                )
        except Exception as e:
            _logger.error("Error en cron _cron_close_expired: %s", e)