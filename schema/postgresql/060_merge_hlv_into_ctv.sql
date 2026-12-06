-- Fold trainer accounts into collaborator (ctv). Plans and private
-- exercises stay attached by user_id. Each ctv gets a promo row; the
-- code stays empty until an admin assigns one.

UPDATE users SET role = 'ctv' WHERE role IN ('hlv', 'trainer');

INSERT INTO collaborator_promos (user_id, code, discount_percent, created_at)
SELECT u.id, NULL, 10, NOW()
FROM users u
WHERE u.role = 'ctv'
  AND NOT EXISTS (
    SELECT 1 FROM collaborator_promos p WHERE p.user_id = u.id
  );
