from odoo import api, models
from odoo.exceptions import UserError
from odoo.http import request


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model
    def switch_language(self, lang):
        """The top bar's language switch: the current user changes to the language
        `lang`. Returns the action that reloads the page in that language."""
        user = self.env.user
        if not lang or not self.env['res.lang']._lang_get(lang):
            raise UserError(self.env._(
                "This language isn't active. An administrator can activate it in Settings > Languages."
            ))
        user.lang = lang
        if request and request.session.uid == user.id:
            # The reloaded page picks its styles (right to left or not) from the
            # session's language: change it now, not one page later.
            request.session.context = dict(request.session.context, lang=lang)
        return {'type': 'ir.actions.client', 'tag': 'reload_context'}
