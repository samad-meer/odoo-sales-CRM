from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.safe_eval import safe_eval


class SedresFlow(models.Model):
    """A sales flow: the steps a quotation goes through, and the buttons that move it
    from one step to another. Each sales team chooses its flow."""
    _name = 'sedres.flow'
    _description = "Sales Flow"
    _order = 'name, id'
    # The quotation form shows the buttons of active flows.
    _clear_cache_name = 'templates'
    _clear_cache_on_fields = ('active',)

    name = fields.Char(required=True, translate=True)
    active = fields.Boolean(default=True)
    step_ids = fields.One2many('sedres.flow.step', 'flow_id', string="Steps", copy=True)
    transition_ids = fields.One2many('sedres.flow.transition', 'flow_id', string="Buttons", copy=False)
    team_ids = fields.One2many('crm.team', 'sedres_flow_id', string="Sales Teams")
    price_approval = fields.Boolean(
        string="Price Approval", default=True,
        help="Check the quotation prices against the price list. Prices that differ need a "
             "button that approves prices before the quotation is sent or confirmed.",
    )
    approve_unlisted = fields.Boolean(
        string="Approve Products Not in the Price List", default=True,
        help="Prices of products with no rule in the price list need approval too.",
    )
    cc_role_ids = fields.Many2many(
        'sedres.role', 'sedres_flow_cc_role_rel', 'flow_id', 'role_id',
        string="Copy When Sending",
        help="When the quotation is emailed to the customer, the team's people with these "
             "roles get a copy.",
    )

    def _first_step(self):
        self.ensure_one()
        return self.step_ids.sorted(lambda step: (step.sequence, step.id))[:1]



class SedresFlowStep(models.Model):
    _name = 'sedres.flow.step'
    _description = "Sales Flow Step"
    _order = 'flow_id, sequence, id'

    flow_id = fields.Many2one('sedres.flow', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    responsible = fields.Selection(
        [
            ('salesperson', "The quotation's salesperson"),
            ('role', "A role"),
            ('none', "Nobody (waiting for the customer)"),
        ],
        string="Done By", required=True, default='role',
        help="Who gets the activity at this step and appears in Waiting For.",
    )
    role_id = fields.Many2one(
        'sedres.role', string="Role", ondelete='restrict',
        help="The team's person for this role (Sales Teams > Sales Flow) gets the activity.",
    )
    activity_summary = fields.Char(
        string="Activity", translate=True,
        help="What the person is asked to do, e.g. 'Prepare the quotation'.",
    )
    instructions = fields.Text(translate=True, help="Shown on the quotation at this step.")
    allow_send = fields.Boolean(
        string="Can Be Emailed", help="The quotation can be emailed to the customer at this step.",
    )
    send_step_id = fields.Many2one(
        'sedres.flow.step', string="After Emailing, Go To", ondelete='set null',
        domain="[('flow_id', '=', flow_id), ('id', '!=', id)]",
        help="When the quotation is emailed to the customer at this step, it moves to this step.",
    )
    fold = fields.Boolean(
        string="Folded", help="Shown in the step bar only when the quotation is at this step.",
    )
    is_final = fields.Boolean(string="Final Step", help="The flow ends here: no activity.")
    lead_stage_id = fields.Many2one(
        'crm.stage', string="Opportunity Stage", ondelete='set null',
        help="When a quotation reaches this step, its opportunity (CRM) moves to this stage.",
    )
    process = fields.Selection(
        [('rfq', "RFQ"), ('po', "Purchase Order")], string="Process",
        help="Where quotations at this step show on the Sales Dashboard: RFQ Status or PO Pipeline.",
    )
    is_approval = fields.Boolean(
        string="Approval",
        help="Quotations at this step wait for an approval: they show under Pending Approvals "
             "on the Sales Dashboard.",
    )

    @api.constrains('flow_id', 'responsible', 'role_id')
    def _check_role(self):
        for step in self:
            if step.responsible == 'role' and not step.role_id:
                raise ValidationError(_("Choose the role that does the step %(step)s.", step=step.name))

    @api.constrains('send_step_id', 'flow_id')
    def _check_send_step(self):
        for step in self:
            if step.send_step_id and step.send_step_id.flow_id != step.flow_id:
                raise ValidationError(_("%(step)s: After Emailing must be a step of the same flow.", step=step.name))


class SedresFlowTransition(models.Model):
    """A button on the quotation that moves it from some steps to another step."""
    _name = 'sedres.flow.transition'
    _description = "Sales Flow Button"
    _order = 'flow_id, sequence, id'
    # The quotation form is built with the buttons.
    _clear_cache_name = 'templates'

    flow_id = fields.Many2one('sedres.flow', required=True, ondelete='cascade', index=True)
    name = fields.Char(string="Button", required=True, translate=True)
    sequence = fields.Integer(default=10)
    from_step_ids = fields.Many2many(
        'sedres.flow.step', 'sedres_flow_transition_from_rel', 'transition_id', 'step_id',
        string="Shown At", required=True, domain="[('flow_id', '=', flow_id)]",
    )
    to_step_id = fields.Many2one(
        'sedres.flow.step', string="Goes To", required=True, ondelete='cascade',
        domain="[('flow_id', '=', flow_id)]",
    )
    price_approval_step_id = fields.Many2one(
        'sedres.flow.step', string="If Prices Need Approval, Go To", ondelete='set null',
        domain="[('flow_id', '=', flow_id)]",
        help="When some prices aren't in the price list or differ from it, the quotation goes "
             "to this step instead.",
    )
    salesperson_allowed = fields.Boolean(
        string="The Quotation's Salesperson", help="The quotation's salesperson can use this button.",
    )
    role_ids = fields.Many2many(
        'sedres.role', 'sedres_flow_transition_role_rel', 'transition_id', 'role_id',
        string="Roles", help="People with any of these roles can use this button.",
    )
    action = fields.Selection(
        [
            ('none', "Move to the next step"),
            ('approve_prices', "Approve the prices, then move"),
            ('confirm', "Confirm the order, then move"),
            ('email', "Email the customer, then move"),
        ],
        string="Does", required=True, default='none',
    )
    mail_template_id = fields.Many2one(
        'mail.template', string="Email Template", domain=[('model', '=', 'sale.order')],
        ondelete='restrict',
    )
    ask_reason = fields.Boolean(string="Ask for a Reason", help="The reason is posted on the quotation.")
    highlight = fields.Boolean(string="Main Button", default=True, help="Shown as a primary button.")
    require_lines = fields.Boolean(string="Needs Products")
    require_prices_approved = fields.Boolean(string="Needs Approved Prices")
    require_customer_reference = fields.Boolean(string="Needs the Customer's PO Number")
    require_po_attachment = fields.Boolean(string="Needs the Customer's PO Document")
    domain = fields.Char(
        string="Only When", default='[]',
        help="The button is shown only for quotations matching this filter.",
    )

    @api.constrains('flow_id', 'from_step_ids', 'to_step_id', 'price_approval_step_id')
    def _check_steps(self):
        for transition in self:
            steps = transition.from_step_ids | transition.to_step_id | transition.price_approval_step_id
            if steps.flow_id != transition.flow_id:
                raise ValidationError(_(
                    "The button %(button)s can only use steps of its own flow.", button=transition.name,
                ))

    @api.constrains('flow_id', 'salesperson_allowed', 'role_ids')  # flow_id: also checked at creation
    def _check_who(self):
        for transition in self:
            if not transition.salesperson_allowed and not transition.role_ids:
                raise ValidationError(_(
                    "Choose who can use the button %(button)s: the salesperson or some roles.",
                    button=transition.name,
                ))

    @api.constrains('action', 'mail_template_id', 'ask_reason')
    def _check_action(self):
        for transition in self:
            if transition.action == 'email' and not transition.mail_template_id:
                raise ValidationError(_("Choose the email template of the button %(button)s.", button=transition.name))
            if transition.action == 'email' and transition.ask_reason:
                raise ValidationError(_(
                    "The button %(button)s emails the customer: the email says why, so it doesn't ask for a reason.",
                    button=transition.name,
                ))

    @api.constrains('domain')
    def _check_domain(self):
        for transition in self:
            try:
                domain = safe_eval(transition.domain or '[]', transition._domain_eval_context())
                self.env['sale.order'].search_count(domain, limit=1)
            except Exception as error:  # noqa: BLE001
                raise ValidationError(_(
                    "The Only When filter of %(button)s is invalid: %(error)s", button=transition.name, error=error,
                )) from error

    def _domain_eval_context(self):
        return {'uid': self.env.uid, 'user': self.env.user}

    def _who_label(self):
        self.ensure_one()
        who = []
        if self.salesperson_allowed:
            who.append(_("the quotation's salesperson"))
        who += self.role_ids.mapped('name')
        return _(" or ").join(who)
