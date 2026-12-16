from odoo import models


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _store_init_global_fields(self, res):
        super()._store_init_global_fields(res)
        # The chatter's Translate, on each message, for the company's users when a
        # translation service is set up (Odoo's own setting turns it on otherwise).
        if self._is_internal() and self.env['mail.translator']._is_enabled():
            res.attr("hasMessageTranslationFeature", True)
