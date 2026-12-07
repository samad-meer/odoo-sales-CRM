from odoo import models


class IrModuleModule(models.Model):
    _inherit = 'ir.module.module'

    def _load_module_terms(self, modules, langs, overwrite=False):
        result = super()._load_module_terms(modules, langs, overwrite=overwrite)
        if 'crm' in modules:
            # CRM's translations of its stages were loaded: the stages the starting
            # flow renamed get their names back in these languages.
            self.env['crm.stage']._sale_flow_name_stages(langs)
        return result
