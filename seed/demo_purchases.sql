-- Suppliers, cost prices and VAT payers of the bigger demo data (Database 3.0). Made by
-- seed/make_more_demo_data.py --purchases. Loaded after demo_debts.sql by db.reset_db(); added to a working
-- database by python seed/add_more_demo_data.py --purchases. All names and phones are fictional.

INSERT INTO suppliers (supplier_id, business_id, name, phone, lead_days) VALUES
 (5, 1, 'Clean Pro Astana', '+77017001004', 7),
 (6, 3, 'TechImport KZ', '+77017003001', 10),
 (7, 3, 'Office Print Supply', '+77017003002', 6);

UPDATE products SET cost_price = 18400, supplier_id = 1 WHERE product_id = 101;
UPDATE products SET cost_price = 6180, supplier_id = 1 WHERE product_id = 102;
UPDATE products SET cost_price = 5440, supplier_id = 1 WHERE product_id = 103;
UPDATE products SET cost_price = 7810, supplier_id = 1 WHERE product_id = 104;
UPDATE products SET cost_price = 1850, supplier_id = 1 WHERE product_id = 105;
UPDATE products SET cost_price = NULL, supplier_id = 1 WHERE product_id = 106;
UPDATE products SET cost_price = 3600, supplier_id = 1 WHERE product_id = 107;
UPDATE products SET cost_price = 290, supplier_id = 1 WHERE product_id = 108;
UPDATE products SET cost_price = 2860, supplier_id = 2 WHERE product_id = 109;
UPDATE products SET cost_price = 11000, supplier_id = 2 WHERE product_id = 110;
UPDATE products SET cost_price = 1700, supplier_id = 2 WHERE product_id = 111;
UPDATE products SET cost_price = 6850, supplier_id = 2 WHERE product_id = 112;
UPDATE products SET cost_price = 1520, supplier_id = 2 WHERE product_id = 113;
UPDATE products SET cost_price = 2470, supplier_id = 2 WHERE product_id = 114;
UPDATE products SET cost_price = 1840, supplier_id = 2 WHERE product_id = 115;
UPDATE products SET cost_price = 6820, supplier_id = 2 WHERE product_id = 116;
UPDATE products SET cost_price = 31080, supplier_id = 2 WHERE product_id = 117;
UPDATE products SET cost_price = 4000, supplier_id = 2 WHERE product_id = 118;
UPDATE products SET cost_price = 4160, supplier_id = 3 WHERE product_id = 119;
UPDATE products SET cost_price = 17550, supplier_id = 3 WHERE product_id = 120;
UPDATE products SET cost_price = 1970, supplier_id = 3 WHERE product_id = 121;
UPDATE products SET cost_price = 2410, supplier_id = 3 WHERE product_id = 122;
UPDATE products SET cost_price = 5030, supplier_id = 3 WHERE product_id = 123;
UPDATE products SET cost_price = 5000, supplier_id = 3 WHERE product_id = 124;
UPDATE products SET cost_price = 1920, supplier_id = 3 WHERE product_id = 125;
UPDATE products SET cost_price = 980, supplier_id = 3 WHERE product_id = 126;
UPDATE products SET cost_price = 5300, supplier_id = 3 WHERE product_id = 127;
UPDATE products SET cost_price = 2910, supplier_id = 3 WHERE product_id = 128;
UPDATE products SET cost_price = 12210, supplier_id = 3 WHERE product_id = 129;
UPDATE products SET cost_price = 2000, supplier_id = 3 WHERE product_id = 130;
UPDATE products SET cost_price = 6720, supplier_id = 3 WHERE product_id = 131;
UPDATE products SET cost_price = 1170, supplier_id = 5 WHERE product_id = 132;
UPDATE products SET cost_price = 2650, supplier_id = 5 WHERE product_id = 133;
UPDATE products SET cost_price = 3270, supplier_id = 5 WHERE product_id = 134;
UPDATE products SET cost_price = 2440, supplier_id = 5 WHERE product_id = 135;
UPDATE products SET cost_price = 3310, supplier_id = 5 WHERE product_id = 136;
UPDATE products SET cost_price = 1680, supplier_id = 5 WHERE product_id = 137;
UPDATE products SET cost_price = 1820, supplier_id = 5 WHERE product_id = 138;
UPDATE products SET cost_price = NULL, supplier_id = 5 WHERE product_id = 139;
UPDATE products SET cost_price = 3980, supplier_id = 5 WHERE product_id = 140;
UPDATE products SET cost_price = 287860, supplier_id = 6 WHERE product_id = 141;
UPDATE products SET cost_price = 191730, supplier_id = 6 WHERE product_id = 142;
UPDATE products SET cost_price = 63200, supplier_id = 6 WHERE product_id = 143;
UPDATE products SET cost_price = 77350, supplier_id = 6 WHERE product_id = 144;
UPDATE products SET cost_price = 9860, supplier_id = 6 WHERE product_id = 145;
UPDATE products SET cost_price = 4900, supplier_id = 6 WHERE product_id = 146;
UPDATE products SET cost_price = 3630, supplier_id = 6 WHERE product_id = 147;
UPDATE products SET cost_price = 34650, supplier_id = 6 WHERE product_id = 148;
UPDATE products SET cost_price = 18800, supplier_id = 6 WHERE product_id = 149;
UPDATE products SET cost_price = 11570, supplier_id = 6 WHERE product_id = 150;
UPDATE products SET cost_price = 66640, supplier_id = 7 WHERE product_id = 151;
UPDATE products SET cost_price = 14910, supplier_id = 7 WHERE product_id = 152;
UPDATE products SET cost_price = 13990, supplier_id = 7 WHERE product_id = 153;
UPDATE products SET cost_price = 9620, supplier_id = 7 WHERE product_id = 154;
UPDATE products SET cost_price = 172000, supplier_id = 7 WHERE product_id = 155;
UPDATE products SET cost_price = 35100, supplier_id = 7 WHERE product_id = 156;
UPDATE products SET cost_price = NULL, supplier_id = 7 WHERE product_id = 157;
UPDATE products SET cost_price = 112890, supplier_id = 6 WHERE product_id = 158;
UPDATE products SET cost_price = 95460, supplier_id = 6 WHERE product_id = 159;
UPDATE products SET cost_price = 10700, supplier_id = 6 WHERE product_id = 160;
UPDATE businesses SET vat_payer = 1 WHERE business_id = 3;
