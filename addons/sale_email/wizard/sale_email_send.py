from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SaleEmailSend(models.TransientModel):
    """Send one of our email types from a quotation, a customer, an invoice or a
    customer email. To the customer: the usual email window with the type's
    template. To colleagues: an internal note emailed to them."""
    _name = 'sale.email.send'
    _description = "Send a Sales Email"

    res_model = fields.Char(required=True)
    res_ids = fields.Json(required=True)
    record_count = fields.Integer(compute='_compute_record_count')
    type_id = fields.Many2one(
        'sale.email.type', string="Email", required=True,
        domain="[('direction', '=', 'out'), ('res_model', '=', res_model)]",
    )
    type_description = fields.Text(related='type_id.description')
    send_to = fields.Selection(related='type_id.send_to')
    user_ids = fields.Many2many(
        'res.users', string="To", compute='_compute_message', store=True, readonly=False,
        domain=[('share', '=', False)],
    )
    subject = fields.Char(compute='_compute_message', store=True, readonly=False)
    body = fields.Html(compute='_compute_message', store=True, readonly=False, sanitize_style=True)
    attachment_ids = fields.Many2many(
        'ir.attachment', string="Attachments", compute='_compute_message', store=True, readonly=False,
    )

    @api.depends('res_ids')
    def _compute_record_count(self):
        for wizard in self:
            wizard.record_count = len(wizard.res_ids or [])

    def _sale_email_records(self):
        self.ensure_one()
        return self.env[self.res_model].browse(self.res_ids or [])

    @api.depends('type_id')
    def _compute_message(self):
        for wizard in self:
            email_type = wizard.type_id
            records = wizard._sale_email_records()
            if email_type.send_to != 'colleagues' or len(records) != 1:
                wizard.update({'user_ids': False, 'subject': False, 'body': False, 'attachment_ids': False})
                continue
            if 'team_id' in records._fields:
                team = records.team_id
            else:  # a customer: their salesperson's team
                team = (records.user_id or records.commercial_partner_id.user_id).sale_team_id
            users = self.env['res.users']
            for role in email_type.recipient_role_ids:
                users |= role._sale_flow_user(team) or role.sudo().user_ids.filtered('active')
            users |= email_type.recipient_user_ids
            # In the sender's language: the email is for colleagues, not the customer.
            template = email_type.template_id.with_context(lang=self.env.lang)
            wizard.user_ids = users - self.env.user
            wizard.subject = template._render_field('subject', records.ids)[records.id]
            wizard.body = template._render_field('body_html', records.ids)[records.id]
            wizard.attachment_ids = template.attachment_ids | (
                wizard._sale_email_documents(records) if email_type.attach_documents else self.env['ir.attachment']
            )

    @api.model
    def _sale_email_documents(self, record):
        if record._name == 'sale.order':
            return record.sale_flow_po_attachment_ids
        if record._name == 'sale.email':
            return record.message_ids.filtered(lambda m: m.message_type == 'email').attachment_ids
        return self.env['ir.attachment']

    @api.model
    def _sale_email_open_action(self, records):
        if not records:
            raise UserError(_("Select a record first."))
        return {
            'type': 'ir.actions.act_window',
            'name': _("Send Sales Email"),
            'res_model': self._name,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'new',
            'context': {'default_res_model': records._name, 'default_res_ids': records.ids},
        }

    def action_write(self):
        """To the customer: open the email window with the type's template."""
        self.ensure_one()
        email_type, records = self.type_id, self._sale_email_records()
        if email_type.send_to != 'customer':
            raise UserError(_("%(type)s goes to colleagues: use Send.", type=email_type.name))
        if email_type.use_send_button:
            action = records.action_quotation_send()
        else:
            action = {
                'type': 'ir.actions.act_window',
                'name': email_type.name,
                'res_model': 'mail.compose.message',
                'view_mode': 'form',
                'views': [(False, 'form')],
                'target': 'new',
                'context': {
                    'default_model': records._name,
                    'default_res_ids': records.ids,
                    'default_composition_mode': 'comment' if len(records) == 1 else 'mass_mail',
                    'default_template_id': email_type.template_id.id,
                    'force_email': True,
                },
            }
        action['context'] = dict(action.get('context') or {}, sale_email_type_id=email_type.id)
        return action

    def action_send(self):
        """To colleagues: post an internal note on the record, emailed to them."""
        self.ensure_one()
        records = self._sale_email_records()
        if self.send_to != 'colleagues':
            raise UserError(_("%(type)s goes to the customer: use Write Email.", type=self.type_id.name))
        if len(records) != 1:
            raise UserError(_("Send an email to colleagues from one record at a time."))
        if not self.user_ids:
            raise UserError(_("Choose who gets the email."))
        message = records.message_post(
            body=self.body,
            subject=self.subject,
            partner_ids=self.user_ids.partner_id.ids,
            attachment_ids=self.attachment_ids.ids,
            message_type='comment',
            subtype_xmlid='mail.mt_note',
        )
        message.sudo().sale_email_type_id = self.type_id
        # Files added here belong to the wizard: once posted, they belong to the record,
        # as in the email window. sudo: posting on the record is the access it needs (an
        # invoice is posted on by those who can read it, not only those who can edit it).
        self.attachment_ids.filtered(
            lambda a: a.res_model == self._name and a.create_uid == self.env.user
        ).sudo().write({'res_model': records._name, 'res_id': records.id})
        if self.type_id.activity_summary:
            # What they are asked to do, e.g. approve a credit note: an activity for each,
            # in their language. sudo: asking doesn't need the right to edit the record.
            for user in self.user_ids:
                records.sudo().activity_schedule(
                    'mail.mail_activity_data_todo',
                    date_deadline=user._sale_flow_today(),
                    user_id=user.id,
                    summary=self.type_id.with_context(lang=user.lang).activity_summary,
                )
        return {'type': 'ir.actions.act_window_close'}
