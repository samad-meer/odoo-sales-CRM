from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        info = super().session_info()
        if self.env.user._is_internal():
            # The languages of the top bar's switch.
            info['language_switch'] = self.env['res.lang']._language_switch_choices()
        return info
