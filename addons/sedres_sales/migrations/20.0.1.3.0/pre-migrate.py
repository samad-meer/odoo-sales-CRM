def migrate(cr, version):
    """Email types' Creates Quotations became Creates an Opportunity: keep its values."""
    cr.execute("""
        SELECT 1 FROM information_schema.columns
         WHERE table_name = 'sedres_email_type' AND column_name = 'create_quotation'
    """)
    if not cr.fetchone():
        return
    cr.execute("ALTER TABLE sedres_email_type RENAME COLUMN create_quotation TO create_opportunity")
    cr.execute("""
        UPDATE ir_model_fields SET name = 'create_opportunity'
         WHERE model = 'sedres.email.type' AND name = 'create_quotation'
    """)
    cr.execute("""
        UPDATE ir_model_data SET name = 'field_sedres_email_type__create_opportunity'
         WHERE module = 'sedres_sales' AND name = 'field_sedres_email_type__create_quotation'
    """)
