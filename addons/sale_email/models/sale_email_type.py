import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

# Emails and rules are compared in lower case, with dashes and underscores read as
# spaces and runs of spaces as one: the rule "follow up" matches "Follow-Up".
_SEPARATORS = re.compile(r'[\s\-_]+')

# Where an email of ours is sent from.
SEND_MODELS = [
    ('sale.order', "Quotation / Sales Order"),
    ('res.partner', "Customer"),
    ('account.move', "Invoice"),
    ('sale.email', "Customer Email"),
]


def normalize(text):
    return _SEPARATORS.sub(' ', (text or '').lower()).strip()


def contains(text, term):
    """`term` appears in `text` as whole words (both normalized)."""
    return re.search(rf'(?<!\w){re.escape(term)}(?!\w)', text) is not None


class SaleEmailType(models.Model):
    """A kind of email. From customers: the rules that recognise it and who handles
    it. From us: the template, where it is sent from and who gets it."""
    _name = 'sale.email.type'
    _description = "Email Type"
    _order = 'direction, sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    direction = fields.Selection(
        [('in', "From Customers"), ('out', "From Us")], required=True, default='in',
    )
    description = fields.Text(translate=True, help="What this email is for.")

    # ---- From customers ----
    rules = fields.Text(
        help="One rule per line. A rule is a word or phrase, or several joined with +, "
             "which must all appear: 'follow up + quotation'. Upper and lower case, and "
             "dashes, don't matter.\n"
             "The email gets the type with the best rule: each word of the rule counts 2 "
             "in the subject and 1 in the message, so rules with more words, and words "
             "in the subject, win. On a tie, the type higher in the list wins.",
    )
    responsible = fields.Selection(
        [('salesperson', "The customer's salesperson"), ('role', "A role")],
        string="Handled By", default='salesperson',
    )
    role_id = fields.Many2one(
        'sale.flow.role', string="Role", ondelete='restrict',
        help="A role: the sales team's person for this role handles the email. The "
             "customer's salesperson: this role handles it when the customer has no "
             "salesperson (empty: the sales team's role for unsorted emails).",
    )
    activity_summary = fields.Char(
        string="Activity", translate=True,
        help="What the person is asked to do, e.g. 'Send the SDS'. An email of ours to "
             "colleagues gives each of them this activity on the record, e.g. 'Approve the "
             "credit note': To Roles and To People say who they are.",
    )
    notify_role_ids = fields.Many2many(
        'sale.flow.role', 'sale_email_type_notify_role_rel', 'type_id', 'role_id',
        string="Also Notify", help="The team's people with these roles follow the email.",
    )
    create_opportunity = fields.Boolean(
        string="Creates an Opportunity",
        help="An email of this type creates an opportunity in CRM for the person who handles "
             "it, with the email and its files. Its quotation is made from the opportunity.",
    )
    link_opportunity = fields.Boolean(
        string="Follows Up an Opportunity",
        help="An email of this type that names no quotation is linked to the customer's open "
             "opportunity and its quotation, and logged in their history. When the customer "
             "has several open opportunities: the one named in the email's subject, or none "
             "(choose it on the email).",
    )
    keep_on_customer = fields.Boolean(
        string="Kept on the Customer",
        help="An email of this type is also logged on the customer's record, with its files: "
             "registration certificates and other documents the customer sends are kept there.",
    )
    email_count = fields.Integer(compute='_compute_email_count', string="Emails")

    # ---- From us ----
    res_model = fields.Selection(SEND_MODELS, string="Sent From")
    template_id = fields.Many2one(
        'mail.template', string="Template", ondelete='restrict',
        domain="[('model', '=', res_model)]",
    )
    send_to = fields.Selection(
        [('customer', "The customer"), ('colleagues', "Colleagues (internal note)")],
        string="Sent To", default='customer',
        help="The customer: an email from the usual email window.\n"
             "Colleagues: an internal note emailed to them. The customer never sees it.",
    )
    recipient_role_ids = fields.Many2many(
        'sale.flow.role', 'sale_email_type_recipient_role_rel', 'type_id', 'role_id',
        string="To Roles", help="The sales team's people with these roles get the email.",
    )
    recipient_user_ids = fields.Many2many(
        'res.users', 'sale_email_type_recipient_user_rel', 'type_id', 'user_id',
        string="To People", domain=[('share', '=', False)],
        help="These people get the email as well, whatever their role: one person or several.",
    )
    attach_documents = fields.Boolean(
        string="Attach the Documents",
        help="From a quotation: the customer's PO. From a customer email: the email's attachments.",
    )
    use_send_button = fields.Boolean(
        string="Use the Quotation's Send Button",
        help="Sent like the quotation's Send button: only at the steps that allow it, with "
             "the copy to roles and the quotation PDF, and it moves the quotation on.",
    )
    sent_count = fields.Integer(compute='_compute_sent_count', string="Sent")

    def _compute_email_count(self):
        counts = dict(self.env['sale.email']._read_group(
            [('type_id', 'in', self.ids)], ['type_id'], ['__count'],
        ))
        for email_type in self:
            email_type.email_count = counts.get(email_type, 0)

    def _compute_sent_count(self):
        counts = dict(self.env['mail.message']._read_group(
            [('sale_email_type_id', 'in', self.ids)], ['sale_email_type_id'], ['__count'],
        ))
        for email_type in self:
            email_type.sent_count = counts.get(email_type, 0)

    # ------------------------------------------------------------------
    # Checks
    # ------------------------------------------------------------------

    @api.constrains('direction', 'responsible', 'role_id')
    def _check_role(self):
        for email_type in self:
            if email_type.direction == 'in' and email_type.responsible == 'role' and not email_type.role_id:
                raise ValidationError(_("Choose the role that handles %(type)s emails.", type=email_type.name))

    @api.constrains('direction', 'res_model', 'template_id', 'use_send_button', 'send_to')
    def _check_outgoing(self):
        for email_type in self.filtered(lambda t: t.direction == 'out'):
            if not email_type.res_model:
                raise ValidationError(_("Choose where %(type)s is sent from.", type=email_type.name))
            if email_type.use_send_button:
                if email_type.res_model != 'sale.order' or email_type.send_to != 'customer':
                    raise ValidationError(_(
                        "%(type)s: only a quotation sent to the customer uses the quotation's Send button.",
                        type=email_type.name,
                    ))
                continue
            if not email_type.template_id:
                raise ValidationError(_("Choose the template of %(type)s.", type=email_type.name))
            if email_type.template_id.model != email_type.res_model:
                raise ValidationError(_(
                    "The template of %(type)s must be a template for %(model)s.",
                    type=email_type.name,
                    model=dict(self._fields['res_model']._description_selection(self.env))[email_type.res_model],
                ))

    # ------------------------------------------------------------------
    # Sorting customer emails
    # ------------------------------------------------------------------

    def _sale_email_rules(self):
        """[(rule as written, [normalized terms])] of the type's rules."""
        self.ensure_one()
        rules = []
        for line in (self.rules or '').splitlines():
            terms = [normalize(term) for term in line.split('+')]
            terms = [term for term in terms if term]
            if terms and not line.strip().startswith('#'):
                rules.append((line.strip(), terms))
        return rules

    @api.model
    def _sale_email_sort(self, subject, text):
        """The type of a customer email from its subject and text, by the types'
        rules, and the rule that matched: (type, rule) or (empty, '')."""
        subject, text = normalize(subject), normalize(f"{subject}\n{text}")
        best, best_score, best_rule = self.browse(), 0, ''
        for email_type in self.search([('direction', '=', 'in')]):
            for rule, terms in email_type._sale_email_rules():
                if not all(contains(text, term) for term in terms):
                    continue
                # Each word counts 2 in the subject, 1 in the message.
                in_subject = [contains(subject, term) for term in terms]
                score = sum(2 if found else 1 for found in in_subject)
                if score > best_score:
                    where = (
                        _("in the subject") if all(in_subject)
                        else _("in the subject and message") if any(in_subject)
                        else _("in the message")
                    )
                    best, best_score, best_rule = email_type, score, f"{rule} ({where})"
        return best, best_rule

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def action_view_sale_emails(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('sale_email.sale_email_action')
        # Opens on this type's mailbox; the other mailboxes are a click away.
        action['context'] = {'default_type_id': self.id, 'searchpanel_default_type_id': self.id}
        return action

    def action_view_sent(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('sale_email.sale_email_sent_action')
        action['context'] = {'searchpanel_default_sale_email_type_id': self.id}
        return action
