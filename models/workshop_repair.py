from odoo import models, fields, api, _
from odoo.exceptions import UserError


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
    x_entry_date = fields.Date(string="Fecha de entrada")
    x_expected_delivery_date = fields.Date(string="Fecha de entrega prevista")
    x_delivery_date = fields.Date(string="Fecha de entrega")
    x_mileage_in = fields.Integer(string="Kilometraje de entrada")

    state = fields.Selection(
        [
            ("draft", "Borrador"),
            ("diagnosis", "Diagnóstico"),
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
    x_invoice_id = fields.Many2one("account.move", string="Factura")
    x_note = fields.Text(string="Observaciones")

    # sobreescribo el create para que ponga el numero de secuencia solo y no ponerlo a mano
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Nueva orden') == 'Nueva orden':
                vals['name'] = self.env['ir.sequence'].next_by_code('workshop.repair') or 'REP-NEW'
        return super().create(vals_list)

    # esto suma todas las lineas de recambios y de horas para calcular el total
    @api.depends('x_line_ids.x_subtotal')
    def _compute_total_amount(self):
        for record in self:
            record.x_total_amount = sum(record.x_line_ids.mapped('x_subtotal'))

    # botones para ir cambiando el estado de la reparacion de forma profesional
    def action_draft(self):
        # volvemos a borrador y lo ponemos en el chatter
        self.message_post(body="🔄 Estado cambiado a <b>Borrador</b>")
        self.write({'state': 'draft'})

    def action_diagnosis(self):
        # empezamos a mirar que le pasa al coche
        self.message_post(body="🔍 Iniciando <b>Diagnóstico</b> del vehículo")
        self.write({'state': 'diagnosis'})

    def action_waiting_parts(self):
        # si no tenemos las piezas, lo dejamos en espera
        self.message_post(body="📦 Vehículo en espera de <b>Recambios</b>")
        self.write({'state': 'waiting_parts'})

    def action_in_progress(self):
        # el mecanico ya se ha puesto manos a la obra
        self.message_post(body="🛠️ Reparación iniciada y <b>En Progreso</b>")
        self.write({'state': 'in_progress'})

    def action_done(self):
        # cuando termina el trabajo, avisamos y cerramos la cita si venia de una
        self.message_post(body="✅ Reparación <b>Finalizada</b>. Pendiente de entrega.")
        self.write({'state': 'done'})
        # Al finalizar, marcamos la cita como realizada si existe
        for record in self:
            if record.x_appointment_id:
                record.x_appointment_id.action_done()

    def action_delivered(self):
        # antes de entregar, odoo obliga a que haya factura (regla de negocio)
        for record in self:
            if not record.x_invoice_id:
                raise UserError(_("Debe crear una factura obligatoriamente antes de marcar la reparación como entregada."))
            
            # anotamos la entrega y la fecha de hoy
            record.message_post(body="🚗 Vehículo <b>Entregado</b> al cliente.")
            record.write({
                'state': 'delivered',
                'x_delivery_date': fields.Date.today()
            })
            
            # esto mete la reparacion en el historial del coche solo para que no haya que hacerlo a mano
            history_exists = self.env['workshop.vehicle.history'].search_count([
                ('x_repair_id', '=', record.id)
            ])
            if not history_exists:
                self.env['workshop.vehicle.history'].create({
                    'x_vehicle_id': record.x_vehicle_id.id,
                    'x_repair_id': record.id,
                    'date': fields.Date.today(),
                    'x_mileage': record.x_mileage_in,
                    'x_event_type': 'repair' if record.x_category != 'general' else 'maintenance',
                    'description': f"Reparación finalizada: {record.x_note or 'Sin observaciones'}",
                })

    def action_cancelled(self):
        # si al final no se hace nada, se cancela y listo
        self.message_post(body="❌ Reparación <b>Cancelada</b>")
        self.write({'state': 'cancelled'})

    # coge la orden de trabajo actual y me crea una factura borrador en el modulo de account
    # le paso las lineas una a una para que cuadre todo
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

    # esto es para el boton inteligente (smart button) que abre la factura creada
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

    # metodo para meter un monton de datos de prueba de golpe sin que fallen
    @api.model
    def _populate_workshop_demo_data(self):
        Partner = self.env['res.partner']
        Employee = self.env['hr.employee']
        Brand = self.env['workshop.brand']
        Model = self.env['workshop.model']
        Vehicle = self.env['workshop.vehicle']
        Repair = self.env['workshop.repair']
        Appointment = self.env['workshop.appointment']

        # Asegurarse de que el idioma español está instalado o usarlo si lo está
        lang = self.env['res.lang'].search([('code', '=', 'es_ES')], limit=1)
        if not lang:
            self.env['res.lang']._activate_lang('es_ES')

        # 1. Crear Clientes (20 clientes)
        clientes_data = [
            {'name': 'Antonio Alcántara', 'phone': '600111222', 'email': 'antonio@cuentame.com'},
            {'name': 'Beatriz Pinzón', 'phone': '622333444', 'email': 'betty@ecomoda.com'},
            {'name': 'Carlos Sainz', 'phone': '633444555', 'email': 'carlos@rally.com'},
            {'name': 'Diana Prince', 'phone': '644555666', 'email': 'diana@amazonas.com'},
            {'name': 'Eduardo Manostijeras', 'phone': '655666777', 'email': 'edu@tijeras.com'},
            {'name': 'Fiona Gallagher', 'phone': '666777888', 'email': 'fiona@shameless.com'},
            {'name': 'Geralt de Rivia', 'phone': '677888999', 'email': 'geralt@kaermorhen.com'},
            {'name': 'Homer Simpson', 'phone': '688999000', 'email': 'homer@nuclear.com'},
            {'name': 'Isabel la Católica', 'phone': '611222333', 'email': 'isabel@castilla.com'},
            {'name': 'Jack Sparrow', 'phone': '622333444', 'email': 'jack@perlanegra.com'},
            {'name': 'Katniss Everdeen', 'phone': '633444555', 'email': 'katniss@distrito12.com'},
            {'name': 'Lara Croft', 'phone': '644555666', 'email': 'lara@tombraider.com'},
            {'name': 'Michael Scott', 'phone': '655666777', 'email': 'michael@dundermifflin.com'},
            {'name': 'Neo', 'phone': '666777888', 'email': 'neo@matrix.com'},
            {'name': 'Olivia Pope', 'phone': '677888999', 'email': 'olivia@scandal.com'},
            {'name': 'Peter Parker', 'phone': '688999000', 'email': 'peter@dailybugle.com'},
            {'name': 'Quentin Tarantino', 'phone': '699000111', 'email': 'quentin@hollywood.com'},
            {'name': 'Ragnar Lothbrok', 'phone': '600111222', 'email': 'ragnar@kattegat.com'},
            {'name': 'Sarah Connor', 'phone': '611222333', 'email': 'sarah@skynet.com'},
            {'name': 'Tony Stark', 'phone': '622333444', 'email': 'tony@starkindustries.com'},
        ]
        partners = []
        for c in clientes_data:
            p = Partner.search([('name', '=', c['name'])], limit=1)
            if not p:
                p = Partner.create({**c, 'x_is_workshop_customer': True, 'lang': 'es_ES'})
            partners.append(p)

        # 2. Crear Mecánicos (10 mecánicos)
        mecanicos_data = [
            {'name': 'Manolo "El Chispas"', 'x_hourly_cost': 22.0},
            {'name': 'Paco "Tuercas"', 'x_hourly_cost': 25.0},
            {'name': 'Luisa "Frenos"', 'x_hourly_cost': 24.0},
            {'name': 'Rafa "Motor"', 'x_hourly_cost': 28.0},
            {'name': 'Carmen "Bujías"', 'x_hourly_cost': 23.0},
            {'name': 'Pepe "Chapa"', 'x_hourly_cost': 20.0},
            {'name': 'Laura "Ruedas"', 'x_hourly_cost': 21.0},
            {'name': 'Sonia "Diagnóstico"', 'x_hourly_cost': 30.0},
            {'name': 'Toni "Filtros"', 'x_hourly_cost': 22.5},
            {'name': 'Eva "Eléctrica"', 'x_hourly_cost': 27.0},
        ]
        mechanics = []
        for m in mecanicos_data:
            emp = Employee.search([('name', '=', m['name'])], limit=1)
            if not emp:
                emp = Employee.create({**m, 'x_is_mechanic': True})
            mechanics.append(emp)

        # 3. Crear Marcas y Modelos ampliados
        marcas_modelos = {
            'SEAT': ['Ibiza', 'Leon', 'Arona', 'Ateca'],
            'RENAULT': ['Clio', 'Megane', 'Captur', 'Koleos'],
            'TOYOTA': ['Corolla', 'Yaris', 'RAV4', 'C-HR'],
            'FORD': ['Focus', 'Fiesta', 'Mustang', 'Kuga'],
            'VOLKSWAGEN': ['Golf', 'Polo', 'Tiguan', 'Passat'],
            'BMW': ['Serie 1', 'Serie 3', 'X3', 'X5'],
            'MERCEDES': ['Clase A', 'Clase C', 'GLA', 'GLC'],
            'AUDI': ['A3', 'A4', 'Q3', 'Q5'],
            'PEUGEOT': ['208', '308', '2008', '3008'],
            'KIA': ['Rio', 'Ceed', 'Sportage', 'Stonic'],
        }
        models_list = []
        for marca, modelos in marcas_modelos.items():
            b = Brand.search([('name', '=', marca)], limit=1)
            if not b:
                b = Brand.create({'name': marca})
            for mod in modelos:
                m = Model.search([('name', '=', mod), ('x_brand_id', '=', b.id)], limit=1)
                if not m:
                    m = Model.create({'name': mod, 'x_brand_id': b.id})
                models_list.append(m)

        # 4. Crear Vehículos (30 vehículos)
        import random
        import base64
        import requests
        
        vehiculos_data = [
            ('4321-KFC', 2018), ('1111-AAA', 2010), ('2222-BBB', 2015),
            ('3333-CCC', 2020), ('4444-DDD', 2012), ('5555-EEE', 2019),
            ('6666-FFF', 2021), ('7777-GGG', 2016), ('8888-HHH', 2017),
            ('9999-JJJ', 2014), ('0000-KKK', 2022), ('1234-LLL', 2011),
            ('5678-MMM', 2023), ('9012-NNN', 2013), ('3456-PPP', 2018),
            ('7890-QQQ', 2015), ('2345-RRR', 2019), ('6789-SSS', 2020),
            ('0123-TTT', 2021), ('4567-VVV', 2016), ('8901-WWW', 2017),
            ('2345-XXX', 2014), ('6789-YYY', 2022), ('0123-ZZZ', 2011),
            ('9876-BCF', 2023), ('5432-DGH', 2010), ('1098-JKL', 2018),
            ('7654-MNP', 2015), ('3210-QRS', 2019), ('6543-TVW', 2020),
        ]
        vehicles = []
        for i, (plate, year) in enumerate(vehiculos_data):
            v = Vehicle.search([('x_license_plate', '=', plate)], limit=1)
            if not v:
                partner = partners[i % len(partners)]
                model = random.choice(models_list)
                
                # Intentar descargar una imagen aleatoria de la marca específica
                image_base64 = False
                try:
                    # Buscamos por la marca para que la foto tenga sentido con el coche
                    marca_tag = model.x_brand_id.name.lower()
                    url = f"https://loremflickr.com/320/240/{marca_tag},car?lock={i+10}"
                    response = requests.get(url, timeout=5)
                    if response.status_code == 200:
                        image_base64 = base64.b64encode(response.content)
                except Exception:
                    pass
                
                v = Vehicle.create({
                    'x_license_plate': plate,
                    'x_brand_id': model.x_brand_id.id,
                    'x_model_id': model.id,
                    'x_owner_id': partner.id,
                    'x_year': str(year),
                    'x_mileage': random.randint(30000, 250000),
                    'x_fuel_type': random.choice(['diesel', 'gasoline', 'hybrid', 'electric']),
                    'image_1920': image_base64,
                })
            vehicles.append(v)

        # 5. Crear Citas, Reparaciones y añadir registros al Historial del Vehículo (50 registros)
        from datetime import datetime, timedelta
        hoy = fields.Date.context_today(self)
        
        estados_rep = ['draft', 'diagnosis', 'waiting_parts', 'in_progress', 'done', 'delivered']
        categorias = ['motor', 'luces', 'ruedas', 'recambios', 'chapa', 'general']
        servicios = ['revision', 'repair', 'maintenance', 'diagnostic']
        
        History = self.env['workshop.vehicle.history'] if 'workshop.vehicle.history' in self.env else None

        for i in range(50):
            vehiculo = random.choice(vehicles)
            mecanico = random.choice(mechanics)
            categoria = random.choice(categorias)
            estado = random.choice(estados_rep)
            
            # Crear cita
            dias_offset = random.randint(-90, 30) # desde hace 3 meses hasta 1 mes futuro
            fecha_cita = datetime.now() + timedelta(days=dias_offset)
            estado_cita = 'done' if dias_offset < 0 else random.choice(['new', 'confirmed'])
            
            cita = Appointment.create({
                'x_partner_id': vehiculo.x_owner_id.id,
                'x_vehicle_id': vehiculo.id,
                'x_date_appointment': fecha_cita,
                'x_service_type': random.choice(servicios),
                'state': estado_cita,
                'x_notes': f'Cita de prueba masiva. Categoria asignada: {categoria}'
            })
            
            # Crear reparación asociada si corresponde
            if estado_cita == 'done' or dias_offset <= 0:
                rep = Repair.create({
                    'x_partner_id': vehiculo.x_owner_id.id,
                    'x_vehicle_id': vehiculo.id,
                    'x_appointment_id': cita.id,
                    'x_mechanic_id': mecanico.id,
                    'x_entry_date': fecha_cita.date(),
                    'x_category': categoria,
                    'state': estado if dias_offset > -10 else 'delivered', # Si es antigua, está entregada
                    'x_note': f'Trabajos realizados en {categoria} para {vehiculo.x_license_plate}',
                    'x_mileage_in': vehiculo.x_mileage - abs(dias_offset)*10, # simular que antes tenía menos km
                })
                cita.x_repair_id = rep.id

                # Crear línea y factura si está terminada
                if rep.state in ['done', 'delivered']:
                    self.env['workshop.repair.line'].create({
                        'x_repair_id': rep.id,
                        'x_line_type': 'labor',
                        'description': f'Mano de obra especializada en {categoria}',
                        'x_quantity': random.randint(1, 8),
                        'x_price_unit': mecanico.x_hourly_cost,
                    })
                    # Si es chapa o motor, añadir recambios
                    if categoria in ['chapa', 'motor', 'recambios', 'ruedas']:
                        self.env['workshop.repair.line'].create({
                            'x_repair_id': rep.id,
                            'x_line_type': 'part',
                            'description': f'Kit de recambio para {categoria}',
                            'x_quantity': random.randint(1, 4),
                            'x_price_unit': random.uniform(50.0, 300.0),
                        })

                    invoice_vals = {
                        'move_type': 'out_invoice',
                        'partner_id': rep.x_partner_id.id,
                        'invoice_date': rep.x_entry_date,
                    }
                    invoice = self.env['account.move'].create(invoice_vals)
                    rep.x_invoice_id = invoice.id

                # Crear entrada en el historial (si el modelo existe)
                if History:
                    History.create({
                        'x_vehicle_id': vehiculo.id,
                        'x_repair_id': rep.id,
                        'x_event_type': 'repair' if categoria != 'revision' else 'maintenance',
                        'date': rep.x_entry_date,
                        'x_mileage': rep.x_mileage_in,
                        'description': rep.x_note,
                    })

        return True