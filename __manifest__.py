# -*- coding: utf-8 -*-
{
    'name': "Gestión de Taller Mecánico",

    'summary': "Módulo integral para la gestión de un taller: vehículos, citas, reparaciones e historial.",

    'description': """
        Módulo de gestión de taller mecánico desarrollado como TFG.
        Incluye:
        - Registro de vehículos y propietarios
        - Gestión de citas
        - Órdenes de reparación con líneas de trabajo y recambios
        - Historial de intervenciones
        - Catálogo de marcas y modelos cargado desde API
    """,

    'author': "Daniel Zapatero",
    'website': "https://github.com/danielzapatero23/taller_management",
    'category': 'Services/Field Service',
    'version': '17.0.1.0.1',
    'license': 'LGPL-3',

    'depends': ['base', 'hr', 'product', 'account', 'mail', 'hr_attendance', 'portal'],

    'external_dependencies': {
        'python': ['requests', 'pillow'],
    },

    'data': [
        'security/ir.model.access.csv',
        'security/ir_rules.xml',
        'data/ir_sequence_data.xml',
        'data/mail_template_appointment.xml',
        'data/ir_cron_data.xml',
        'report/report_repair.xml',
        'report/report_presupuesto.xml',
        'report/report_factura.xml',
        'report/report_vehicle.xml',
        'views/portal_templates.xml',
        'views/workshop_appointment_views.xml',
        'views/workshop_vehicle_views.xml',
        'views/workshop_brand_views.xml',
        'views/workshop_repair_views.xml',
        'views/workshop_dashboard_views.xml',
        'views/workshop_repair_line_views.xml',
        'views/wizard_appointment_views.xml',
        'views/wizard_vehicle_views.xml',
        'views/wizard_taller_access_views.xml',
        'views/hr_attendance_overrides.xml',
        'views/hr_employee_overrides.xml',
        'views/wizard_history_views.xml',
        'views/workshop_vehicle_history_views.xml',
        'views/res_partner_views.xml',
        'views/menus.xml',
    ],
    'demo': [
        'data/demo_data.xml',
    ],
}
