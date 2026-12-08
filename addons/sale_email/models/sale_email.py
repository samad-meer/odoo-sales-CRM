import re

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.fields import Domain
from odoo.tools import email_normalize, email_split, html2plaintext
from odoo.tools.mail import parse_contact_from_email

from .sale_email_type import contains, normalize

# Words with a digit, like document numbers: S00012, PO-7781, INV/2026/00012.
REFERENCE = re.compile(r'[A-Za-z0-9][\w/.\-]*\d[\w/.\-]*')
# The sender line of a forwarded email: "From: Buyer <buyer@customer.example>".
FORWARDED_FROM = re.compile(r'^[\s>*]*(?:from|de|von|من)\s*:\**\s*(.+)$', re.IGNORECASE | re.MULTILINE)
# Rules read the start of the message: older messages quoted below don't decide the type.
TEXT_LIMIT = 5000
INVOICE_TYPES = ('out_invoice', 'out_refund')
# The records an email is about. Their chatter logs the customer's emails.
LINK_FIELDS = ('lead_id', 'order_id', 'invoice_id')


class SaleEmail(models.Model):
    """An email from a customer to a sales address: its type, who handles it, and the
    customer, quotation and invoice it is about."""
    _name = 'sale.email'
    _description = "Customer Email"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'
    _primary_email = 'email_from'
    _mail_thread_customer = True

    name = fields.Char(string="Subject", required=True)
    email_from = fields.Char(string="From")
    partner_id = fields.Many2one('res.partner', string="Customer", index='btree_not_null', tracking=True)
    date = fields.Datetime(string="Received", required=True, default=fields.Datetime.now)
    body = fields.Html(string="Email", sanitize_style=True)
    type_id = fields.Many2one(
        'sale.email.type', string="Type", index='btree_not_null', tracking=True, ondelete='restrict',
        domain=[('direction', '=', 'in')],
    )
    matched_rule = fields.Char(
        string="Sorted By", readonly=True, copy=False,
        help="The rule of the type that matched. Empty when the type was chosen by hand.",
    )
    create_opportunity = fields.Boolean(related='type_id.create_opportunity')
    state = fields.Selection(
        [('open', "To Do"), ('done', "Done")], default='open', required=True, tracking=True,
    )
    user_id = fields.Many2one(
        'res.users', string="Assigned To", index='btree_not_null', tracking=True,
        domain=[('share', '=', False)],
    )
    role_id = fields.Many2one(
        'sale.flow.role', string="Role", ondelete='set null',
        help="The role that handles the email. Its people see it in My Emails while no one is assigned.",
    )
    team_id = fields.Many2one('crm.team', string="Sales Team", index='btree_not_null')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    lead_id = fields.Many2one(
        'crm.lead', string="Opportunity", index='btree_not_null', tracking=True,
        domain=[('type', '=', 'opportunity')],
        help="The opportunity in CRM: created by an RFQ email, or the quotation's opportunity.",
    )
    order_id = fields.Many2one('sale.order', string="Quotation / Order", index='btree_not_null', tracking=True)
    invoice_id = fields.Many2one(
        'account.move', string="Invoice", index='btree_not_null', tracking=True,
        domain=[('move_type', 'in', INVOICE_TYPES)],
    )

    @api.model
    def search_panel_select_range(self, field_name, **kwargs):
        if field_name == 'type_id':
            # The mailboxes on the left of Customer Emails: the customer email types only.
            kwargs['comodel_domain'] = (
                Domain(kwargs.get('comodel_domain', Domain.TRUE)) & Domain('direction', '=', 'in')
            )
        return super().search_panel_select_range(field_name, **kwargs)

    @api.model
    def _sale_email_view_action(self, domain, context=None):
        """The Customer Emails screen, on the emails of `domain`: the smart button of a
        customer, an opportunity, a quotation or an invoice."""
        action = self.env['ir.actions.act_window']._for_xml_id('sale_email.sale_email_action')
        action['domain'] = domain
        action['context'] = context or {}
        return action

    # ------------------------------------------------------------------
    # Sorting, links and assignment, from the email's values
    # ------------------------------------------------------------------

    @api.model
    def _sale_email_text(self, body):
        return html2plaintext(body or '')[:TEXT_LIMIT]

    @api.model
    def _sale_email_find_partner(self, email):
        email = email_normalize(email or '')
        if not email:
            return self.env['res.partner']
        partners = self.env['res.partner'].sudo().search([('email_normalized', '=', email)])
        # A contact of a company before the company itself, internal users last.
        return partners.sorted(lambda p: (bool(p.user_ids.filtered(lambda u: not u.share)), not p.parent_id))[:1]

    @api.model
    def _sale_email_forwarded_sender(self, text):
        """The original sender of an email a colleague forwarded, if found."""
        for line in FORWARDED_FROM.findall(text or ''):
            emails = email_split(line)
            if emails:
                return emails[0]
        return False

    @api.model
    def _sale_email_find_links(self, text, partner):
        """{'lead_id', 'order_id', 'invoice_id'} found from the document numbers in `text`
        (the opportunity is the quotation's). When the customer is known, only their
        documents; otherwise only a single match."""
        tokens = set()
        for token in REFERENCE.findall(text or '')[:500]:
            token = token.strip('.-/_')
            if 3 <= len(token) <= 64:
                tokens |= {token, token.upper()}
        if not tokens:
            return {}
        tokens = list(tokens)
        commercial = partner.commercial_partner_id

        def best(records):
            if commercial:
                return records.filtered(lambda r: r.partner_id.commercial_partner_id == commercial)[:1]
            return records if len(records) == 1 else records.browse()

        SaleOrder = self.env['sale.order'].sudo()
        # Our number, the customer's PO number, or their RFQ number (the quotation's source).
        order = best(SaleOrder.search([
            '|', '|', ('name', 'in', tokens), ('client_order_ref', 'in', tokens), ('origin', 'in', tokens),
        ], limit=20))
        invoice = best(self.env['account.move'].sudo().search(
            [('name', 'in', tokens), ('move_type', 'in', INVOICE_TYPES)], limit=20,
        ))
        if not order and invoice:
            order = invoice.line_ids.sale_line_ids.order_id[:1]
        Picking = self.env.get('stock.picking')
        if not order and Picking is not None and 'sale_id' in Picking._fields:
            pickings = Picking.sudo().search([('name', 'in', tokens), ('sale_id', '!=', False)], limit=20)
            order = best(pickings.sale_id)
        return {
            'lead_id': order.opportunity_id.id or False,
            'order_id': order.id or False,
            'invoice_id': invoice.id or False,
        }

    @api.model
    def _sale_email_find_opportunity(self, email_type, partner, email_from, subject):
        """{'lead_id', 'order_id'}: the open opportunity that an email of `email_type`
        follows up, and its quotation. The only open opportunity of the customer (of the
        sender, while they aren't a customer yet), or the only one named in the subject:
        nothing when it isn't clear which one."""
        if not email_type.link_opportunity:
            return {}
        if partner:
            domain = [('partner_id', 'child_of', partner.commercial_partner_id.id)]
        elif email_normalize(email_from or ''):
            domain = [('partner_id', '=', False), ('email_normalized', '=', email_normalize(email_from))]
        else:
            return {}
        leads = self.env['crm.lead'].sudo().search(
            [('type', '=', 'opportunity'), ('won_status', '=', 'pending')] + domain, limit=20,
        )
        if len(leads) > 1:
            subject = normalize(subject)
            leads = leads.filtered(lambda lead: normalize(lead.name) and contains(subject, normalize(lead.name)))
        if len(leads) != 1:
            return {}
        orders = leads.order_ids.filtered(lambda order: order.state != 'cancel')
        return {'lead_id': leads.id, 'order_id': orders.id if len(orders) == 1 else False}

    def _sale_email_salesperson(self, partner=None, order=None, lead=None):
        partner = self.partner_id if partner is None else partner
        order = self.order_id if order is None else order
        lead = self.lead_id.sudo() if lead is None else lead
        for user in (order.user_id, lead.user_id, partner.user_id, partner.commercial_partner_id.user_id):
            if user and user.active and not user.share:
                return user
        return self.env['res.users']

    @api.model
    def _sale_email_assignment(self, email_type, team, partner, order, lead):
        """{'user_id', 'role_id'}: who handles an email of `email_type`."""
        if email_type.responsible == 'salesperson':
            user = self._sale_email_salesperson(partner=partner, order=order, lead=lead)
            if user:
                return {'user_id': user.id, 'role_id': False}
        # No type, or no salesperson and no role of the type: the team's role for unsorted emails.
        role = (
            email_type.role_id or team.sale_email_role_id
            or self.env.ref('sale_flow.role_sales_admin', raise_if_not_found=False)
            or self.env['sale.flow.role']
        )
        user = role._sale_flow_user(team) if role else self.env['res.users']
        return {'user_id': user.id or False, 'role_id': role.id or False}

    @api.model
    def _sale_email_default_team(self, partner, order, lead):
        """The team of the order or the opportunity, the salesperson's team, or the first
        team with a sales flow."""
        salesperson = self._sale_email_salesperson(partner=partner, order=order, lead=lead)
        return (
            order.team_id or lead.team_id or salesperson.sale_team_id
            or self.env['crm.team'].search([('sale_flow_id', '!=', False)], limit=1)
        )

    @api.model
    def _sale_email_prepare(self, vals):
        """Complete the values of a new customer email: customer, links, team, type
        and who handles it, when empty (the form sends empty values for a new record)."""
        vals = dict(vals)
        Partner, Order = self.env['res.partner'], self.env['sale.order']
        if not vals.get('partner_id'):
            vals['partner_id'] = self._sale_email_find_partner(vals.get('email_from')).id
        partner = Partner.browse(vals['partner_id'])
        text = self._sale_email_text(vals.get('body'))
        if not vals.get('type_id'):
            email_type, rule = self.env['sale.email.type']._sale_email_sort(vals.get('name'), text)
            vals.update(type_id=email_type.id, matched_rule=rule)
        email_type = self.env['sale.email.type'].browse(vals['type_id'])
        if not vals.get('order_id') and not vals.get('invoice_id'):
            links = self._sale_email_find_links(f"{vals.get('name') or ''}\n{text}", partner)
            # A link chosen by hand stays.
            vals.update({field: value for field, value in links.items() if value and not vals.get(field)})
        if not vals.get('lead_id') and not vals.get('order_id'):
            vals.update(self._sale_email_find_opportunity(
                email_type, partner, vals.get('email_from'), vals.get('name'),
            ))
        order = Order.browse(vals.get('order_id'))
        if order and not vals.get('lead_id'):
            vals['lead_id'] = order.opportunity_id.id
        lead = self.env['crm.lead'].sudo().browse(vals.get('lead_id'))
        if not vals.get('team_id'):
            vals['team_id'] = self._sale_email_default_team(partner, order, lead).id
        team = self.env['crm.team'].browse(vals['team_id'])
        if not vals.get('user_id') and not vals.get('role_id'):
            vals.update(self._sale_email_assignment(email_type, team, partner, order, lead))
        if team.company_id and 'company_id' not in vals:
            vals['company_id'] = team.company_id.id
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        emails = super().create([self._sale_email_prepare(vals) for vals in vals_list])
        emails._sale_email_follow()
        rfqs = emails._sale_email_needs_opportunity()
        (emails - rfqs).filtered(lambda e: e.state == 'open')._sale_email_plan_activity()
        for email in emails:
            email._sale_email_log_on(email._sale_email_links())
        if not self.env.context.get('sale_email_received'):
            # A received email's files are saved after it is created: see _message_post_after_hook.
            rfqs._sale_email_create_opportunity()
            emails._sale_email_keep_on_customer()
        return emails

    def write(self, vals):
        sorted_or_customer = 'type_id' in vals or 'partner_id' in vals
        if sorted_or_customer and 'lead_id' not in vals and 'order_id' not in vals:
            # A follow-up sorted by hand, or its customer chosen: on the customer's open opportunity.
            linked = self.browse()
            for email in self.filtered(lambda e: not e.lead_id and not e.order_id):
                links = self._sale_email_find_opportunity(
                    self.env['sale.email.type'].browse(vals.get('type_id', email.type_id.id)),
                    self.env['res.partner'].browse(vals.get('partner_id', email.partner_id.id)),
                    vals.get('email_from', email.email_from),
                    vals.get('name', email.name),
                )
                if links:
                    email.write(dict(vals, **links))
                    linked += email
            if linked:
                return (self - linked).write(vals) if self - linked else True
        links_before = {
            email.id: set(email._sale_email_links()) for email in self
        } if any(field in vals for field in LINK_FIELDS) else None
        kept_before = {email.id: email._sale_email_kept_on() for email in self} if sorted_or_customer else None
        if not self.env.context.get('sale_email_no_assign') and sorted_or_customer and 'user_id' not in vals:
            if 'type_id' in vals:
                vals = dict(vals, matched_rule=False)
            for email in self:
                values = dict(vals)
                email_type = self.env['sale.email.type'].browse(values.get('type_id', email.type_id.id))
                partner = self.env['res.partner'].browse(values.get('partner_id', email.partner_id.id))
                order = self.env['sale.order'].browse(values.get('order_id', email.order_id.id))
                lead = self.env['crm.lead'].sudo().browse(values.get('lead_id', email.lead_id.id))
                values.update(self._sale_email_assignment(email_type, email.team_id, partner, order, lead))
                super(SaleEmail, email).write(values)
                email._sale_email_after_assign()
            result = True
        else:
            result = super().write(vals)
            if 'user_id' in vals or 'role_id' in vals:
                self._sale_email_after_assign()
        if kept_before is not None:
            # Sorted by hand as a type kept on the customer, or its customer chosen.
            self.filtered(
                lambda e: e._sale_email_kept_on() != kept_before[e.id]
            )._sale_email_keep_on_customer()
        if links_before is not None:
            for email in self:
                email._sale_email_log_on([
                    record for record in email._sale_email_links() if record not in links_before[email.id]
                ])
        if 'order_id' in vals and 'lead_id' not in vals:
            for email in self.filtered(lambda e: not e.lead_id and e.order_id.opportunity_id):
                email.lead_id = email.order_id.opportunity_id
        if 'type_id' in vals:
            # Sorted as an RFQ by hand: it gets its opportunity.
            self._sale_email_needs_opportunity()._sale_email_create_opportunity()
        return result

    def _sale_email_links(self):
        """The records the email is about: its quotation or order, its invoice."""
        self.ensure_one()
        return [self[field] for field in LINK_FIELDS if self[field]]

    def _sale_email_kept_on(self):
        """The customer's record, when the email's type keeps its emails there."""
        self.ensure_one()
        return self.partner_id.commercial_partner_id if self.type_id.keep_on_customer else self.env['res.partner']

    def _sale_email_files(self):
        """The files the customer sent, with the email and with their replies."""
        self.ensure_one()
        return self.sudo().message_ids.filtered(lambda m: m.message_type == 'email').attachment_ids

    def _sale_email_keep_on_customer(self, message=None):
        """Log the email with its files on the customer's record, when its type keeps
        them there. `message`: an email just received on it (the email itself or a reply),
        logged with its own files."""
        for email in self:
            customer = email._sale_email_kept_on()
            if message is None:
                email._sale_email_log_on(customer, attachments=email._sale_email_files())
            else:
                email._sale_email_log_on(customer, body=message.body, attachments=message.sudo().attachment_ids)

    def _sale_email_log_on(self, records, body=None, attachments=()):
        """Log what the customer wrote (the email, or `body` for a reply) in the chatter of
        `records`, as an internal note: their history shows the customer's emails, and the
        customer gets nothing. With copies of the files `attachments`, when given."""
        self.ensure_one()
        if self.env.context.get('sale_email_no_log'):
            return
        title = _("Customer email %(email)s (%(type)s):", email=self._get_html_link(),
                  type=self.type_id.name or _("Not Sorted"))
        # HTML from the email (sanitized again when the note is saved).
        text = Markup(self.body or '') if body is None else Markup(body or '')
        for record in records:
            if not record.has_access('read'):
                continue
            record.sudo().message_post(
                body=Markup("<p>%s</p>%s") % (title, text),
                attachments=[(attachment.name, attachment.raw) for attachment in attachments],
                author_id=self.partner_id.id or None,
                subtype_xmlid='mail.mt_note',
            )

    def _sale_email_needs_opportunity(self):
        """Open emails of a type that creates opportunities (RFQs), not yet linked."""
        return self.filtered(
            lambda e: e.create_opportunity and e.state == 'open' and not e.lead_id and not e.order_id
        )

    def _sale_email_create_opportunity(self):
        """An RFQ: its opportunity in CRM for the person who handles the email, with the
        email and its files. The work goes on there: the email is done, and the
        opportunity has the activity."""
        for email in self:
            values = {
                'type': 'opportunity',
                'name': email.name,
                'partner_id': email.partner_id.id,
                'team_id': email.team_id.id,
                'user_id': email.user_id.id,
                'company_id': email.company_id.id,
            }
            if not email.partner_id:
                # A new customer: the opportunity keeps the sender until the customer is created.
                contact_name, address = parse_contact_from_email(email.email_from or '')
                values.update(contact_name=contact_name, email_from=address or email.email_from)
            # Created for the handler, who may not be the current user.
            lead = self.env['crm.lead'].sudo().create(values)
            email._sale_email_post_with_files(lead)
            email.activity_unlink(['sale_email.mail_act_sale_email'])
            email.with_context(sale_email_no_assign=True, sale_email_no_log=True).write(
                {'lead_id': lead.id, 'state': 'done'}
            )
            if lead.user_id:
                lead.activity_schedule(
                    'sale_email.mail_act_sale_email_rfq',
                    date_deadline=lead.user_id._sale_flow_today(),
                    user_id=lead.user_id.id,
                    summary=email.type_id.activity_summary or email.type_id.name,
                )

    def _sale_email_post_with_files(self, record):
        """Post the email and its files on `record` (its opportunity or quotation)."""
        self.ensure_one()
        attachments = self._sale_email_files()
        record.sudo().message_post(
            body=Markup("<p>%s</p>%s") % (
                _("Created from the customer email %(email)s:", email=self._get_html_link()),
                Markup(self.body or ''),
            ),
            attachments=[(attachment.name, attachment.raw) for attachment in attachments],
            author_id=self.partner_id.id or None,
            subtype_xmlid='mail.mt_note',
        )

    def _sale_email_after_assign(self):
        self._sale_email_follow()
        open_emails = self.filtered(lambda e: e.state == 'open')
        open_emails.activity_unlink(['sale_email.mail_act_sale_email'])
        open_emails._sale_email_plan_activity()

    def _sale_email_follow(self):
        for email in self:
            users = email.user_id
            for role in email.type_id.notify_role_ids:
                users |= role._sale_flow_user(email.team_id) or role.sudo().user_ids.filtered('active')
            if users:
                email.message_subscribe(partner_ids=users.partner_id.ids)

    def _sale_email_plan_activity(self, note=None):
        for email in self.filtered('user_id'):
            email.activity_schedule(
                'sale_email.mail_act_sale_email',
                date_deadline=email.user_id._sale_flow_today(),
                user_id=email.user_id.id,
                summary=email.type_id.activity_summary or email.type_id.name or _("Sort and answer this email"),
                note=note or '',
            )

    # ------------------------------------------------------------------
    # Mail gateway
    # ------------------------------------------------------------------

    @api.model
    def message_new(self, msg_dict, custom_values=None):
        values = dict(custom_values or {})
        email_from = msg_dict.get('email_from') or ''
        partner = self.env['res.partner'].browse(msg_dict.get('author_id')).exists()
        body = msg_dict.get('body') or ''
        if partner.user_ids.filtered(lambda u: not u.share):
            # Forwarded by a colleague: the customer is the forwarded email's sender.
            forwarded = self._sale_email_forwarded_sender(html2plaintext(body))
            email_from = forwarded or email_from
            partner = self._sale_email_find_partner(forwarded) if forwarded else self.env['res.partner']
        values.update({
            'name': msg_dict.get('subject') or _("(No Subject)"),
            'email_from': email_from,
            'partner_id': partner.id,
            'body': body,
        })
        if msg_dict.get('date'):
            values['date'] = msg_dict['date']
        email = self.with_context(default_user_id=False, sale_email_received=True).create(values)
        return email.with_env(self.env)

    def _message_post_after_hook(self, message):
        result = super()._message_post_after_hook(message)
        if message.message_type == 'email':
            # The received email and its files are saved: an RFQ gets its opportunity now.
            self._sale_email_needs_opportunity()._sale_email_create_opportunity()
            # Kept on the customer: the email itself, then the customer's replies (not a colleague's).
            colleague = message.author_id.user_ids.filtered(lambda u: not u.share)
            self.filtered(
                lambda e: not colleague or len(e.sudo().message_ids.filtered(lambda m: m.message_type == 'email')) == 1
            )._sale_email_keep_on_customer(message)
        return result

    def message_update(self, msg_dict, update_vals=None):
        author = self.env['res.partner'].browse(msg_dict.get('author_id')).exists()
        from_customer = not author.user_ids.filtered(lambda u: not u.share)
        result = super().message_update(msg_dict, update_vals=update_vals)
        if from_customer:
            for email in self:
                email._sale_email_log_on(email._sale_email_links(), body=msg_dict.get('body'))
        reopened = self.filtered(lambda e: e.state == 'done') if from_customer else self.browse()
        if reopened:
            reopened.write({'state': 'open'})
            reopened._sale_email_plan_activity(note=_("The customer wrote again."))
        return result

    # ------------------------------------------------------------------
    # Buttons
    # ------------------------------------------------------------------

    def action_done(self):
        self.activity_feedback(['sale_email.mail_act_sale_email'])
        self.write({'state': 'done'})
        return True

    def action_reopen(self):
        done = self.filtered(lambda e: e.state == 'done')
        done.write({'state': 'open'})
        done._sale_email_plan_activity()
        return True

    def action_sort_again(self):
        """Sort again with the current rules (after an admin changed them)."""
        for email in self:
            email_type, rule = self.env['sale.email.type']._sale_email_sort(
                email.name, self._sale_email_text(email.body),
            )
            if email_type != email.type_id:
                email.write({'type_id': email_type.id})
            email.with_context(sale_email_no_assign=True).matched_rule = rule
        return True

    def action_find_links(self):
        for email in self:
            links = self._sale_email_find_links(f"{email.name}\n{self._sale_email_text(email.body)}", email.partner_id)
            values = {field: value for field, value in links.items() if value and not email[field]}
            if values:
                email.write(values)
        return True

    def action_send_sale_email(self):
        return self.env['sale.email.send']._sale_email_open_action(self)
