MERGE INTO SALES t
USING (
  SELECT
    sale_id,
    product_name,
    quantity,
    sale_amount,
    sale_date,
    md_user_load,
    md_origin,
    md_hash
  FROM {staging_table}
) s
ON (t.sale_id = s.sale_id)

WHEN MATCHED THEN
  UPDATE SET
    t.product_name      = s.product_name,
    t.quantity          = s.quantity,
    t.sale_amount       = s.sale_amount,
    t.sale_date         = s.sale_date,
    t.md_user_load      = s.md_user_load,
    t.md_origin         = s.md_origin,
    t.md_hash           = s.md_hash,
    t.md_is_processed   = 0,
    t.md_is_processing  = 0,
    t.md_is_del         = NVL(t.md_is_del, 0)
  WHERE NVL(t.md_hash, '#') <> NVL(s.md_hash, '#')   -- solo actualiza si cambió el hash

WHEN NOT MATCHED THEN
  INSERT (
    sales_pk, sale_id, product_name, quantity, sale_amount, sale_date,
    md_user_load, md_origin, md_hash
  )
  VALUES (
    sales_pk_seq.NEXTVAL, s.sale_id, s.product_name, s.quantity, s.sale_amount, s.sale_date,
    s.md_user_load, s.md_origin, s.md_hash
  )
