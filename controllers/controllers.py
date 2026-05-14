# -*- coding: utf-8 -*-
# from odoo import http


# class TallerManagement(http.Controller):
#     @http.route('/taller_management/taller_management', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/taller_management/taller_management/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('taller_management.listing', {
#             'root': '/taller_management/taller_management',
#             'objects': http.request.env['taller_management.taller_management'].search([]),
#         })

#     @http.route('/taller_management/taller_management/objects/<model("taller_management.taller_management"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('taller_management.object', {
#             'object': obj
#         })

