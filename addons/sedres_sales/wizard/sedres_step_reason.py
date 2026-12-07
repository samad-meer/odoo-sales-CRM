from odoo import fields, models
from odoo.tools.misc import clean_context


class SedresStepReason(models.TransientModel):
    """Asks why, for the flow's buttons that send a quotation back or revise it."""
    _name = 'sedres.step.reason'
    _description = "Sales Step Reason"

    order_id = fields.Many2one('sale.order', required=True, ondelete='cascade')
    transition_id = fields.Many2one('sedres.flow.transition', required=True, ondelete='cascade')
    reason = fields.Text(required=True)

    def action_confirm_reason(self):
        self.ensure_one()
        # Without the wizard's default_* keys, which would apply to records created later.
        order = self.order_id.with_context(clean_context(self.env.context))
        order._sedres_check_transition(self.transition_id)
        order._sedres_run_transition(self.transition_id, reason=self.reason)
        return {'type': 'ir.actions.act_window_close'}
