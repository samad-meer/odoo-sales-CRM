{
    'name': 'Sales Emails',
    'version': '20.0.2.1.0',
    'category': 'Sales/Sales',
    'summary': 'Customer emails sorted by type into mailboxes, and sales emails sent by type from templates',
    'description': """
Customer emails and sales emails by type, on top of Sales Flows.

Customer emails (Sales > Emails > Customer Emails): an email sent to a sales team's
address is sorted into a type by rules, given to the person who handles that type, and
linked to its customer, opportunity, quotation and invoice. Each type is a mailbox, and
the history of a quotation shows what the customer wrote about it. An email of a type
that creates an opportunity (a request for quotation) becomes an opportunity in CRM for
the customer's salesperson, who makes the quotation from it. A type can also follow up
the customer's open opportunity, or be kept on the customer's record with its files.

Our emails (Send Sales Email, on quotations, customers, invoices and customer emails)
are sent by type, from templates: to the customer, or to colleagues as an internal note,
with an activity when they are asked to do something, such as approving a credit note.
Sales > Emails > Sent Emails lists them, with a mailbox per type. Follow-ups are scheduled
as activities on the customer or the invoice, which offer their email when they are due.

The types, their rules, who handles them and their templates are set up under Sales >
Configuration > Sales Flows and Roles. The module installs starting types and templates,
and a Sales Announcements channel in Discuss.
""",
    'author': 'Samad',
    'license': 'LGPL-3',
    'depends': ['sale_flow'],
    'data': [
        'security/ir.access.csv',
        'data/mail_template_data.xml',
        'data/mail_activity_type_data.xml',
        'data/sale_email_type_data.xml',
        'data/crm_team_data.xml',
        'data/discuss_channel_data.xml',
        'wizard/sale_email_send_views.xml',
        'views/sale_email_views.xml',
        'views/sale_email_type_views.xml',
        'views/mail_message_views.xml',
        'views/res_partner_views.xml',
        'views/crm_lead_views.xml',
        'views/account_move_views.xml',
        'views/sale_order_views.xml',
        'views/crm_team_views.xml',
        'views/sale_email_menus.xml',
    ],
    'installable': True,
    'application': False,
}
