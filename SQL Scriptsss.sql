use creditlens;
CREATE TABLE application_data (
  app_id                   VARCHAR(20) NOT NULL PRIMARY KEY,   -- e.g. app_001

  -- salary slip
  slip_employer            VARCHAR(150),
  slip_pay_month           VARCHAR(20),
  slip_employee_name       VARCHAR(150),
  slip_pan                 VARCHAR(10),
  slip_account_no          VARCHAR(20),
  slip_basic               DECIMAL(14,2),
  slip_hra                 DECIMAL(14,2),
  slip_special_allowance   DECIMAL(14,2),
  slip_gross_earnings      DECIMAL(14,2),
  slip_pf                  DECIMAL(14,2),
  slip_income_tax          DECIMAL(14,2),
  slip_total_deductions    DECIMAL(14,2),
  slip_net_salary          DECIMAL(14,2),

  -- bank statement
  bank_name                VARCHAR(100),
  bank_account_holder      VARCHAR(150),
  bank_account_no          VARCHAR(20),
  bank_ifsc                VARCHAR(11),
  bank_period_start        DATE,
  bank_period_end          DATE,
  bank_opening_balance     DECIMAL(14,2),
  bank_closing_balance     DECIMAL(14,2),
  bank_salary_credit       DECIMAL(14,2),

  -- ID proof
  id_name                  VARCHAR(150),
  id_father_name           VARCHAR(150),
  id_dob                   DATE,
  id_pan                   VARCHAR(10),
  id_address               VARCHAR(500),

  -- address proof
  addr_name                VARCHAR(150),
  addr_address             VARCHAR(500),
  addr_issued_on           DATE,

  created_at               TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE application_data_scanned LIKE application_data;
ALTER TABLE application_data_scanned
  MODIFY slip_pan VARCHAR(30),
  MODIFY slip_account_no VARCHAR(30),
  MODIFY bank_account_no VARCHAR(30),
  MODIFY bank_ifsc VARCHAR(30),
  MODIFY id_pan VARCHAR(30);
  
  DROP TABLE IF EXISTS extracted_fields;
DROP TABLE IF EXISTS documents;
DROP TABLE IF EXISTS applications;
DROP TABLE IF EXISTS applicants;
SHOW TABLES;

SELECT COUNT(*) FROM application_data;
SELECT * FROM application_data ;