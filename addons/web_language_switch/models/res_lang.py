from odoo import api, models


class ResLang(models.Model):
    _inherit = 'res.lang'

    @api.model
    def _language_switch_set_default(self):
        """New contacts and users get the company's language, unless an admin chose
        another default. Without it they get the language of the user who creates
        them, which changes with every click on the switch."""
        IrDefault = self.env['ir.default']
        if IrDefault._get('res.partner', 'lang') is None:
            IrDefault.set('res.partner', 'lang', self.env.ref('base.main_company').partner_id.lang or 'en_US')

    @api.model
    def _language_switch_choices(self):
        """[(code, label)] of the active languages, each named in its own language:
        "Arabic / العربية" is shown as "العربية". The region is left out when it isn't
        needed to tell two languages apart: "English (US)" is shown as "English"."""
        languages = self.get_installed()
        labels = [name.split(' / ')[-1].strip() for _code, name in languages]
        short = [label.split(' (')[0].strip() for label in labels]
        return [
            (code, short[index] if short.count(short[index]) == 1 else labels[index])
            for index, (code, _name) in enumerate(languages)
        ]
