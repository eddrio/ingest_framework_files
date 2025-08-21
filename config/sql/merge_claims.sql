MERGE INTO CLAIMS t
USING (
  SELECT
    poliza,
    first_name,
    last_name,
    claim_date,
    claim_amount,
    place_of_loss,
    phone_number,
    md_user_load,
    md_origin,
    md_hash
  FROM {staging_table}
) s
ON (t.poliza = s.poliza)

WHEN MATCHED THEN
  UPDATE SET
    t.first_name       = s.first_name,
    t.last_name        = s.last_name,
    t.claim_date       = s.claim_date,
    t.claim_amount     = s.claim_amount,
    t.place_of_loss    = s.place_of_loss,
    t.phone_number     = s.phone_number,
    t.md_user_load     = s.md_user_load,
    t.md_origin        = s.md_origin,
    t.md_hash          = s.md_hash,
    t.md_is_processed  = 0,
    t.md_is_processing = 0,
    t.md_is_del        = NVL(t.md_is_del, 0)
  -- Solo actualiza si cambió el hash (si ambos son NULL, NO actualiza).
  WHERE NVL(t.md_hash, '~') <> NVL(s.md_hash, '~')

WHEN NOT MATCHED THEN
  INSERT (
    claims_pk, poliza, first_name, last_name, claim_date, claim_amount,
    place_of_loss, phone_number, md_user_load, md_origin, md_hash
  )
  VALUES (
    claims_pk_seq.NEXTVAL, s.poliza, s.first_name, s.last_name, s.claim_date, s.claim_amount,
    s.place_of_loss, s.phone_number, s.md_user_load, s.md_origin, s.md_hash
  );
