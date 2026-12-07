from lxml import etree
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_amount
from odoo.tools.safe_eval import safe_eval

# States in which the flow's buttons work. Confirming needs a quotation.
FLOW_ORDER_STATES = ('draft', 'sent', 'sale')
QUOTATION_STATES = ('draft', 'sent')


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    sale_flow_id = fields.Many2one(
        'sale.flow', string="Sales Flow", compute='_compute_sale_flow_id', store=True,
        readonly=False, copy=False, index='btree_not_null',
    )
    sale_flow_step_id = fields.Many2one(
        'sale.flow.step', string="Sales Step", compute='_compute_sale_flow_step_id', store=True,
        readonly=False, copy=False, tracking=True, index='btree_not_null', ondelete='restrict',
        domain="[('flow_id', '=', sale_flow_id)]",
    )
    sale_flow_next_user_id = fields.Many2one(
        'res.users', string="Waiting For", compute='_compute_sale_flow_next', store=True,
        index='btree_not_null', help="The person who does the next step.",
    )
    sale_flow_waiting_role_id = fields.Many2one(
        'sale.flow.role', string="Waiting For Role", compute='_compute_sale_flow_next', store=True,
        help="The role that does the next step.",
    )
    sale_flow_transition_ids = fields.Many2many(
        'sale.flow.transition', string="Your Buttons", compute='_compute_sale_flow_transition_ids',
        help="The flow's buttons the current user can use on this quotation now.",
    )
    sale_flow_step_instructions = fields.Text(related='sale_flow_step_id.instructions', string="Step Instructions")
    sale_flow_price_approval = fields.Boolean(related='sale_flow_id.price_approval')
    sale_flow_can_send = fields.Boolean(string="Can Be Emailed", compute='_compute_sale_flow_can_send')
    sale_flow_blocks_confirm = fields.Boolean(
        string="Confirmed by the Flow", compute='_compute_sale_flow_blocks_confirm',
        help="A button of the sales flow confirms the order: the usual Confirm button is hidden.",
    )
    sale_flow_needs_price_approval = fields.Boolean(
        string="Needs Price Approval", compute='_compute_sale_flow_needs_price_approval',
    )
    sale_flow_po_attachment_ids = fields.Many2many(
        'ir.attachment', 'sale_flow_order_po_attachment_rel', 'order_id', 'attachment_id',
        string="Customer PO", copy=False,
    )
    sale_flow_log_ids = fields.One2many('sale.flow.log', 'order_id', string="Step History")

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------

    @api.depends('team_id.sale_flow_id')
    def _compute_sale_flow_id(self):
        for order in self:
            if order.state in QUOTATION_STATES:
                order.sale_flow_id = order.team_id.sale_flow_id
            else:
                # A confirmed or cancelled order keeps the flow it went through.
                order.sale_flow_id = order.sale_flow_id

    @api.depends('sale_flow_id')
    def _compute_sale_flow_step_id(self):
        for order in self:
            flow = order.sale_flow_id
            if not flow:
                order.sale_flow_step_id = False
            elif order.sale_flow_step_id.flow_id != flow:
                order.sale_flow_step_id = flow._first_step()
            else:
                order.sale_flow_step_id = order.sale_flow_step_id

    @api.depends(
        'sale_flow_step_id', 'user_id', 'team_id.sale_flow_role_user_ids.user_id',
        'team_id.sale_flow_role_user_ids.role_id',
    )
    def _compute_sale_flow_next(self):
        for order in self:
            step = order.sale_flow_step_id
            role = step.role_id if step.responsible == 'role' and not step.is_final else self.env['sale.flow.role']
            order.sale_flow_waiting_role_id = role
            if not step or step.is_final or step.responsible == 'none':
                order.sale_flow_next_user_id = False
            elif step.responsible == 'salesperson':
                order.sale_flow_next_user_id = order.user_id
            else:
                order.sale_flow_next_user_id = role._sale_flow_user(order.team_id)

    @api.depends('sale_flow_step_id', 'user_id', 'state')
    @api.depends_context('uid')
    def _compute_sale_flow_transition_ids(self):
        for order in self:
            order.sale_flow_transition_ids = order._sale_flow_available_transitions().filtered(
                order._sale_flow_can_use
            )

    @api.depends('sale_flow_id', 'sale_flow_step_id')
    def _compute_sale_flow_can_send(self):
        for order in self:
            order.sale_flow_can_send = not order.sale_flow_id or order.sale_flow_step_id.allow_send

    @api.depends('sale_flow_id')
    def _compute_sale_flow_blocks_confirm(self):
        for order in self:
            order.sale_flow_blocks_confirm = bool(order._sale_flow_confirm_transitions())

    @api.depends('order_line.sale_flow_price_status')
    def _compute_sale_flow_needs_price_approval(self):
        for order in self:
            order.sale_flow_needs_price_approval = bool(order.order_line._sale_flow_needs_price_approval())

    # ------------------------------------------------------------------
    # The flow's buttons on the quotation form
    # ------------------------------------------------------------------

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Add a button per flow button after the hidden sale_flow_transition_ids field of
        the header. Each is visible when the current user can use it on the quotation."""
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type != 'form':
            return arch, view
        anchor = arch.find(".//header/field[@name='sale_flow_transition_ids']")
        if anchor is None:
            return arch, view
        transitions = self.env['sale.flow.transition'].sudo().search(
            [('flow_id.active', '=', True)], order='sequence, id',
        )
        for transition in reversed(transitions):
            anchor.addnext(etree.Element('button', {
                'name': 'action_sale_flow_transition',
                'type': 'object',
                'string': transition.name,
                'class': f"{'btn-primary' if transition.highlight else 'btn-secondary'} "
                         f"o_sale_flow_transition o_sale_flow_transition_{transition.id}",
                'context': f"{{'sale_flow_transition_id': {transition.id}}}",
                'invisible': f"{transition.id} not in sale_flow_transition_ids",
            }))
        return arch, view

    # ------------------------------------------------------------------
    # Who can use which button
    # ------------------------------------------------------------------

    def _sale_flow_matches_condition(self, transition):
        self.ensure_one()
        domain = safe_eval(transition.domain or '[]', transition._domain_eval_context())
        return not domain or bool(self.filtered_domain(domain))

    def _sale_flow_available_transitions(self):
        """The buttons of the quotation's current step, for anyone."""
        self.ensure_one()
        if not self.sale_flow_step_id or self.state not in FLOW_ORDER_STATES:
            return self.env['sale.flow.transition']
        return self.sale_flow_id.transition_ids.filtered(
            lambda t: self.sale_flow_step_id in t.from_step_ids
            and (t.action != 'confirm' or self.state in QUOTATION_STATES)
            and self._sale_flow_matches_condition(t)
        )

    def _sale_flow_can_use(self, transition):
        self.ensure_one()
        if self.env.su:  # scripts and automated actions
            return True
        user = self.env.user
        if transition.salesperson_allowed and self.user_id == user:
            return True
        return user._sale_flow_has_role(transition.role_ids)

    def _sale_flow_confirm_transitions(self):
        return self.sale_flow_id.transition_ids.filtered(lambda t: t.action == 'confirm')

    def _sale_flow_check_transition(self, transition):
        for order in self:
            if not order.sale_flow_id or transition.flow_id != order.sale_flow_id:
                raise UserError(_(
                    "%(button)s isn't a button of the sales flow of %(order)s.",
                    button=transition.name, order=order.name,
                ))
            if order.state not in FLOW_ORDER_STATES or (
                transition.action == 'confirm' and order.state not in QUOTATION_STATES
            ):
                raise UserError(_("%(order)s is already confirmed or cancelled.", order=order.name))
            if order.sale_flow_step_id not in transition.from_step_ids:
                raise UserError(_(
                    "%(order)s is at the %(current)s step. %(button)s is used at the %(steps)s step.",
                    order=order.name, button=transition.name,
                    current=order.sale_flow_step_id.name or _("no"),
                    steps=_(" or ").join(transition.from_step_ids.mapped('name')),
                ))
            if not order._sale_flow_matches_condition(transition):
                raise UserError(_(
                    "%(button)s can't be used on %(order)s: it doesn't match the button's condition.",
                    button=transition.name, order=order.name,
                ))
            if not order._sale_flow_can_use(transition):
                raise UserError(_(
                    "Only %(who)s can use %(button)s on %(order)s.",
                    who=transition._who_label(), button=transition.name, order=order.name,
                ))
            if transition.require_lines and not order.order_line.filtered(
                lambda line: line.product_id and not line.display_type
            ):
                raise UserError(_("Add the products to %(order)s first.", order=order.name))
            if transition.require_customer_reference and not order.client_order_ref:
                raise UserError(_(
                    "Enter the customer's PO number in Customer Reference on %(order)s first.",
                    order=order.name,
                ))
            if transition.require_po_attachment and not order.sale_flow_po_attachment_ids:
                raise UserError(_(
                    "Attach the customer's PO to %(order)s first (Sales Steps tab).", order=order.name,
                ))
            if transition.require_prices_approved:
                order._sale_flow_check_prices()

    def _sale_flow_check_prices(self):
        for order in self:
            lines = order.order_line._sale_flow_needs_price_approval()
            if lines:
                raise UserError(_(
                    "These prices on %(order)s aren't approved: %(products)s. Send the quotation "
                    "back to the step where prices are submitted for approval.",
                    order=order.name,
                    products=", ".join(lines.product_id.mapped('display_name')),
                ))

    # ------------------------------------------------------------------
    # Using a button
    # ------------------------------------------------------------------

    def action_sale_flow_transition(self):
        """Called by the flow's buttons, with sale_flow_transition_id in the context."""
        transition_id = self.env.context.get('sale_flow_transition_id')
        transition = self.env['sale.flow.transition'].browse(transition_id).exists()
        if not transition:
            raise UserError(_("This button no longer exists. Reload the page."))
        self._sale_flow_check_transition(transition)
        if transition.ask_reason:
            self.ensure_one()
            return {
                'type': 'ir.actions.act_window',
                'name': transition.name,
                'res_model': 'sale.flow.reason',
                'view_mode': 'form',
                'views': [(False, 'form')],
                'target': 'new',
                'context': {'default_order_id': self.id, 'default_transition_id': transition.id},
            }
        if transition.action == 'email':
            self.ensure_one()
            return self._sale_flow_email_action(transition)
        self._sale_flow_run_transition(transition)
        return True

    def _sale_flow_email_action(self, transition):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': transition.name,
            'res_model': 'mail.compose.message',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'new',
            'context': {
                'default_model': 'sale.order',
                'default_res_ids': self.ids,
                'default_composition_mode': 'comment',
                'default_template_id': transition.mail_template_id.id,
                'default_email_layout_xmlid': 'mail.mail_notification_layout_with_responsible_signature',
                'force_email': True,
                'sale_flow_email_transition_id': transition.id,
            },
        }

    def _sale_flow_run_transition(self, transition, reason=None):
        """Do what the button does, then move to its step (checks are done before)."""
        for order in self:
            target, note = transition.to_step_id, reason or ''
            if transition.price_approval_step_id and order.sale_flow_price_approval:
                lines = order.order_line._sale_flow_needs_price_approval()
                if lines:
                    target = transition.price_approval_step_id
                    note = Markup("<p>%s</p><ul>%s</ul>") % (
                        _("Prices to approve:"),
                        Markup().join(Markup("<li>%s</li>") % name for name in lines.product_id.mapped('display_name')),
                    )
            if transition.action == 'approve_prices':
                order._sale_flow_approve_prices()
            if reason:
                order.message_post(
                    body=Markup("<p><strong>%s</strong></p><p>%s</p>") % (transition.name, reason),
                    subtype_xmlid='mail.mt_note',
                )
            if transition.action == 'confirm':
                order.with_context(sale_flow_confirming=True).action_confirm()
            order._sale_flow_move(target, transition=transition, reason=reason, note=note)
        return True

    def _sale_flow_approve_prices(self):
        for order in self:
            approved = Markup()
            for line in order.order_line._sale_flow_needs_price_approval():
                net_price = line._sale_flow_net_price()
                line.write({'sale_flow_price_approved': True, 'sale_flow_approved_price': net_price})
                approved += Markup("<li>%s: %s</li>") % (
                    line.product_id.display_name, format_amount(self.env, net_price, order.currency_id),
                )
            if approved:
                order.message_post(
                    body=Markup("<p>%s</p><ul>%s</ul>") % (_("Prices approved:"), approved),
                    subtype_xmlid='mail.mt_note',
                )

    def _sale_flow_move(self, step, transition=None, reason=None, note=None, description=None):
        """Go to `step`: mark the current step's activity done, record the move and give
        the next person an activity."""
        self.activity_feedback(['sale_flow.mail_act_sale_flow_step'])
        logs = [{
            'order_id': order.id,
            'user_id': self.env.uid,
            'description': description or transition.name,
            'transition_id': transition.id if transition else False,
            'from_step_id': order.sale_flow_step_id.id,
            'to_step_id': step.id,
            'reason': reason or False,
        } for order in self]
        self.write({'sale_flow_step_id': step.id})
        self.env['sale.flow.log'].sudo().create(logs)
        self._sale_flow_plan_activity(note=note)

    def _sale_flow_plan_activity(self, note=None):
        for order in self:
            step, user = order.sale_flow_step_id, order.sale_flow_next_user_id
            if step and user and not step.is_final:
                order.activity_schedule(
                    'sale_flow.mail_act_sale_flow_step',
                    date_deadline=user._sale_flow_today(),
                    user_id=user.id,
                    summary=step.activity_summary or step.name,
                    note=note or '',
                )

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders.filtered('sale_flow_step_id')._sale_flow_plan_activity()
        orders._sale_flow_update_opportunity()
        return orders

    def write(self, vals):
        result = super().write(vals)
        if 'sale_flow_step_id' in vals or 'opportunity_id' in vals:
            self._sale_flow_update_opportunity()
        return result

    def _sale_flow_update_opportunity(self):
        """The opportunity follows its quotation: it moves to the stage of the quotation's step."""
        for order in self:
            stage, lead = order.sale_flow_step_id.lead_stage_id, order.opportunity_id.sudo()
            if stage and lead.active and lead.stage_id != stage:
                lead.stage_id = stage

    # ------------------------------------------------------------------
    # Sending and confirming
    # ------------------------------------------------------------------

    def _sale_flow_cc_partners(self):
        self.ensure_one()
        users = self.env['res.users']
        for role in self.sale_flow_id.cc_role_ids:
            users |= role._sale_flow_user(self.team_id)
        return users.partner_id

    def action_quotation_send(self):
        quotations = self.filtered(lambda o: o.sale_flow_id and o.state in QUOTATION_STATES)
        for order in quotations:
            if not order.sale_flow_step_id.allow_send:
                raise UserError(_(
                    "%(order)s can't be emailed to the customer at the %(step)s step.",
                    order=order.name, step=order.sale_flow_step_id.name,
                ))
        quotations._sale_flow_check_prices()
        action = super().action_quotation_send()
        if len(self) == 1 and quotations and isinstance(action, dict) \
                and action.get('res_model') == 'mail.compose.message':
            partners = self._sale_flow_cc_partners()
            if partners:
                action['context'] = dict(action.get('context') or {}, default_partner_cc_ids=partners.ids)
        return action

    def message_post(self, **kwargs):
        context = self.env.context
        sent = self.browse()
        if context.get('mark_so_as_sent'):
            sent = self.filtered(lambda o: o.sale_flow_step_id.send_step_id and o.state in QUOTATION_STATES)
        transition = self.env['sale.flow.transition']
        emailed = self.browse()
        if context.get('sale_flow_email_transition_id'):
            transition = transition.browse(context['sale_flow_email_transition_id']).exists()
            emailed = self.filtered(lambda o: o.sale_flow_step_id in transition.from_step_ids)
        message = super().message_post(**kwargs)
        # Without the keys, or posting again (activity done, reason) would come back here.
        no_loop = {'mark_so_as_sent': False, 'sale_flow_email_transition_id': False}
        for order in sent.with_context(**no_loop):
            order._sale_flow_move(order.sale_flow_step_id.send_step_id, description=_("Emailed to the customer"))
        if emailed:
            emailed = emailed.with_context(**no_loop)
            emailed._sale_flow_check_transition(transition)
            emailed._sale_flow_run_transition(transition)
        return message

    def _confirmation_error_message(self):
        error = super()._confirmation_error_message()
        context = self.env.context
        if error or context.get('sale_flow_confirming') or context.get('sale_flow_skip'):
            return error
        buttons = self._sale_flow_confirm_transitions()
        if buttons:
            return _(
                "%(order)s follows the %(flow)s sales flow: it is confirmed with %(buttons)s.",
                order=self.name, flow=self.sale_flow_id.name,
                buttons=_(" or ").join(buttons.mapped('name')),
            )
        return False
