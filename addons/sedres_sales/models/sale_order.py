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

    sedres_flow_id = fields.Many2one(
        'sedres.flow', string="Sales Flow", compute='_compute_sedres_flow_id', store=True,
        readonly=False, copy=False, index='btree_not_null',
    )
    sedres_step_id = fields.Many2one(
        'sedres.flow.step', string="Sales Step", compute='_compute_sedres_step_id', store=True,
        readonly=False, copy=False, tracking=True, index='btree_not_null', ondelete='restrict',
        domain="[('flow_id', '=', sedres_flow_id)]",
    )
    sedres_next_user_id = fields.Many2one(
        'res.users', string="Waiting For", compute='_compute_sedres_next', store=True,
        index='btree_not_null', help="The person who does the next step.",
    )
    sedres_waiting_role_id = fields.Many2one(
        'sedres.role', string="Waiting For Role", compute='_compute_sedres_next', store=True,
        help="The role that does the next step.",
    )
    sedres_transition_ids = fields.Many2many(
        'sedres.flow.transition', string="Your Buttons", compute='_compute_sedres_transition_ids',
        help="The flow's buttons the current user can use on this quotation now.",
    )
    sedres_step_instructions = fields.Text(related='sedres_step_id.instructions')
    sedres_price_approval = fields.Boolean(related='sedres_flow_id.price_approval')
    sedres_can_send = fields.Boolean(compute='_compute_sedres_can_send')
    sedres_blocks_confirm = fields.Boolean(compute='_compute_sedres_blocks_confirm')
    sedres_needs_price_approval = fields.Boolean(compute='_compute_sedres_needs_price_approval')
    sedres_po_attachment_ids = fields.Many2many(
        'ir.attachment', 'sedres_sale_order_po_attachment_rel', 'order_id', 'attachment_id',
        string="Customer PO", copy=False,
    )
    sedres_log_ids = fields.One2many('sedres.sale.step.log', 'order_id', string="Step History")

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------

    @api.depends('team_id.sedres_flow_id')
    def _compute_sedres_flow_id(self):
        for order in self:
            if order.state in QUOTATION_STATES:
                order.sedres_flow_id = order.team_id.sedres_flow_id
            else:
                # A confirmed or cancelled order keeps the flow it went through.
                order.sedres_flow_id = order.sedres_flow_id

    @api.depends('sedres_flow_id')
    def _compute_sedres_step_id(self):
        for order in self:
            flow = order.sedres_flow_id
            if not flow:
                order.sedres_step_id = False
            elif order.sedres_step_id.flow_id != flow:
                order.sedres_step_id = flow._first_step()
            else:
                order.sedres_step_id = order.sedres_step_id

    @api.depends(
        'sedres_step_id', 'user_id', 'team_id.sedres_role_user_ids.user_id',
        'team_id.sedres_role_user_ids.role_id',
    )
    def _compute_sedres_next(self):
        for order in self:
            step = order.sedres_step_id
            role = step.role_id if step.responsible == 'role' and not step.is_final else self.env['sedres.role']
            order.sedres_waiting_role_id = role
            if not step or step.is_final or step.responsible == 'none':
                order.sedres_next_user_id = False
            elif step.responsible == 'salesperson':
                order.sedres_next_user_id = order.user_id
            else:
                order.sedres_next_user_id = role._sedres_user(order.team_id)

    @api.depends('sedres_step_id', 'user_id', 'state')
    @api.depends_context('uid')
    def _compute_sedres_transition_ids(self):
        for order in self:
            order.sedres_transition_ids = order._sedres_available_transitions().filtered(
                order._sedres_can_use
            )

    @api.depends('sedres_flow_id', 'sedres_step_id')
    def _compute_sedres_can_send(self):
        for order in self:
            order.sedres_can_send = not order.sedres_flow_id or order.sedres_step_id.allow_send

    @api.depends('sedres_flow_id')
    def _compute_sedres_blocks_confirm(self):
        for order in self:
            order.sedres_blocks_confirm = bool(order._sedres_confirm_transitions())

    @api.depends('order_line.sedres_price_status')
    def _compute_sedres_needs_price_approval(self):
        for order in self:
            order.sedres_needs_price_approval = bool(order.order_line._sedres_needs_price_approval())

    # ------------------------------------------------------------------
    # The flow's buttons on the quotation form
    # ------------------------------------------------------------------

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Add a button per flow button after the hidden sedres_transition_ids field of
        the header. Each is visible when the current user can use it on the quotation."""
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type != 'form':
            return arch, view
        anchor = arch.find(".//header/field[@name='sedres_transition_ids']")
        if anchor is None:
            return arch, view
        transitions = self.env['sedres.flow.transition'].sudo().search(
            [('flow_id.active', '=', True)], order='sequence, id',
        )
        for transition in reversed(transitions):
            anchor.addnext(etree.Element('button', {
                'name': 'action_sedres_transition',
                'type': 'object',
                'string': transition.name,
                'class': f"{'btn-primary' if transition.highlight else 'btn-secondary'} "
                         f"o_sedres_transition o_sedres_transition_{transition.id}",
                'context': f"{{'sedres_transition_id': {transition.id}}}",
                'invisible': f"{transition.id} not in sedres_transition_ids",
            }))
        return arch, view

    # ------------------------------------------------------------------
    # Who can use which button
    # ------------------------------------------------------------------

    def _sedres_matches_condition(self, transition):
        self.ensure_one()
        domain = safe_eval(transition.domain or '[]', transition._domain_eval_context())
        return not domain or bool(self.filtered_domain(domain))

    def _sedres_available_transitions(self):
        """The buttons of the quotation's current step, for anyone."""
        self.ensure_one()
        if not self.sedres_step_id or self.state not in FLOW_ORDER_STATES:
            return self.env['sedres.flow.transition']
        return self.sedres_flow_id.transition_ids.filtered(
            lambda t: self.sedres_step_id in t.from_step_ids
            and (t.action != 'confirm' or self.state in QUOTATION_STATES)
            and self._sedres_matches_condition(t)
        )

    def _sedres_can_use(self, transition):
        self.ensure_one()
        if self.env.su:  # scripts and automated actions
            return True
        user = self.env.user
        if transition.salesperson_allowed and self.user_id == user:
            return True
        return user._sedres_has_role(transition.role_ids)

    def _sedres_confirm_transitions(self):
        return self.sedres_flow_id.transition_ids.filtered(lambda t: t.action == 'confirm')

    def _sedres_check_transition(self, transition):
        for order in self:
            if not order.sedres_flow_id or transition.flow_id != order.sedres_flow_id:
                raise UserError(_(
                    "%(button)s isn't a button of the sales flow of %(order)s.",
                    button=transition.name, order=order.name,
                ))
            if order.state not in FLOW_ORDER_STATES or (
                transition.action == 'confirm' and order.state not in QUOTATION_STATES
            ):
                raise UserError(_("%(order)s is already confirmed or cancelled.", order=order.name))
            if order.sedres_step_id not in transition.from_step_ids:
                raise UserError(_(
                    "%(order)s is at the %(current)s step. %(button)s is used at the %(steps)s step.",
                    order=order.name, button=transition.name,
                    current=order.sedres_step_id.name or _("no"),
                    steps=_(" or ").join(transition.from_step_ids.mapped('name')),
                ))
            if not order._sedres_matches_condition(transition):
                raise UserError(_(
                    "%(button)s can't be used on %(order)s: it doesn't match the button's condition.",
                    button=transition.name, order=order.name,
                ))
            if not order._sedres_can_use(transition):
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
            if transition.require_po_attachment and not order.sedres_po_attachment_ids:
                raise UserError(_(
                    "Attach the customer's PO to %(order)s first (Sales Steps tab).", order=order.name,
                ))
            if transition.require_prices_approved:
                order._sedres_check_prices()

    def _sedres_check_prices(self):
        for order in self:
            lines = order.order_line._sedres_needs_price_approval()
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

    def action_sedres_transition(self):
        """Called by the flow's buttons, with sedres_transition_id in the context."""
        transition_id = self.env.context.get('sedres_transition_id')
        transition = self.env['sedres.flow.transition'].browse(transition_id).exists()
        if not transition:
            raise UserError(_("This button no longer exists. Reload the page."))
        self._sedres_check_transition(transition)
        if transition.ask_reason:
            self.ensure_one()
            return {
                'type': 'ir.actions.act_window',
                'name': transition.name,
                'res_model': 'sedres.step.reason',
                'view_mode': 'form',
                'views': [(False, 'form')],
                'target': 'new',
                'context': {'default_order_id': self.id, 'default_transition_id': transition.id},
            }
        if transition.action == 'email':
            self.ensure_one()
            return self._sedres_email_action(transition)
        self._sedres_run_transition(transition)
        return True

    def _sedres_email_action(self, transition):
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
                'sedres_email_transition_id': transition.id,
            },
        }

    def _sedres_run_transition(self, transition, reason=None):
        """Do what the button does, then move to its step (checks are done before)."""
        for order in self:
            target, note = transition.to_step_id, reason or ''
            if transition.price_approval_step_id and order.sedres_price_approval:
                lines = order.order_line._sedres_needs_price_approval()
                if lines:
                    target = transition.price_approval_step_id
                    note = Markup("<p>%s</p><ul>%s</ul>") % (
                        _("Prices to approve:"),
                        Markup().join(Markup("<li>%s</li>") % name for name in lines.product_id.mapped('display_name')),
                    )
            if transition.action == 'approve_prices':
                order._sedres_approve_prices()
            if reason:
                order.message_post(
                    body=Markup("<p><strong>%s</strong></p><p>%s</p>") % (transition.name, reason),
                    subtype_xmlid='mail.mt_note',
                )
            if transition.action == 'confirm':
                order.with_context(sedres_confirming=True).action_confirm()
            order._sedres_move(target, transition=transition, reason=reason, note=note)
        return True

    def _sedres_approve_prices(self):
        for order in self:
            approved = Markup()
            for line in order.order_line._sedres_needs_price_approval():
                net_price = line._sedres_net_price()
                line.write({'sedres_price_approved': True, 'sedres_approved_price': net_price})
                approved += Markup("<li>%s: %s</li>") % (
                    line.product_id.display_name, format_amount(self.env, net_price, order.currency_id),
                )
            if approved:
                order.message_post(
                    body=Markup("<p>%s</p><ul>%s</ul>") % (_("Prices approved:"), approved),
                    subtype_xmlid='mail.mt_note',
                )

    def _sedres_move(self, step, transition=None, reason=None, note=None, description=None):
        """Go to `step`: mark the current step's activity done, record the move and give
        the next person an activity."""
        self.activity_feedback(['sedres_sales.mail_act_sedres_step'])
        logs = [{
            'order_id': order.id,
            'user_id': self.env.uid,
            'description': description or transition.name,
            'transition_id': transition.id if transition else False,
            'from_step_id': order.sedres_step_id.id,
            'to_step_id': step.id,
            'reason': reason or False,
        } for order in self]
        self.write({'sedres_step_id': step.id})
        self.env['sedres.sale.step.log'].sudo().create(logs)
        self._sedres_plan_activity(note=note)

    def _sedres_plan_activity(self, note=None):
        for order in self:
            step, user = order.sedres_step_id, order.sedres_next_user_id
            if step and user and not step.is_final:
                order.activity_schedule(
                    'sedres_sales.mail_act_sedres_step',
                    date_deadline=user._sedres_today(),
                    user_id=user.id,
                    summary=step.activity_summary or step.name,
                    note=note or '',
                )

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders.filtered('sedres_step_id')._sedres_plan_activity()
        orders.filtered('opportunity_id')._sedres_from_opportunity()
        orders._sedres_update_opportunity()
        return orders

    def write(self, vals):
        result = super().write(vals)
        if 'sedres_step_id' in vals or 'opportunity_id' in vals:
            self._sedres_update_opportunity()
        return result

    def _sedres_from_opportunity(self):
        """A quotation made from an opportunity: it gets the RFQ emails of the opportunity,
        with their files, and the opportunity's RFQ activity is done."""
        for order in self:
            lead = order.opportunity_id.sudo()
            emails = lead.sedres_email_ids.filtered(lambda e: not e.order_id)
            for email in emails:
                email._sedres_post_with_files(order)
            # Posted above: not logged again.
            emails.with_context(sedres_no_assign=True, sedres_no_log=True).write({'order_id': order.id})
            lead.activity_feedback(['sedres_sales.mail_act_sedres_rfq'])

    def _sedres_update_opportunity(self):
        """The opportunity follows its quotation: it moves to the stage of the quotation's step."""
        for order in self:
            stage, lead = order.sedres_step_id.lead_stage_id, order.opportunity_id.sudo()
            if stage and lead.active and lead.stage_id != stage:
                lead.stage_id = stage

    # ------------------------------------------------------------------
    # Sending and confirming
    # ------------------------------------------------------------------

    def _sedres_cc_partners(self):
        self.ensure_one()
        users = self.env['res.users']
        for role in self.sedres_flow_id.cc_role_ids:
            users |= role._sedres_user(self.team_id)
        return users.partner_id

    def action_quotation_send(self):
        quotations = self.filtered(lambda o: o.sedres_flow_id and o.state in QUOTATION_STATES)
        for order in quotations:
            if not order.sedres_step_id.allow_send:
                raise UserError(_(
                    "%(order)s can't be emailed to the customer at the %(step)s step.",
                    order=order.name, step=order.sedres_step_id.name,
                ))
        quotations._sedres_check_prices()
        action = super().action_quotation_send()
        if len(self) == 1 and quotations and isinstance(action, dict) \
                and action.get('res_model') == 'mail.compose.message':
            partners = self._sedres_cc_partners()
            if partners:
                action['context'] = dict(action.get('context') or {}, default_partner_cc_ids=partners.ids)
        return action

    def message_post(self, **kwargs):
        context = self.env.context
        sent = self.browse()
        if context.get('mark_so_as_sent'):
            sent = self.filtered(lambda o: o.sedres_step_id.send_step_id and o.state in QUOTATION_STATES)
        transition = self.env['sedres.flow.transition']
        emailed = self.browse()
        if context.get('sedres_email_transition_id'):
            transition = transition.browse(context['sedres_email_transition_id']).exists()
            emailed = self.filtered(lambda o: o.sedres_step_id in transition.from_step_ids)
        message = super().message_post(**kwargs)
        # Without the keys, or posting again (activity done, reason) would come back here.
        no_loop = {'mark_so_as_sent': False, 'sedres_email_transition_id': False}
        for order in sent.with_context(**no_loop):
            order._sedres_move(order.sedres_step_id.send_step_id, description=_("Emailed to the customer"))
        if emailed:
            emailed = emailed.with_context(**no_loop)
            emailed._sedres_check_transition(transition)
            emailed._sedres_run_transition(transition)
        return message

    def _confirmation_error_message(self):
        error = super()._confirmation_error_message()
        context = self.env.context
        if error or context.get('sedres_confirming') or context.get('sedres_skip_flow'):
            return error
        buttons = self._sedres_confirm_transitions()
        if buttons:
            return _(
                "%(order)s follows the %(flow)s sales flow: it is confirmed with %(buttons)s.",
                order=self.name, flow=self.sedres_flow_id.name,
                buttons=_(" or ").join(buttons.mapped('name')),
            )
        return False
