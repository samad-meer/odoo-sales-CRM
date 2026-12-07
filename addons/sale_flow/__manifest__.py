{
    'name': 'Sales Flows',
    'version': '20.0.2.0.0',
    'category': 'Sales/Sales',
    'summary': 'Configurable quotation steps with roles, price and order approvals, and a sales dashboard',
    'description': """
Configurable sales flows, on top of Odoo Sales and CRM.

Everything is set up in the database, under Sales > Configuration > Sales Flows and Roles:

* Sales Roles: each role has its users, its access rights and its menus
* Sales Flows: the steps a quotation goes through, who does each step, and the buttons
  that move it on (who can use them, what they check, what they do)
* Sales Teams: each team chooses its flow and the person for each role

Each step gives the person who does it an activity, and "Waiting for Me" lists the
quotations and orders waiting for the current user. A flow can check the prices against
the price list and send the others for approval, and replace the Confirm button with an
approval step.

The opportunity of a quotation follows its steps: each step can move it to a CRM stage.
Sales > Dashboard shows the opportunities by stage, the quotations by step, the pending
approvals and the order pipeline.

The module installs a starting flow, from the customer's request for quotation to the
approved sales order, with four roles. Change it, or add flows, from the screens.
""",
    'author': 'Samad',
    'license': 'LGPL-3',
    'depends': ['sale_management', 'sale_crm', 'board'],
    'data': [
        'security/ir.access.csv',
        'data/sale_flow_role_data.xml',
        'data/mail_activity_type_data.xml',
        'data/mail_template_data.xml',
        'data/sale_flow_data.xml',
        'data/crm_stage_data.xml',
        'data/crm_team_data.xml',
        'wizard/sale_flow_reason_views.xml',
        'views/sale_flow_role_views.xml',
        'views/sale_flow_views.xml',
        'views/crm_team_views.xml',
        'views/res_users_views.xml',
        'views/sale_order_views.xml',
        'views/sale_flow_dashboard_views.xml',
        'views/sale_flow_menus.xml',
    ],
    'installable': True,
    'application': False,
}
