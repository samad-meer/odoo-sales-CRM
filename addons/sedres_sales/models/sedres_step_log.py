from odoo import fields, models


class SedresSaleStepLog(models.Model):
    """Who moved a quotation from one step to another, and when."""
    _name = 'sedres.sale.step.log'
    _description = "Sales Step History"
    _order = 'date desc, id desc'

    order_id = fields.Many2one('sale.order', required=True, ondelete='cascade', index=True)
    date = fields.Datetime(required=True, default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', string="By", ondelete='set null')
    description = fields.Char(string="Done", required=True)
    transition_id = fields.Many2one('sedres.flow.transition', string="Button", ondelete='set null')
    from_step_id = fields.Many2one('sedres.flow.step', string="From", ondelete='set null')
    to_step_id = fields.Many2one('sedres.flow.step', string="To", ondelete='set null')
    reason = fields.Text()
