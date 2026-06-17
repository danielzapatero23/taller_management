import re
import base64
import logging
from datetime import datetime
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class WorkshopVehicle(models.Model):
    _name = "workshop.vehicle"
    _description = "Vehículos"
    _rec_name = "x_license_plate"

    x_license_plate = fields.Char(string="Matrícula")
    x_vin = fields.Char(string="VIN", size=17)
    image_1920 = fields.Binary("Foto del vehículo")
    x_brand_id = fields.Many2one("workshop.brand", string="Marca", ondelete='restrict')
    x_model_id = fields.Many2one("workshop.model", string="Modelo", ondelete='restrict')
    x_year = fields.Char(string="Año")
    x_fuel_type = fields.Selection([
        ('gasoline', 'Gasolina'),
        ('diesel', 'Diésel'),
        ('electric', 'Eléctrico'),
        ('hybrid', 'Híbrido'),
    ], string="Combustible")
    x_mileage = fields.Integer(string="Kilometraje")
    color = fields.Selection([
        ('blanco',   'Blanco'),
        ('negro',    'Negro'),
        ('gris',     'Gris'),
        ('plata',    'Plata'),
        ('rojo',     'Rojo'),
        ('azul',     'Azul'),
        ('verde',    'Verde'),
        ('naranja',  'Naranja'),
        ('marron',   'Marrón'),
        ('beige',    'Beige'),
    ], string="Color")
    x_owner_id = fields.Many2one("res.partner", string="Propietario", ondelete='set null')
    x_note = fields.Text(string="Observaciones")

    x_repair_ids = fields.One2many("workshop.repair", "x_vehicle_id", string="Reparaciones")
    x_history_ids = fields.One2many("workshop.vehicle.history", "x_vehicle_id", string="Historial")
    x_appointment_ids = fields.One2many("workshop.appointment", "x_vehicle_id", string="Citas")

    x_appointment_count = fields.Integer(string="Citas", compute='_compute_appointment_count')
    x_repair_count = fields.Integer(string="Reparaciones", compute='_compute_repair_count')

    # Cuenta el número de citas asociadas al vehículo
    @api.depends('x_appointment_ids')
    def _compute_appointment_count(self):
        for record in self:
            record.x_appointment_count = len(record.x_appointment_ids)

    # Cuenta el número de reparaciones asociadas al vehículo
    @api.depends('x_repair_ids')
    def _compute_repair_count(self):
        for record in self:
            record.x_repair_count = len(record.x_repair_ids)

    # Abre la lista de citas filtrada por este vehículo
    def action_view_appointments(self):
        self.ensure_one()
        return {
            'name': 'Citas del Vehículo',
            'type': 'ir.actions.act_window',
            'res_model': 'workshop.appointment',
            'view_mode': 'tree,form',
            'domain': [('x_vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id, 'default_partner_id': self.x_owner_id.id},
        }

    # Abre la lista de reparaciones filtrada por este vehículo
    def action_view_repairs(self):
        self.ensure_one()
        return {
            'name': 'Reparaciones del Vehículo',
            'type': 'ir.actions.act_window',
            'res_model': 'workshop.repair',
            'view_mode': 'tree,form',
            'domain': [('x_vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id, 'default_partner_id': self.x_owner_id.id},
        }

    # Valida el formato de matrícula española: 4 dígitos + guión + 3 letras (ej: 1234-BCF)
    @api.constrains('x_license_plate')
    def _check_license_plate(self):
        for rec in self:
            if rec.x_license_plate:
                plate = rec.x_license_plate.upper().strip()
                if not re.match(r'^\d{4}-[A-Z]{3}$', plate):
                    raise ValidationError(
                        "La matrícula debe tener el formato español: 4 dígitos + guión + 3 letras (ej: 1234-BCF)."
                    )

    # Valida que el año del vehículo sea un número entre 1900 y el año actual + 1
    @api.constrains('x_year')
    def _check_year(self):
        for rec in self:
            if rec.x_year:
                try:
                    y = int(rec.x_year)
                    max_year = datetime.now().year + 1
                    if y < 1900 or y > max_year:
                        raise ValidationError(f"El año del vehículo debe estar entre 1900 y {max_year}.")
                except ValueError:
                    raise ValidationError("El año debe ser un número válido (ej: 2020).")

    # Valida que el kilometraje del vehículo no sea negativo
    @api.constrains('x_mileage')
    def _check_mileage(self):
        for rec in self:
            if rec.x_mileage < 0:
                raise ValidationError("El kilometraje no puede ser negativo.")

    # Busca foto real del vehículo en Wikipedia/Wikimedia (API pública); devuelve base64 o False
    @staticmethod
    def _fetch_image_wikimedia(brand, model_name, year=None):
        try:
            import requests
            HEADERS = {"User-Agent": "TallerManagementOdoo/1.0 (educational project)"}

            queries = list(dict.fromkeys(filter(None, [
                f"{brand} {model_name} {year}" if year else None,
                f"{brand} {model_name}",
            ])))

            with requests.Session() as session:
                session.headers.update(HEADERS)

                for lang in ("en", "es"):
                    API = f"https://{lang}.wikipedia.org/w/api.php"
                    for q in queries:
                        try:
                            # Paso 1: obtener thumbnail de la imagen principal del artículo
                            r = session.get(API, params={
                                "action": "query",
                                "titles": q,
                                "prop": "pageimages",
                                "pithumbsize": 800,
                                "pilicense": "any",
                                "format": "json",
                            }, timeout=8)
                            r.raise_for_status()
                            pages = r.json().get("query", {}).get("pages", {})
                        except Exception as e:
                            _logger.debug("Wikipedia pageimages falló (%s) %r: %s", lang, q, e)
                            continue

                        for page in pages.values():
                            thumb = page.get("thumbnail", {})
                            img_url = thumb.get("source")
                            if not img_url:
                                continue
                            w = thumb.get("width", 0)
                            h = thumb.get("height", 1)
                            if w < 300 or (h > 0 and w / h < 0.8):
                                continue
                            try:
                                img_r = session.get(img_url, timeout=12)
                                if img_r.status_code == 429:
                                    _logger.debug("Wikipedia rate-limit (429) para %r", q)
                                    continue
                                img_r.raise_for_status()
                                ct = img_r.headers.get("content-type", "")
                                if "image/" in ct and "svg" not in ct:
                                    _logger.info(
                                        "Foto obtenida de Wikipedia (%s) para %s %s",
                                        lang, brand, model_name,
                                    )
                                    return base64.b64encode(img_r.content)
                            except Exception as e:
                                _logger.debug("Wikipedia descarga falló %r: %s", img_url, e)
                                continue

                # Fallback: búsqueda directa en Wikimedia Commons si Wikipedia no devuelve nada
                COMMONS_API = "https://commons.wikimedia.org/w/api.php"
                for q in queries:
                    try:
                        r = session.get(COMMONS_API, params={
                            "action": "query", "list": "search",
                            "srsearch": q, "srnamespace": "6",
                            "format": "json", "srlimit": "10",
                        }, timeout=8)
                        r.raise_for_status()
                        results = r.json().get("query", {}).get("search", [])
                    except Exception as e:
                        _logger.debug("Commons búsqueda falló para %r: %s", q, e)
                        continue

                    for result in results:
                        file_title = result.get("title", "")
                        low = file_title.lower()
                        if any(w in low for w in ("logo", "icon", "badge", "emblem",
                                                  "symbol", "svg", "flag", "coat")):
                            continue
                        try:
                            r2 = session.get(COMMONS_API, params={
                                "action": "query", "titles": file_title,
                                "prop": "imageinfo",
                                "iiprop": "url|size|mime",
                                "iiurlwidth": 800,
                                "format": "json",
                            }, timeout=8)
                            r2.raise_for_status()
                            pages = r2.json().get("query", {}).get("pages", {})
                        except Exception as e:
                            _logger.debug("Commons imageinfo falló para %r: %s", file_title, e)
                            continue

                        for page in pages.values():
                            for info in page.get("imageinfo", []):
                                if info.get("mime") not in ("image/jpeg", "image/png"):
                                    continue
                                w = info.get("width", 0)
                                h = info.get("height", 0)
                                if w < 300 or h < 150 or (h > 0 and w / h < 0.8):
                                    continue
                                img_url = info.get("thumburl") or info.get("url")
                                if not img_url:
                                    continue
                                try:
                                    img_r = session.get(img_url, timeout=12)
                                    if img_r.status_code == 429:
                                        _logger.debug("Commons rate-limit (429) %s", file_title)
                                        continue
                                    img_r.raise_for_status()
                                    ct = img_r.headers.get("content-type", "")
                                    if "image/" in ct and "svg" not in ct:
                                        _logger.info(
                                            "Foto obtenida de Commons para %s %s: %s",
                                            brand, model_name, file_title,
                                        )
                                        return base64.b64encode(img_r.content)
                                except Exception as e:
                                    _logger.debug("Commons descarga falló %s: %s", file_title, e)
                                    continue
        except Exception as e:
            _logger.warning("_fetch_image_wikimedia falló: %s", e)
        return False

    # Intenta obtener la foto real del vehículo desde Wikimedia Commons al pulsar el botón
    def action_fetch_vehicle_image(self):
        self.ensure_one()
        if not self.x_brand_id or not self.x_model_id:
            raise UserError(_("Indica la marca y el modelo antes de buscar la foto."))

        img = self._fetch_image_wikimedia(
            self.x_brand_id.name,
            self.x_model_id.name,
            self.x_year or None,
        )
        if img:
            self.image_1920 = img
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Foto encontrada"),
                    "message": _("Se ha descargado una foto de Wikimedia Commons."),
                    "type": "success",
                    "sticky": False,
                },
            }
        else:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": _("Sin resultado"),
                    "message": _(
                        "No se encontró una foto adecuada en Wikimedia Commons "
                        "para %s %s. Puedes subir una foto manualmente."
                    ) % (self.x_brand_id.name, self.x_model_id.name),
                    "type": "warning",
                    "sticky": False,
                },
            }

    # Carga los modelos de la marca desde la API si la marca no tiene ninguno registrado
    @api.onchange('x_brand_id')
    def _onchange_brand_id(self):
        if self.x_brand_id and self.x_brand_id.x_model_count == 0:
            try:
                self.x_brand_id.action_load_models_from_api()
            except Exception as e:
                _logger.warning("Error cargando modelos desde API para %s: %s", self.x_brand_id.name, e)