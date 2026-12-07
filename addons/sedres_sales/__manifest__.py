{
    'name': 'Sedres Sales Steps',
    'version': '20.0.1.4.0',
    'category': 'Sales/Sales',
    'summary': 'Configurable sales flows with role-based steps, and customer emails sorted by type',
    'description': """
Sales flows for Sedres Chemicals Solutions, on top of Odoo Sales and CRM.

Everything is set up in the database, under Sales > Configuration > Sales Flows and Roles:

* Sales Roles: each role has its users, its access rights and its menus
* Sales Flows: the steps a quotation goes through, who does each step, and the buttons
  that move it on (who can use them, what they check, what they do)
* Sales Teams: each team chooses its flow, the person for each role and its customer
  emails address

Each step gives the person who does it an activity, and "Waiting for Me" lists the
quotations and orders waiting for the current user. The module installs the Sedres
process (RFQ to Sales Order) as the starting flow.

Customer emails (Sales > Emails) are sorted into types by rules, given to the person
who handles them, and linked to the customer, opportunity, quotation and invoice. An
RFQ email creates an opportunity in CRM for the customer's salesperson, who makes the
quotation from it; the opportunity's stage follows the quotation's steps. Our own
emails are sent by type, from templates, with Send Sales Email. A credit note request
goes to its approver as an activity, and announcements are posted in the Sales
Announcements channel (Discuss).

Sales > Dashboard shows the RFQ status, the pending approvals and the PO pipeline.

English by default, and Arabic: the module installs Arabic with its translations, and
each user changes language in one click from the top bar.
""",
    'author': 'Samad',
    'license': 'LGPL-3',
    'depends': ['sale_management', 'sale_crm', 'board'],
    'data': [
        'security/ir.access.csv',
        'data/res_lang_data.xml',
        'data/sedres_role_data.xml',
        'data/mail_activity_type_data.xml',
        'data/mail_template_data.xml',
        'data/sedres_email_type_data.xml',
        'data/sedres_flow_data.xml',
        'data/crm_stage_data.xml',
        'data/crm_team_data.xml',
        'data/discuss_channel_data.xml',
        'wizard/sedres_step_reason_views.xml',
        'views/sedres_role_views.xml',
        'views/sedres_flow_views.xml',
        'views/crm_team_views.xml',
        'views/res_users_views.xml',
        'views/sale_order_views.xml',
        'views/sedres_email_views.xml',
        'views/sedres_email_link_views.xml',
        'views/sedres_dashboard_views.xml',
        'views/sedres_menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sedres_sales/static/src/**/*',
        ],
    },
    'installable': True,
    'application': False,
}
