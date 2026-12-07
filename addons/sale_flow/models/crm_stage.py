from odoo import api, models

# The stage each step of the starting flow moves the quotation's opportunity to.
STEP_STAGES = {
    'sale_flow.step_codes': 'crm.stage_lead2',
    'sale_flow.step_pricing': 'crm.stage_lead2',
    'sale_flow.step_price_approval': 'crm.stage_lead2',
    'sale_flow.step_rep_check': 'crm.stage_lead2',
    'sale_flow.step_ready': 'crm.stage_lead2',
    'sale_flow.step_sent': 'crm.stage_lead3',
    'sale_flow.step_po_check': 'sale_flow.crm_stage_po_received',
    'sale_flow.step_po_clarify': 'sale_flow.crm_stage_po_received',
    'sale_flow.step_go': 'sale_flow.crm_stage_po_received',
    'sale_flow.step_so_approval': 'sale_flow.crm_stage_po_received',
    'sale_flow.step_approved': 'crm.stage_lead4',
}


class CrmStage(models.Model):
    _inherit = 'crm.stage'

    @api.model
    def _sale_flow_stage_names(self):
        """{standard CRM stage: its name in the starting flow}, in the context's language.
        PO Received is added by data/crm_stage_data.xml, and Won is kept."""
        _ = self.env._
        return {
            'crm.stage_lead1': _("New RFQ"),
            'crm.stage_lead2': _("Quotation in Preparation"),
            'crm.stage_lead3': _("Quotation Sent"),
        }

    @api.model
    def _sale_flow_name_stages(self, langs, rename=False):
        """Name the standard stages as the starting flow does, in `langs`. Without
        `rename`, only the stages that still have the flow's English name: stages an
        admin renamed are left alone."""
        english = self.with_context(lang='en_US')._sale_flow_stage_names()
        installed = dict(self.env['res.lang'].get_installed())
        # English is the source of the names: also when it isn't an active language.
        langs = [lang for lang in langs if lang == 'en_US' or lang in installed]
        for xmlid, name in english.items():
            stage = self.env.ref(xmlid, raise_if_not_found=False)
            if not stage or not (rename or stage.with_context(lang='en_US').name == name):
                continue
            stage.update_field_translations('name', {
                lang: self.with_context(lang=lang)._sale_flow_stage_names()[xmlid] for lang in langs
            })

    @api.model
    def _sale_flow_setup_stages(self):
        """The CRM pipeline of the starting flow: New RFQ, Quotation in Preparation,
        Quotation Sent, PO Received, Won; and the flow's steps move the opportunity
        through it. Run on install."""
        langs = ['en_US'] + [code for code, _name in self.env['res.lang'].get_installed() if code != 'en_US']
        self._sale_flow_name_stages(langs, rename=True)
        for step_xmlid, stage_xmlid in STEP_STAGES.items():
            step = self.env.ref(step_xmlid, raise_if_not_found=False)
            stage = self.env.ref(stage_xmlid, raise_if_not_found=False)
            if step and stage and not step.lead_stage_id:
                step.lead_stage_id = stage
