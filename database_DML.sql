-- =============================================================================
-- Zanussi Lite - Sample Seed Data (Passwords: Admin@123 / Customer@123)
-- =============================================================================
USE zanussi_lite;

INSERT INTO users (user_id, full_name, email, password_hash, phone, address, role) VALUES
(1, 'Ahmed Mansour', 'admin@zanussi.eg', 'pbkdf2:sha256:1000000$OYdkakHhtUotGM7t$85a48b1f7ca74a486b65376c73086085527ea7f9e6a7d7d79c853b402ba7b999', '+201001112233', '14 El-Tahrir St, Dokki, Giza', 'admin'),
(2, 'Sara Hassan',   'sara@example.com', 'pbkdf2:sha256:1000000$MJUwEnCbBgly6Apz$4e1c67cc944995bc86e4e5fc5132f4b182b0830908a7db35185c9a19a4d7c879', '+201112223344', '25 Abbas El-Akkad St, Nasr City, Cairo', 'customer'),
(3, 'Omar Khaled',   'omar@example.com', 'pbkdf2:sha256:1000000$MJUwEnCbBgly6Apz$4e1c67cc944995bc86e4e5fc5132f4b182b0830908a7db35185c9a19a4d7c879', '+201223334455', '12 Syria St, Mohandessin, Giza', 'customer'),
(4, 'Mona Ibrahim',  'mona@example.com', 'pbkdf2:sha256:1000000$MJUwEnCbBgly6Apz$4e1c67cc944995bc86e4e5fc5132f4b182b0830908a7db35185c9a19a4d7c879', '+201098887766', '45 Stanley Bridge Rd, Alexandria', 'customer');

INSERT INTO suppliers (supplier_id, name, phone, email) VALUES
(1, 'Zanussi 10th of Ramadan Factory', '+20554361100', 'factory@zanussi-egypt.com'),
(2, 'Zanussi Cooling Systems Co.',     '+20226718890', 'cooling@zanussi-egypt.com'),
(3, 'Delta Built-In Cooking Supply',   '+20238204455', 'cooking@deltacooking.com');

INSERT INTO products (product_id, name, category, supplier_id, price, stock, reorder_level, description, is_active) VALUES
(1, 'Zanussi Perla 8kg Front-Load Washer',    'Washing Machines', 1, 18999.00, 7,  4, '8kg 1200 RPM inverter washer, Silver Inox.', 1),
(2, 'Zanussi Lindo 7kg Front-Load Washer',    'Washing Machines', 1, 15499.00, 4,  4, '7kg 1000 RPM quick-wash washer, White.', 1),
(3, 'Zanussi Crispo 400L No-Frost Fridge',    'Refrigerators',    2, 24500.00, 8,  3, '400L MultiFlow No-Frost Stainless fridge.', 1),
(4, 'Zanussi FrostFree 230L Vertical Freezer','Refrigerators',    2, 19499.00, 1,  3, '6-drawer vertical No-Frost freezer.', 1),
(5, 'Zanussi Tastemax 5-Burner Cooker',       'Cookers',          3, 16799.00, 7,  3, '90x60cm stainless gas cooker with safety.', 1),
(6, 'Zanussi Built-In Electric Fan Oven 72L', 'Cookers',          3, 17999.00, 3,  3, '72L multifunction electric fan oven.', 1),
(7, 'Zanussi CoolPro 1.5HP Inverter AC',      'Air Conditioners', 2, 22999.00, 7,  3, '12000 BTU tropical T3 inverter split AC.', 1),
(8, 'Zanussi Digital 50L Water Heater',       'Water Heaters',    1, 4699.00,  15, 5, '50L digital LED electric water heater.', 1);

INSERT INTO supplier_orders (supplier_order_id, supplier_id, product_id, quantity, status, ordered_at, received_at) VALUES
(1, 1, 1, 3, 'pending', '2026-11-01 09:00:00', NULL),
(2, 2, 4, 6, 'pending', '2026-12-15 11:00:00', NULL),
(3, 1, 2, 8, 'pending', '2026-12-16 14:30:00', NULL);

-- Confirm order #1 -> fires trg_supplier_receive (+3 on P1 -> 10 before sales)
UPDATE supplier_orders SET status = 'received', received_at = '2026-11-03 13:00:00' WHERE supplier_order_id = 1;

INSERT INTO promo_codes (promo_id, code, discount_type, discount_value, min_order, max_uses, expires_at, is_active) VALUES
(1, 'ZANUSSI10', 'percent', 10.00,  3000.00, 50,   '2027-12-31 23:59:59', 1),
(2, 'SAVE500',   'fixed',   500.00, 5000.00, 30,   '2027-12-31 23:59:59', 1),
(3, 'OLD2025',   'fixed',   1500.00,2000.00, NULL, '2025-03-31 23:59:59', 1);

INSERT INTO orders (order_id, user_id, promo_id, shipping_address, payment_method, discount_amount, status, created_at) VALUES
(1, 2, 3,    '25 Abbas El-Akkad St, Nasr City, Cairo', 'Credit Card',      1500.00, 'delivered', '2025-02-14 14:00:00'),
(2, 3, 1,    '12 Syria St, Mohandessin, Giza',         'InstaPay',         3229.80, 'delivered', '2026-11-10 12:30:00'),
(3, 4, 2,    '45 Stanley Bridge Rd, Alexandria',       'Cash on Delivery', 500.00,  'shipped',   '2026-12-01 16:20:00'),
(4, 2, 1,    '25 Abbas El-Akkad St, Nasr City, Cairo', 'Credit Card',      3499.80, 'confirmed', '2026-12-10 18:10:00'),
(5, 3, NULL, '12 Syria St, Mohandessin, Giza',         'Vodafone Cash',    0.00,    'confirmed', '2026-12-15 10:45:00');

INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
(1, 1, 1, 18999.00), (1, 3, 1, 24500.00), (1, 8, 2, 4699.00),
(2, 2, 1, 15499.00), (2, 5, 1, 16799.00),
(3, 3, 1, 24500.00), (3, 7, 1, 22999.00),
(4, 2, 1, 15499.00), (4, 4, 1, 19499.00),
(5, 1, 1, 18999.00), (5, 6, 1, 17999.00), (5, 8, 1, 4699.00);

INSERT INTO cart_items (user_id, product_id, quantity) VALUES
(2, 1, 1),
(2, 8, 1);
