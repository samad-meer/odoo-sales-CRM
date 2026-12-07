"""Demo data for a local sales_dev database: users for the four roles of the starting
flow, chemical products, a price list and quotations waiting at different steps.

Run once, after installing sale_flow:

    python odoo-bin shell -c odoo.conf -d sales_dev --no-http < scripts/demo_data.py

Every demo user's password is DEMO_PASSWORD. For a local test database only.
"""
from odoo import Command

DEMO_PASSWORD = 'Demo2026!'
# The demo records' external ids: not an add-on, so that updating one leaves them alone.
DEMO = 'sales_demo'

ref = env.ref  # noqa: F821  (env is given by odoo-bin shell)
if ref(f'{DEMO}.rep_khalid', raise_if_not_found=False):
    raise SystemExit("Demo data is already in this database.")


def xmlid(record, name):
    env['ir.model.data'].create({  # noqa: F821
        'module': DEMO, 'name': name, 'model': record._name,
        'res_id': record.id, 'noupdate': True,
    })
    return record


# Company: Saudi Riyal, before any document uses the currency.
company = env.company  # noqa: F821
sar = ref('base.SAR')
sar.active = True
if company.currency_id != sar:
    company.currency_id = sar
company.country_id = ref('base.sa')
env['product.pricelist'].search([]).currency_id = sar  # noqa: F821

# Users, one per role (a real user can hold several roles).
Users = env['res.users'].with_context(no_reset_password=True)  # noqa: F821
users = {}
for key, name, login, role in [
    ('rep_khalid', "Khalid Rahman", 'khalid', 'role_sales_rep'),
    ('rep_omar', "Omar Haddad", 'omar', 'role_sales_rep'),
    ('admin_noura', "Noura Saleh", 'noura', 'role_sales_admin'),
    ('marketing_faisal', "Faisal Qasim", 'faisal', 'role_marketing_manager'),
    ('manager_hassan', "Hassan Jaber", 'hassan', 'role_sales_manager'),
]:
    users[key] = xmlid(Users.create({
        'name': name,
        'login': login,
        'password': DEMO_PASSWORD,
        'email': f'{login}@sales-demo.example',
        'group_ids': [Command.set([ref('base.group_user').id])],
    }), key)
    users[key].sale_flow_role_ids = ref(f'sale_flow.{role}')

team = ref('sales_team.team_sales_department')
team.write({
    'sale_flow_id': ref('sale_flow.flow_rfq_to_sale_order').id,
    'sale_flow_role_user_ids': [
        Command.create({'role_id': ref(f'sale_flow.{role}').id, 'user_id': users[key].id})
        for role, key in [
            ('role_sales_admin', 'admin_noura'),
            ('role_marketing_manager', 'marketing_faisal'),
            ('role_sales_manager', 'manager_hassan'),
        ]
    ],
    'member_ids': [Command.link(users['rep_khalid'].id), Command.link(users['rep_omar'].id)],
})

# Products with item codes, and the price list.
Product = env['product.product']  # noqa: F821
products = {}
for code, name, price in [
    ('IPA-99-200L', "Isopropyl Alcohol 99%, 200 L drum", 1150.0),
    ('NAOH-FL-25', "Caustic Soda Flakes 99%, 25 kg bag", 95.0),
    ('NAOCL-12-1T', "Sodium Hypochlorite 12%, 1000 L IBC", 1400.0),
    ('HCL-33-30L', "Hydrochloric Acid 33%, 30 L can", 60.0),
    ('CITR-MH-25', "Citric Acid Monohydrate, 25 kg bag", 210.0),
    ('GLY-99-250', "Glycerine 99.5% USP, 250 kg drum", 1650.0),
]:
    products[code] = Product.create({
        'name': name, 'default_code': code, 'list_price': price, 'type': 'consu',
        'sale_ok': True, 'purchase_ok': True,
    })

pricelist = xmlid(env['product.pricelist'].create({  # noqa: F821
    'name': "Price List 2026",
    'currency_id': sar.id,
    'item_ids': [
        Command.create({
            'applied_on': '0_product_variant', 'product_id': products[code].id,
            'compute_price': 'fixed', 'fixed_price': price,
        })
        for code, price in [
            ('IPA-99-200L', 1080.0), ('NAOH-FL-25', 88.0), ('NAOCL-12-1T', 1320.0),
            ('HCL-33-30L', 55.0), ('CITR-MH-25', 195.0),
        ]
        # GLY-99-250 is not in the price list: it needs the Marketing Manager.
    ],
}), 'pricelist_2026')

Partner = env['res.partner']  # noqa: F821
customers = [
    Partner.create({
        'name': name, 'is_company': True, 'email': email, 'country_id': ref('base.sa').id,
        'city': city, 'property_product_pricelist': pricelist.id,
    })
    for name, email, city in [
        ("Gulf Coatings Factory", 'purchasing@gulfcoatings-demo.example', "Dammam"),
        ("Najd Water Treatment Co.", 'procurement@najdwater-demo.example', "Riyadh"),
        ("Red Sea Cleaning Products", 'buyer@redseaclean-demo.example', "Jeddah"),
    ]
]


def quotation(customer, rep, lines, origin):
    return env['sale.order'].with_user(rep).create({  # noqa: F821
        'partner_id': customer.id,
        'user_id': rep.id,
        'team_id': team.id,
        'pricelist_id': pricelist.id,
        'origin': origin,
        'order_line': [
            Command.create({'product_id': products[code].id, 'product_uom_qty': qty})
            for code, qty in lines
        ],
    })


def press(order, user, button):
    order.with_user(user).with_context(
        sale_flow_transition_id=ref(f'sale_flow.{button}').id,
    ).action_sale_flow_transition()


def mark_sent(order, rep):
    # As if the rep sent it from the composer, without emailing the demo customer.
    order.with_user(rep).with_context(mark_so_as_sent=True).message_post(
        body="Quotation sent to the customer (demo data).", subtype_xmlid='mail.mt_note',
    )


khalid, omar = users['rep_khalid'], users['rep_omar']
noura, faisal = users['admin_noura'], users['marketing_faisal']

# 1. New RFQ: Khalid adds the item codes.
quotation(customers[0], khalid, [], "RFQ email 2026-12-01")

# 2. Waiting for Noura to prepare it.
q = quotation(customers[1], omar, [('NAOCL-12-1T', 4), ('HCL-33-30L', 40)], "RFQ-NWT-118")
press(q, omar, 'tr_codes_ready')

# 3. Glycerine isn't in the price list: waiting for Faisal.
q = quotation(customers[2], khalid, [('GLY-99-250', 8), ('CITR-MH-25', 60)], "RFQ-RSC-0412")
press(q, khalid, 'tr_codes_ready')
press(q, noura, 'tr_submit')

# 4. Ready for Khalid to send.
q = quotation(customers[0], khalid, [('IPA-99-200L', 10), ('NAOH-FL-25', 100)], "RFQ-GCF-77")
press(q, khalid, 'tr_codes_ready')
press(q, noura, 'tr_submit')
press(q, khalid, 'tr_rep_checked')

# 5. The customer's PO arrived: Omar checks it.
q = quotation(customers[1], omar, [('NAOCL-12-1T', 6)], "RFQ-NWT-109")
press(q, omar, 'tr_codes_ready')
press(q, noura, 'tr_submit')
press(q, omar, 'tr_rep_checked')
mark_sent(q, omar)
q.client_order_ref = 'PO-NWT-55821'
press(q, noura, 'tr_po_received')

# 6. Waiting for Hassan's SO approval.
q = quotation(customers[2], khalid, [('CITR-MH-25', 120), ('NAOH-FL-25', 200)], "RFQ-RSC-0398")
press(q, khalid, 'tr_codes_ready')
press(q, noura, 'tr_submit')
press(q, khalid, 'tr_rep_checked')
mark_sent(q, khalid)
q.client_order_ref = 'PO-RSC-2026-311'
press(q, khalid, 'tr_po_received')
press(q, khalid, 'tr_go_signal')
press(q, noura, 'tr_generate_so')

env.cr.commit()  # noqa: F821
print("Demo data created. Users: khalid, omar, noura, faisal, hassan; password", DEMO_PASSWORD)
