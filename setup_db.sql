CREATE DATABASE IF NOT EXISTS baas_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE baas_db;

INSERT INTO baas_platform_bank (name, ifsc_prefix, is_active, created_at)
VALUES
  ('State Bank of India', 'SBIN', 1, NOW()),
  ('HDFC Bank', 'HDFC', 1, NOW()),
  ('ICICI Bank', 'ICIC', 1, NOW()),
  ('Axis Bank', 'UTIB', 1, NOW());
