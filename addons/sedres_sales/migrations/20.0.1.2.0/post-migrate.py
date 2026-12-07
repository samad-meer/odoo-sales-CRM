from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Databases from before the language option: Arabic added, English by default."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['res.lang']._sedres_setup_languages()
