from odoo import api, models

ENGLISH, ARABIC = 'en_US', 'ar_001'


class ResLang(models.Model):
    _inherit = 'res.lang'

    @api.model
    def _sedres_setup_languages(self):
        """English by default, Arabic as the second language. Activates Arabic (which
        loads its translations for the installed modules) and makes English the language
        of new contacts and users, unless an admin chose another default."""
        arabic = self.with_context(active_test=False).search([('code', '=', ARABIC)])
        if arabic and not arabic.active:
            arabic.action_unarchive()
        if self.env['ir.default']._get('res.partner', 'lang') is None:
            self.env['ir.default'].set('res.partner', 'lang', ENGLISH)
