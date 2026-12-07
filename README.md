# Sedres Sales (Odoo 20)

Odoo 20 module `sedres_sales` for Sedres Chemicals Solutions. It adds configurable
sales flows with role-based access on top of Odoo Sales and CRM. Roles, steps and
buttons are all records in the database, so an admin changes the process from the
screens, without code. On install it sets up the Sedres RFQ and PO process as the
starting flow.

Version 1.1 adds the sales emails. Incoming customer emails are sorted into the 12
types, assigned and linked to their quotation and invoice. All 20 email types
Sedres sends have a template and a Send Sales Email button.

Version 1.2 adds Arabic. English is the default, and each user switches between
English and Arabic in one click (see Languages below).

Version 1.3 follows the scope for RFQs: an RFQ email creates an opportunity in CRM,
the quotation is made from the opportunity, and the opportunity's stage follows the
quotation's steps (see The RFQ in CRM below). Customer Emails and Sent Emails have
a mailbox per type.

Version 1.4 adds the Sales Dashboard (RFQ status, pending approvals, PO pipeline),
sends credit note requests to their approver, and follows the scope for
announcements (a Discuss channel) and personnel matters (outside sales): Sedres
now sends 18 sales email types.

## What an admin configures

All of this is under **Sales → Configuration → Sales Flows and Roles**.

**Sales Roles** (managed by users with the Access Rights admin right). A role is a
real Odoo access group, created with the role. Each role has:

- its **users** (also editable on the user form, under Access Rights → Sales Roles);
- the **access rights** it grants, e.g. Sales / User: Own Documents Only or All
  Documents;
- the **menus** it opens;
- in debug mode, its own **model access** rules.

A person can hold several roles.

Give each user a **Timezone** (user form → Preferences, e.g. Asia/Riyadh). Activities
are due "today" where their user is: without one, an email that arrives after
midnight is due the day before.

**Sales Flows** (managed by Sales administrators). A flow has:

- **Steps:** name and order; who does each step (the quotation's salesperson, a
  role, or nobody while waiting for the customer); the activity that person gets;
  the instructions shown on the quotation; whether the quotation can be emailed at
  that step, and which step it moves to once emailed; folded in the step bar; final.
- **Buttons**, which move a quotation from some steps to another:
  - **Who can use it:** the quotation's salesperson, and/or some roles.
  - **What it checks:** products on the quotation, approved prices, the
    customer's PO number, the PO document.
  - **What it does:** move only, approve the prices, confirm the order, or email
    the customer with a template. It can also ask for a reason.
  - **Routing:** "if prices need approval, go to" another step.
  - **Only When:** a filter on the quotation, for example amount above a limit.
- **Flow options:** check prices against the price list (and whether products not
  in the price list need approval), and which roles get a copy when the quotation
  is emailed.

**Sales Teams**, Sales Flow tab: the team's flow, and the person for each role.
When a team has no one set for a role and the role has a single user, that user
is used. The same tab has the team's **customer email address** (for example
`sales@` your email domain) and the role that gets emails no rule sorts (the Sales
Admin by default).

**Customer Email Types** (Sales administrators): the 12 kinds of email customers
send (RFQ, SDS, COA, TDS, complaint, GRN and the rest). Each has:

- its **rules**: one per line, words separated by `+` must all be in the email,
  for example `grn + approval`. Rules are matched as whole words, case ignored,
  English and Arabic. Words in the subject count double, and the best match wins;
- **who handles it**: the customer's salesperson, or a role (Sales Admin for SDS,
  COA, TDS, deliveries, invoices, GRN and customer details). The fallback role is
  used when the customer has no salesperson;
- the **activity** the handler gets, roles that are told (the Sales Manager for
  complaints), and whether the email **creates an opportunity** (RFQ).

**Flow steps** have an **Opportunity Stage**: when a quotation reaches the step,
its opportunity moves to that stage.

**Outgoing Email Types** (Sales administrators): the 18 kinds of sales email
Sedres sends. Each has the document it is sent from (quotation, customer, invoice or
customer email), its template, and whether it goes **to the customer** (the usual
email window, with the template) or **to colleagues** (an internal note emailed to
the roles set on the type, such as the Sales Admin for PO for Processing). A type
to colleagues can also give each of them an **Activity**: Request for CN goes to the
approver, the Sales Manager by default, with the activity "Approve the credit note".
The templates are under Settings → Technical → Email Templates; internal ones are
named "Sedres (internal): …".

Announcements and Personnel Matters are not sales emails, as in the scope.
Announcements are posted in the **Sales Announcements** channel (Discuss), which
every sales user is in. Personnel matters stay outside the sales workflow.

**Flow steps** also have a **Process** (RFQ or Purchase Order) and **Approval**: they
place the step's quotations on the Sales Dashboard.

## What users see

- The quotation shows a step bar, who it is waiting for, and the step's instructions.
- Its buttons are built from the flow, and each person sees only the ones they
  may use. The server checks every button again when it is clicked.
- Each move marks the previous activity done, gives the next person an activity,
  and is recorded in the **Step History** (Sales Steps tab). Step History follows
  quotation access: a rep sees only the history of their own quotations.
- **Sales → Orders → Waiting for Me** lists what is waiting for the user or for
  their role.
- If a flow has a button that confirms the order, the usual Confirm button is
  hidden and blocked. The Send button only works at steps that allow emailing.
- Teams without a flow work as standard Odoo.

**Customer emails** (Sales → Emails → Customer Emails):

- **Mailboxes:** on the left, one mailbox per customer email type (the 12 types),
  with its number of emails. A mailbox lists all its emails: to do in bold, done
  in grey. Filter with To Do, Done or My Emails. Each email keeps its history in
  the chatter: the customer's email, replies, notes and activities. A type's
  **Emails** button (Customer Email Types) opens its mailbox.
- An email to a team's address becomes a customer email. It is sorted into a type
  (the form shows the rule that matched), and its customer is found from the
  sender. Its quotation, order and invoice are found from the numbers in it: our
  number, the customer's PO or RFQ number, an invoice or delivery number. Their
  chatter gets the email and the customer's replies as internal notes, so a
  quotation's history shows what the customer wrote about it.
- It goes to its handler, who gets an activity. **My Emails** shows the emails
  assigned to the user and those waiting for their role. A rep with "Own Documents
  Only" sees only emails assigned to them or to no one, and the emails of their
  own customers and quotations.
- Emails forwarded by a colleague are filed under the forwarded email's sender.
  A customer's reply to a done email reopens it.
- An **RFQ email creates an opportunity** (see The RFQ in CRM below), and the email
  is done: the work goes on in the opportunity.
- Changing the type or the customer by hand assigns the email again; sorting it as
  an RFQ by hand creates its opportunity. **Sort Again** applies changed rules.
- Customers, opportunities, quotations and invoices have a **Customer Emails**
  smart button.

**The RFQ in CRM** (as in the scope):

1. The RFQ email arrives on the team's address and creates an **opportunity** for
   the customer's salesperson, with the email and its files, and an activity
   "Create the quotation and give the item codes". A new customer's opportunity
   keeps the sender's name and address; an unknown customer's RFQ goes to the
   Sales Admin, who refers it by changing the opportunity's salesperson (the
   activity goes with it).
2. The salesperson clicks **New Quotation** on the opportunity (standard Odoo). The
   quotation gets the RFQ email and its files, starts the sales flow at Item Codes,
   and the opportunity's activity is done.
3. The opportunity follows the quotation: **New RFQ → Quotation in Preparation →
   Quotation Sent → PO Received → Won**. The standard stages New, Qualified and
   Proposition are renamed; PO Received is added (CRM → Configuration → Stages).
4. Follow-ups that reply to the RFQ, or name the quotation, are logged on the
   opportunity too.

**Sending** (Send Sales Email, in the Actions menu of a quotation, customer or
invoice, and on a customer email): choose the email type. Customer emails open the
email window with the template filled in. "Sending Quotation" uses the quotation's
own Send button, so it follows the flow. Emails to colleagues open with the
recipients, text and documents (the PO, or the customer's attachments) ready.
**Sales → Emails → Sent Emails** lists everything sent this way, with a mailbox
on the left for each of the 18 types.

**Sales → Dashboard** (a standard Odoo board) shows the opportunities by CRM stage,
the RFQ status (quotations by step), the pending approvals (price and SO approvals,
and who they wait for) and the PO pipeline (orders by step). A bar opens its
quotations. Reps see their own quotations; the other roles see all. Each user can
rearrange, fold or close the panels for themselves.

## Languages

- **English by default:** new users and new customers get English. An admin can
  change this default in debug mode, under Settings → Technical → Actions →
  User-defined Defaults (Contact, Language).
- **Arabic:** installed with the module, with the Arabic of Odoo itself and of
  every screen, step, button, role, email type and email template of this module.
  Arabic screens read right to left.
- **The switch:** the top bar shows **العربية** for English users and **English**
  for Arabic users. One click changes the user's language and reloads the page.
  Users can also change it in My Preferences.
- **Emails to customers** use the customer's language (Language on the customer
  form): Arabic emails read right to left. **Emails to colleagues** use the
  sender's language.
- **Server requirement:** Arabic needs `rtlcss` on the Odoo server, which turns
  the styles right to left: install Node.js, then `npm install -g rtlcss`. Without
  it, Arabic text shows in a left-to-right layout.
- **Translations** are in `addons/sedres_sales/i18n/ar.po`. After adding texts,
  export the template and translate the new entries:
  `$PY $BIN i18n export -c odoo.conf -d sedres_test sedres_sales` (writes
  `i18n/sedres_sales.pot`). A test fails while a text has no Arabic.

## The starting flow (RFQ to Sales Order)

| Step | Done by | Buttons |
|---|---|---|
| Item Codes | salesperson | Item Codes Ready (salesperson, Sales Admin) |
| Pricing | Sales Admin | Submit for Check → Rep Check, or Price Approval if prices need it |
| Price Approval | Marketing Manager | Approve Prices · Send Back |
| Rep Check | salesperson | Checked, Ready to Send · Send Back |
| Ready to Send | salesperson | Send (Sales Admin in Cc) → Sent to Customer · PO Received · Revise |
| Sent to Customer | customer | PO Received (needs the PO number) · Revise |
| PO Check / PO Clarification | salesperson | Go Signal · Ask Customer to Clarify (email) · Revise |
| Go Signal | Sales Admin | Generate SO · Revise |
| SO Approval | Sales Manager | Approve SO (confirms the order) · Send Back |
| Approved | — | — |

## Running it locally

```bash
cp odoo.conf.example odoo.conf   # then set the database and admin passwords
export TZ=UTC MSYS_NO_PATHCONV=1   # Windows / Git Bash
PY=F:/samad/rental-mangement-odoo/.venv/Scripts/python.exe
BIN=F:/samad/rental-mangement-odoo/odoo/odoo-bin

# Dev database with demo data (users khalid, omar, noura, faisal, hassan; password in scripts/demo_data.py)
$PY $BIN -c odoo.conf -d sedres_dev -i sedres_sales --stop-after-init
$PY $BIN shell -c odoo.conf -d sedres_dev --no-http < scripts/demo_data.py
$PY $BIN shell -c odoo.conf -d sedres_dev --no-http < scripts/demo_emails.py
$PY $BIN -c odoo.conf          # http://localhost:8072

# After changing the module: update it (-u) in an existing database
$PY $BIN -c odoo.conf -d sedres_dev -u sedres_sales --stop-after-init

# Tests (a separate database; -i the first time, -u after)
$PY $BIN -c odoo.conf -d sedres_test --db-filter=.* -i sedres_sales \
    --test-enable --test-tags /sedres_sales --stop-after-init
```

`PY` above is the Python environment shared with the rental project. To make one
for this project instead, run `python -m venv .venv`, then
`.venv/Scripts/python.exe -m pip install -r requirements.txt`, and point `PY` to
it. `requirements.txt` is Odoo 20's own list plus what the browser tests need.

`scripts/demo_emails.py` receives nine sample customer emails through the mail
gateway (English and Arabic), so they are sorted, assigned and linked as real ones
would be.

To receive real email, set an email domain (Settings → General Settings → Emails)
and the team's address, and point that domain's mail to Odoo. Or add an incoming
mail server (Settings → Technical → Incoming Mail Servers) that creates Customer
Emails.

- `tests/test_sedres_flow.py` covers:
  - the starting flow, its roles, price approval, emailing and PO clarification;
  - Send Back and Revise;
  - an admin adding a role, a step and a button;
  - roles assigned on the user form;
  - button conditions, a flow without an approval button, and the setup checks.
- `tests/test_sedres_email.py` covers:
  - sorting into the 12 types, English and Arabic rules, whole words;
  - assignment to the salesperson or role, unsorted emails, an admin adding a type;
  - the mailboxes of Customer Emails and Sent Emails;
  - an RFQ email through the gateway to its opportunity, then the quotation made
    from it, and the opportunity's stages up to Won; unknown senders, forwards,
    replies, links to quotations and invoices, the history in their chatter, and
    access for reps;
  - activities due today in their user's timezone, for an email after midnight;
  - sending: templates from the quotation, the flow's PO clarification, Sending
    Quotation, emails to colleagues, invoice and customer emails, the credit note
    request to its approver, the announcements channel, setup checks.
- `tests/test_sedres_dashboard.py` covers the dashboard's panels and menu, and a
  quotation moving through them as it goes through the flow.
- `tests/test_sedres_language.py` covers English by default, Arabic installed, the
  language switch, Arabic screens and messages, customer emails in the customer's
  language, colleague emails in the sender's, and that every text has its Arabic.
- `tests/test_sedres_ui.py` opens a quotation in Chrome as each role, then the
  setup and email screens, the Send Sales Email window, the Sales Dashboard, and the
  language switch (an Arabic user right to left, then an English user).

## Technical notes

- The buttons are added to the quotation form in `sale.order._get_view`, after the
  hidden field `sedres_transition_ids`. That field holds the buttons the current
  user can use now, and the view cache is cleared when buttons change.
- Changing a team's flow restarts that team's open quotations at the new flow's
  first step.
- Flows, roles, email types, templates and the starting data are `noupdate`, so
  changes made in the database survive module updates. A database installed
  before an update keeps its old template texts.
- Customer emails are the `sedres.email` model (with chatter and activities). The
  team address is a mail alias on that model with the team as default. Emails sent
  with an email type are tagged on the message (`sedres_email_type_id`).

## Next versions

- Email sorting by AI, for emails the rules don't sort.
