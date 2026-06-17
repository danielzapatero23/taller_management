# taller_management — Odoo 17

Módulo de gestión integral para talleres mecánicos desarrollado con Odoo 17 Community.

## Características

- **Vehículos**: ficha completa con marca, modelo, VIN, propietario, kilometraje, foto automática desde Wikimedia
- **Citas**: agenda con control de solapamiento por mecánico, recordatorios automáticos por email
- **Órdenes de reparación**: flujo completo (borrador → diagnóstico → presupuesto → reparación → entrega), con aviso de stock
- **Presupuestos y facturas**: PDF generado automáticamente, IVA configurable por orden
- **Historial de vehículo**: registro de todas las intervenciones con kilometraje
- **Portal cliente**: acceso restringido para que el cliente consulte sus propias reparaciones y citas
- **Catálogo de marcas/modelos**: carga automática desde API pública

## Requisitos

- Odoo 17 Community
- Python: `requests`, `Pillow`
- Módulos Odoo: `base`, `hr`, `product`, `account`, `mail`, `hr_attendance`, `portal`

## Instalación

```bash
pip install requests Pillow
```

1. Copiar la carpeta `taller_management` en el directorio de addons de Odoo.
2. Reiniciar el servidor Odoo.
3. Activar el modo desarrollador en Ajustes.
4. Ir a **Aplicaciones**, buscar "Gestión de Taller" e instalar.

## Configuración

- La primera vez, ir a **Taller > Marcas** y usar el botón "Cargar modelos desde API".
- El IVA es configurable por orden de reparación (por defecto 21%).
- Los mecánicos se configuran en **Empleados**, marcando el campo "Es mecánico".

## Entorno de desarrollo

- Odoo: `localhost:8070`
- Base de datos: `odoo17-db`
- Addons: `/mnt/extra-addons`

```bash
# Reiniciar el contenedor Docker
docker restart <nombre-contenedor>

# Actualizar el módulo
docker exec <contenedor> odoo -d odoo17-db -u taller_management --stop-after-init
```

## Licencia

LGPL-3 — ver [LICENSE](https://www.gnu.org/licenses/lgpl-3.0.html)

## Autor

Daniel Zapatero — TFG DAM
