from odoo import api, models

# The opportunity stages follow the Sedres process. The standard stages are renamed
# (English, Arabic); PO Received is added (data/crm_stage_data.xml), and Won is kept.
STAGE_NAMES = {
    'crm.stage_lead1': ("New RFQ", "طلب عرض سعر جديد"),
    'crm.stage_lead2': ("Quotation in Preparation", "إعداد عرض السعر"),
    'crm.stage_lead3': ("Quotation Sent", "أُرسل عرض السعر"),
}
# The stage each step of the starting flow moves the quotation's opportunity to.
STEP_STAGES = {
    'sedres_sales.step_codes': 'crm.stage_lead2',
    'sedres_sales.step_pricing': 'crm.stage_lead2',
    'sedres_sales.step_price_approval': 'crm.stage_lead2',
    'sedres_sales.step_rep_check': 'crm.stage_lead2',
    'sedres_sales.step_ready': 'crm.stage_lead2',
    'sedres_sales.step_sent': 'crm.stage_lead3',
    'sedres_sales.step_po_check': 'sedres_sales.crm_stage_po_received',
    'sedres_sales.step_po_clarify': 'sedres_sales.crm_stage_po_received',
    'sedres_sales.step_go': 'sedres_sales.crm_stage_po_received',
    'sedres_sales.step_so_approval': 'sedres_sales.crm_stage_po_received',
    'sedres_sales.step_approved': 'crm.stage_lead4',
}


class CrmStage(models.Model):
    _inherit = 'crm.stage'

    @api.model
    def _sedres_setup_stages(self):
        """The CRM pipeline of the Sedres process: New RFQ, Quotation in Preparation,
        Quotation Sent, PO Received, Won; and the starting flow's steps move the
        opportunity through it. Run on install, and by the 20.0.1.3.0 migration."""
        ref = self.env.ref
        arabic_installed = 'ar_001' in dict(self.env['res.lang'].get_installed())
        for xmlid, (english, arabic) in STAGE_NAMES.items():
            stage = ref(xmlid, raise_if_not_found=False)
            if stage:
                names = {'en_US': english, 'ar_001': arabic} if arabic_installed else {'en_US': english}
                stage.update_field_translations('name', names)
        for step_xmlid, stage_xmlid in STEP_STAGES.items():
            step = ref(step_xmlid, raise_if_not_found=False)
            stage = ref(stage_xmlid, raise_if_not_found=False)
            if step and stage and not step.lead_stage_id:
                step.lead_stage_id = stage
