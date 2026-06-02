# -*- coding: utf-8 -*-
from odoo import http, _
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal, pager as portal_pager


class WorkshopPortal(CustomerPortal):

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'repair_count' in counters:
            values['repair_count'] = request.env['workshop.repair'].search_count(
                [('x_partner_id', '=', request.env.user.partner_id.id)]
            )
        return values

    @http.route(['/my/repairs', '/my/repairs/page/<int:page>'], type='http', auth='user', website=True)
    def portal_my_repairs(self, page=1, **kw):
        partner = request.env.user.partner_id
        domain = [('x_partner_id', '=', partner.id)]

        repair_count = request.env['workshop.repair'].search_count(domain)
        pager = portal_pager(
            url='/my/repairs',
            total=repair_count,
            page=page,
            step=10,
        )
        repairs = request.env['workshop.repair'].search(
            domain,
            order='x_entry_date desc, id desc',
            limit=10,
            offset=pager['offset'],
        )

        state_labels = dict(request.env['workshop.repair']._fields['state'].selection)

        return request.render('taller_management.portal_my_repairs', {
            'repairs': repairs,
            'pager': pager,
            'page_name': 'repairs',
            'state_labels': state_labels,
        })

    @http.route('/my/repairs/<int:repair_id>', type='http', auth='user', website=True)
    def portal_repair_detail(self, repair_id, **kw):
        partner = request.env.user.partner_id
        repair = request.env['workshop.repair'].search([
            ('id', '=', repair_id),
            ('x_partner_id', '=', partner.id),
        ], limit=1)

        if not repair:
            return request.not_found()

        return request.render('taller_management.portal_repair_detail', {
            'repair': repair,
            'page_name': 'repairs',
        })
