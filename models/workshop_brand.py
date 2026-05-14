from odoo import models, fields, api
from odoo.exceptions import UserError
import requests
import logging

_logger = logging.getLogger(__name__)

# url de una lista de marcas de coches europeos
EUROPEAN_CATALOG_URL = "https://raw.githubusercontent.com/matthlavacka/car-list/master/car-list.json"

# url de la api de marcas de usa
NHTSA_MODELS_URL = "https://vpic.nhtsa.dot.gov/api/vehicles/getmodelsformake/{}?format=json"


class WorkshopBrand(models.Model):
    _name = "workshop.brand"
    _description = "Marcas de Vehículos"
    _order = "name asc"

    name = fields.Char(string="Marca", required=True)
    x_model_ids = fields.One2many(
        comodel_name="workshop.model",
        inverse_name="x_brand_id",
        string="Modelos"
    )
    x_model_count = fields.Integer(
        string="Nº Modelos",
        compute="_compute_model_count"
    )

    _sql_constraints = [
        ('brand_name_unique', 'unique(name)', 'Esta marca ya existe')
    ]

    # esto hace que el nombre de la marca siempre este en mayusculas al guardar
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'name' in vals:
                vals['name'] = vals['name'].upper()
        return super().create(vals_list)

    # lo mismo pero cuando editas una marca ya creada
    def write(self, vals):
        if 'name' in vals:
            vals['name'] = vals['name'].upper()
        return super().write(vals)

    # cuenta cuantos modelos tiene cada marca
    @api.depends("x_model_ids")
    def _compute_model_count(self):
        for rec in self:
            rec.x_model_count = len(rec.x_model_ids)


    # este es el boton gordo que se conecta a internet para bajar todas las marcas del mundo
    # usa una lista de github para europa y otra de usa para marcas americanas
    @api.model
    def action_load_popular_brands(self):
        brands_added = 0
        models_added = 0

        # ---- FUENTE 1: Catálogo europeo ----
        try:
            resp = requests.get(EUROPEAN_CATALOG_URL, timeout=15)
            resp.raise_for_status()
            eu_data = resp.json()

            for item in eu_data:
                brand_name = (item.get("brand") or "").strip()
                if not brand_name:
                    continue

                brand = self.search([('name', '=ilike', brand_name)], limit=1)
                if not brand:
                    brand = self.create({'name': brand_name})
                    brands_added += 1

                existing_models = set(
                    m.name.lower() for m in brand.x_model_ids
                )
                for model_name in item.get("models", []):
                    model_name = model_name.strip()
                    if model_name and model_name.lower() not in existing_models:
                        self.env['workshop.model'].create({
                            'name': model_name,
                            'x_brand_id': brand.id,
                        })
                        existing_models.add(model_name.lower())
                        models_added += 1

        except Exception as e:
            _logger.warning("Error cargando catálogo europeo: %s", e)

        # estas marcas son las que faltan en la lista de antes, son las americanas
        american_extra = [
            "Chevrolet", "Dodge", "GMC", "Buick", "Cadillac",
            "Jeep", "Lincoln", "Chrysler", "Ram", "Tesla",
            "Hummer", "Pontiac", "Saturn", "Oldsmobile"
        ]
        for brand_name in american_extra:
            brand = self.search([('name', '=ilike', brand_name)], limit=1)
            if not brand:
                brand = self.create({'name': brand_name})
                brands_added += 1

            if brand.x_model_count == 0:
                try:
                    added = self._load_nhtsa_models(brand)
                    models_added += added
                except Exception as e:
                    _logger.warning("NHTSA falló para %s: %s", brand_name, e)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Catalogo Completo Cargado',
                'message': (
                    f"Se han importado {brands_added} marcas nuevas "
                    f"y {models_added} modelos (fuentes: Europa + NHTSA USA)."
                ),
                'type': 'success',
                'sticky': False,
            }
        }


    # boton para bajar los modelos de una marca en concreto desde la api de usa
    def action_load_models_from_api(self):
        self.ensure_one()
        try:
            added = self._load_nhtsa_models(self)
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Modelos actualizados',
                    'message': f"Se cargaron {added} modelos nuevos para {self.name} desde NHTSA.",
                    'type': 'success',
                    'sticky': False,
                }
            }
        except Exception as e:
            raise UserError(f"Error al conectar con NHTSA: {str(e)}")


    # funcion interna que hace la peticion a la api de internet y guarda los modelos
    def _load_nhtsa_models(self, brand):
        url = NHTSA_MODELS_URL.format(requests.utils.quote(brand.name))
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        existing = set(m.name.lower() for m in brand.x_model_ids)
        added = 0
        for item in data.get("Results", []):
            model_name = (item.get("Model_Name") or "").strip()
            if model_name and model_name.lower() not in existing:
                self.env['workshop.model'].create({
                    'name': model_name,
                    'x_brand_id': brand.id,
                })
                existing.add(model_name.lower())
                added += 1
        return added