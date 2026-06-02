import html
import logging

_logger = logging.getLogger(__name__)

WORKSHOP_MODELS = (
    'workshop.repair',
    'workshop.appointment',
    'workshop.vehicle',
    'workshop.vehicle.history',
)


def migrate(cr, installed_version):
    """Corrige mensajes del chatter que se guardaron con HTML escapado (&lt;b&gt;
    en vez de <b>) por haber sido creados sin Markup en versiones anteriores."""

    placeholders = ','.join(['%s'] * len(WORKSHOP_MODELS))
    cr.execute(
        f"""
        SELECT id, body
        FROM mail_message
        WHERE model IN ({placeholders})
          AND (body LIKE '%%&lt;%%' OR body LIKE '%%&gt;%%')
        """,
        WORKSHOP_MODELS,
    )
    rows = cr.fetchall()

    fixed = 0
    for msg_id, body in rows:
        fixed_body = html.unescape(body)
        if fixed_body != body:
            cr.execute(
                "UPDATE mail_message SET body = %s WHERE id = %s",
                (fixed_body, msg_id),
            )
            fixed += 1

    _logger.info(
        "taller_management migrate: %d mensajes del chatter corregidos.", fixed
    )
