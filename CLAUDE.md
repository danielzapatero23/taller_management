# taller_management — Odoo 17

## Skills
Read before any task:
- ~/.claude/skills/odoo17.md
- ~/.claude/skills/concise.md

## Current state
- Módulo completo, funcional y listo para GitHub/producción
- Todos los fallos de auditoría corregidos (sesión 2026-06-17)
- README.md creado
- Pendiente: subir a GitHub, tests automatizados, generar i18n/es.pot

## Cambios aplicados en auditoría de producción (2026-06-17)
- external_dependencies (requests, pillow) y website en manifest; eliminado `purchase` de depends
- t-esc → t-out en report_vehicle.xml
- IVA dinámico: campos x_tax_rate, x_tax_amount, x_total_with_tax en workshop.repair (default 21%)
- Reports presupuesto y factura usan los nuevos campos en lugar de 0.21 hardcodeado
- security/ir_rules.xml creado: record rules portal (cada usuario solo ve sus registros)
- ondelete en todos los Many2one críticos (restrict/set null según caso)
- _cron_close_expired protegido con try/except
- action_create_purchase_order comentado → eliminado
- logging añadido a nivel módulo en workshop_repair.py; eliminado import local del método demo
- except silentes → loguean correctamente
- Emails y teléfonos demo ficticios (@example.com, 6000000xx)

## Models
- workshop.vehicle, workshop.repair, workshop.repair.line
- workshop.appointment, workshop.vehicle.history
- workshop.brand, workshop.model

## Environment
- Odoo: localhost:8070
- DB: odoo17-db
- Addons: /mnt/extra-addons/taller_management
- Restart: docker restart <container>

## Auto-update rule
After every session update this file: current state, decisions, bugs fixed, next steps.
