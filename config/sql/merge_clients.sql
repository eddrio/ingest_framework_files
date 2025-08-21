MERGE INTO CLIENTS t
USING (
  SELECT
    policy_number,
    first_name,
    last_name,
    place_of_birth,
    phone_number,
    date_of_birth,
    policy_amount,
    policy_start,
    policy_end,
    md_user_load,
    md_origin,
    md_hash
  FROM {staging_table}
) s
ON (t.policy_number = s.policy_number)

WHEN MATCHED THEN
  UPDATE SET
    t.first_name       = s.first_name,
    t.last_name        = s.last_name,
    t.place_of_birth   = s.place_of_birth,
    t.phone_number     = s.phone_number,
    t.date_of_birth    = s.date_of_birth,
    t.policy_amount    = s.policy_amount,
    t.policy_start     = s.policy_start,
    t.policy_end       = s.policy_end,
    t.md_user_load     = s.md_user_load,
    t.md_origin        = s.md_origin,
    t.md_hash          = s.md_hash,
    t.md_is_processed  = 0,
    t.md_is_processing = 0,
    t.md_is_del        = 0
  -- Solo actualiza si cambió el hash (evita updates innecesarios)
  WHERE NVL(t.md_hash, 'Ø') <> NVL(s.md_hash, 'Ø')

WHEN NOT MATCHED THEN
  INSERT (
    client_pk,
    policy_number,
    first_name,
    last_name,
    place_of_birth,
    phone_number,
    date_of_birth,
    policy_amount,
    policy_start,
    policy_end,
    md_user_load,
    md_origin,
    md_hash
  )
  VALUES (
    CLIENT_PK_SEQ.NEXTVAL,
    s.policy_number,
    s.first_name,
    s.last_name,
    s.place_of_birth,
    s.phone_number,
    s.date_of_birth,
    s.policy_amount,
    s.policy_start,
    s.policy_end,
    s.md_user_load,
    s.md_origin,
    s.md_hash
  )